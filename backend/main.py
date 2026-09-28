"""FastAPI service. Statistical logic stays in index_engine / cleaning / validation.

Every data route is registered once on a router and mounted at BOTH /api (the
dashboard) and /api/v1 (the NSO / RBI surface), so the two can never drift and
one cannot be used to sidestep the other's authentication.
"""

from __future__ import annotations

import hmac
import math
import os
import threading
import time
from datetime import date, timedelta
from typing import Optional

import pandas as pd
from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from sqlalchemy import text

from .cleaning import quality_report
from .config import (API_KEY_ENV, BOOKING_WINDOWS, CPI_AIRFARE_WEIGHT_PCT,
                     INDEX_METHOD, ROUTES)
from .db import (
    FareQuote, IndexValue, OfficialReferenceSeries, Route, RouteBasketVersion,
    ScrapeRun, SessionLocal, SourceHealthEvent, SourceRegistry, engine, init_db,
)
from .index_engine import (
    cpi_contribution, detect_surges, holt_forecast, lead_time_surface,
    set_route_weights,
)
from .jobs.collect import run_live_sample
from .persist import BASE_FARE_KEY
from .sources.ip_policy import public_policy
from .validation.dgca_backtest import dgca_backtest_payload
from .validation.metrics import aligned_metrics, monthly_mean, official_step_line
from .validation.recovery import read_recovery_report

app = FastAPI(
    title="airis - Real-time Airfare Price Index API",
    version="2.1.0",
    description=(
        "NSO/RBI consumer surface: /api/v1/index/national|weekly|monthly, "
        "/api/v1/basket, /api/v1/lead-time and /api/v1/validation. "
        "Set AIRIS_API_KEY and every /api route except /health requires "
        "the X-API-Key header. /api is the same router as /api/v1."
    ),
)

_ORIGINS = [o.strip() for o in os.environ.get(
    "AIRIS_CORS_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware, allow_origins=_ORIGINS, allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-API-Key"],
)

_OPEN_PATHS = {"/api/health", "/api/v1/health"}


@app.middleware("http")
async def api_key_gate(request: Request, call_next):
    """When AIRIS_API_KEY is set, all /api traffic needs it (except /health).

    Constant-time comparison. The dashboard's dev proxy injects the key
    server-side, so it never ships to the browser bundle.
    """
    path = request.url.path
    expected = os.environ.get(API_KEY_ENV, "").strip()
    if expected and path.startswith("/api") and path not in _OPEN_PATHS:
        sent = request.headers.get("x-api-key", "")
        if not hmac.compare_digest(sent.encode(), expected.encode()):
            return JSONResponse({"detail": "invalid or missing X-API-Key"}, status_code=401)
    return await call_next(request)


router = APIRouter()


init_db()


def _load_weights():
    session = SessionLocal()
    try:
        rows = session.query(Route).all()
        if rows:
            set_route_weights({r.code: r.weight for r in rows})
    finally:
        session.close()


_load_weights()


def _sanitize(obj):
    if isinstance(obj, float):
        return None if (math.isnan(obj) or math.isinf(obj)) else obj
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(v) for v in obj]
    return obj


def _records(df: pd.DataFrame) -> list:
    return _sanitize(df.to_dict("records"))


def _quotes_df(session, since=None, data_mode=None) -> pd.DataFrame:
    q = session.query(FareQuote)
    if since:
        q = q.filter(FareQuote.collection_date >= since)
    if data_mode:
        q = q.filter(FareQuote.data_mode == data_mode)
    rows = q.all()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([{
        "collection_date": r.collection_date, "route_code": r.route_code,
        "departure_date": r.departure_date, "booking_window": r.booking_window,
        "days_ahead": r.days_ahead, "source_code": r.source_code,
        "source_kind": r.source_kind, "airline": r.airline, "fare": r.fare,
        "stops": r.stops, "is_valid": r.is_valid, "reject_reason": r.reject_reason,
        "data_mode": r.data_mode, "availability": r.availability,
        "collection_status": r.collection_status, "fare_type": r.fare_type,
        "base_fare": r.base_fare, "taxes": r.taxes, "udf_fee": r.udf_fee,
        "convenience_fee": r.convenience_fee,
    } for r in rows])


def _route_info(session) -> dict:
    rows = session.query(Route).all()
    if not rows:
        return {r[0]: {"code": r[0], "origin": r[1], "destination": r[2],
                       "origin_city": r[3], "destination_city": r[4],
                       "weight": r[5], "inclusion_reason": None}
                for r in ROUTES}
    return {r.code: {
        "code": r.code, "origin": r.origin, "destination": r.destination,
        "origin_city": r.origin_city, "destination_city": r.destination_city,
        "weight": r.weight, "passengers": r.passengers,
        "inclusion_reason": r.inclusion_reason,
        "basket_version": r.basket_version,
    } for r in rows}


def _modes(session):
    quote_modes = [m[0] for m in session.query(FareQuote.data_mode).distinct().all()]
    index_modes = [m[0] for m in session.query(IndexValue.data_mode).distinct().all()]
    return sorted(set(quote_modes + index_modes + ["OFFICIAL"]))


def _key_for(basis: str) -> str:
    if basis not in ("fare", "base_fare"):
        raise HTTPException(422, "basis must be 'fare' or 'base_fare'")
    return "ALL" if basis == "fare" else BASE_FARE_KEY


def _since_filter(q, column, data_mode: str, days: int):
    """Only the simulator is anchored to 'today'; real panels keep their own dates."""
    if data_mode == "CONTROLLED":
        return q.filter(column >= date.today() - timedelta(days=days))
    return q


def _sql_frame(sql: str, params: dict) -> pd.DataFrame:
    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


_SURFACE_CACHE: dict = {}


def _lead_time(data_mode: str) -> dict:
    """Lead-time price surface for a data mode, cached per latest collection date."""
    with engine.connect() as conn:
        last = conn.execute(text(
            "SELECT MAX(collection_date) FROM fare_quotes WHERE data_mode = :m"),
            {"m": data_mode}).scalar()
    if last is None:
        return {}
    key = (data_mode, str(last))
    if key not in _SURFACE_CACHE:
        df = _sql_frame(
            """SELECT collection_date, route_code, booking_window, source_code, fare, is_valid
               FROM fare_quotes
               WHERE data_mode = :m AND is_valid = 1 AND fare IS NOT NULL
                 AND collection_date >= date(:last, '-120 day')""",
            {"m": data_mode, "last": str(last)})
        df["collection_date"] = pd.to_datetime(df["collection_date"]).dt.date
        df["is_valid"] = df["is_valid"].astype(bool)
        _SURFACE_CACHE.clear()
        _SURFACE_CACHE[key] = lead_time_surface(df)
    return _SURFACE_CACHE[key]


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/meta")
def meta():
    session = SessionLocal()
    try:
        info = _route_info(session)
        return {
            "routes": list(info.values()),
            "booking_windows": [
                {"label": w[0], "days_ahead": w[1], "consumer_weight": w[2],
                 "surcharge_multiplier": w[3]} for w in BOOKING_WINDOWS
            ],
            "sources": [
                {"code": s.code, "name": s.name, "kind": s.kind,
                 "health": s.health, "health_basis": s.health_basis,
                 "policy_status": s.policy_status,
                 "enabled": s.enabled} for s in session.query(SourceRegistry).all()
            ],
            "cpi_airfare_weight_pct": CPI_AIRFARE_WEIGHT_PCT,
            "data_modes": _modes(session),
            "index": {
                "method": INDEX_METHOD,
                "bases": ["fare", "base_fare"],
                "uncertainty": "index points carry an approximate sampling std_error",
                "frequencies": ["daily", "weekly", "monthly"],
            },
            "collection_ops": public_policy(),
            "nso_api": {
                "base": "/api/v1",
                "auth": "X-API-Key on every route except /health when AIRIS_API_KEY is set",
                "index": ["/api/v1/index/national", "/api/v1/index/weekly",
                          "/api/v1/index/monthly"],
                "supporting": ["/api/v1/basket", "/api/v1/lead-time",
                               "/api/v1/validation", "/api/v1/quality"],
            },
            "thesis": "A measurement layer between heterogeneous airfare data and India's official inflation system.",
            "demo_path": ["/", "/diagnostics", "/sources", "/validation"],
        }
    finally:
        session.close()


@router.get("/index/national")
def national_index(
    days: int = Query(395, ge=1, le=1000),
    data_mode: str = Query("CONTROLLED"),
    basis: str = Query("fare", description="fare = total price; base_fare = ex taxes, UDF and convenience fee"),
):
    key = _key_for(basis)
    session = SessionLocal()
    try:
        q = session.query(IndexValue).filter(
            IndexValue.level == "NATIONAL", IndexValue.data_mode == data_mode,
            IndexValue.key == key)
        q = _since_filter(q, IndexValue.period, data_mode, days)
        rows = q.order_by(IndexValue.period).all()
        if not rows:
            raise HTTPException(404, f"Index not computed for data_mode={data_mode}, basis={basis}")
        df = pd.DataFrame([{
            "date": r.period.isoformat(), "index_value": r.index_value,
            "index_sa": r.index_sa, "mom_pct": r.mom_pct, "yoy_pct": r.yoy_pct,
            "n_quotes": r.n_quotes, "coverage_pct": r.coverage_pct,
            "std_error": r.std_error, "data_mode": r.data_mode,
        } for r in rows])
        df["ci_low"] = df["index_value"] - 1.96 * df["std_error"]
        df["ci_high"] = df["index_value"] + 1.96 * df["std_error"]
        # Departure-weekday premiums (Fri/Sun) put a weekly cycle on the daily
        # line; a trailing 7-day mean is the readable headline, as in other
        # daily web-price indexes. The daily series is still published.
        df["index_7d"] = df["index_value"].rolling(7, min_periods=7).mean()
        series = pd.Series(df["index_value"].values, index=pd.to_datetime(df["date"]))
        forecast = holt_forecast(series, horizon=30)
        last_date = pd.to_datetime(df["date"].iloc[-1])
        forecast_dates = [(last_date + timedelta(days=i + 1)).date().isoformat()
                          for i in range(len(forecast))]
        latest = df.iloc[-1]
        contrib_rows = (session.query(IndexValue)
                        .filter(IndexValue.level == "ROUTE",
                                IndexValue.data_mode == data_mode,
                                IndexValue.period == rows[-1].period)
                        .all())
        prev = (session.query(IndexValue)
                .filter(IndexValue.level == "ROUTE",
                        IndexValue.data_mode == data_mode,
                        IndexValue.period < rows[-1].period)
                .order_by(IndexValue.period.desc()).first())
        contributions = []
        info = _route_info(session)
        if contrib_rows and prev:
            prev_map = {r.key: r.index_value for r in session.query(IndexValue).filter(
                IndexValue.level == "ROUTE", IndexValue.data_mode == data_mode,
                IndexValue.period == prev.period).all()}
            wsum = sum(info.get(r.key, {}).get("weight") or 0 for r in contrib_rows) or 1
            for r in contrib_rows:
                w = info.get(r.key, {}).get("weight") or 0
                delta = r.index_value - prev_map.get(r.key, r.index_value)
                contributions.append({
                    "route_code": r.key,
                    "label": f"{info.get(r.key, {}).get('origin_city','?')} \u2192 {info.get(r.key, {}).get('destination_city','?')}",
                    "contribution": round(w / wsum * delta, 4),
                    "weight": w,
                })
            contributions.sort(key=lambda x: abs(x["contribution"]), reverse=True)
        sa_available = bool(df["index_sa"].notna().any())
        return _sanitize({
            "data_mode": data_mode,
            "basis": basis,
            "method": INDEX_METHOD,
            "series": _records(df),
            "forecast": [{"date": d, "index_value": v}
                        for d, v in zip(forecast_dates, forecast)],
            "seasonal_adjustment": {
                "available": sa_available,
                "reason": None if sa_available else (
                    "Needs two full years of history: with one year each calendar "
                    "month is seen once, so a seasonal factor would only erase real movement."),
            },
            "latest": {
                "date": latest["date"], "index_value": round(float(latest["index_value"]), 2),
                "std_error": (round(float(latest["std_error"]), 3)
                              if pd.notna(latest["std_error"]) else None),
                "mom_pct": (round(float(latest["mom_pct"]), 2)
                           if pd.notna(latest["mom_pct"]) else None),
                "yoy_pct": (round(float(latest["yoy_pct"]), 2)
                           if pd.notna(latest["yoy_pct"]) else None),
                "coverage_pct": (round(float(latest["coverage_pct"]), 2)
                                if pd.notna(latest["coverage_pct"]) else None),
                "data_mode": data_mode,
            },
            "cpi_contribution": cpi_contribution(df.rename(
                columns={"date": "collection_date"})),
            "contributions": contributions[:8],
        })
    finally:
        session.close()


@router.get("/index/national/export")
def national_export(
    data_mode: str = Query("CONTROLLED"),
    basis: str = Query("fare"),
    format: str = Query("csv", pattern="^(csv|json)$"),
):
    """The national daily series as a download, for an NSO analyst's own tools.

    Columns: date, index_value, std_error, ci_low, ci_high, mom_pct, yoy_pct,
    coverage_pct, n_quotes. The file name carries data_mode and basis so a
    simulated series can never be mistaken for a real one once saved.
    """
    key = _key_for(basis)
    session = SessionLocal()
    try:
        rows = (session.query(IndexValue)
                .filter(IndexValue.level == "NATIONAL", IndexValue.data_mode == data_mode,
                        IndexValue.key == key)
                .order_by(IndexValue.period).all())
        if not rows:
            raise HTTPException(404, f"Index not computed for data_mode={data_mode}, basis={basis}")
        df = pd.DataFrame([{
            "date": r.period.isoformat(), "index_value": r.index_value,
            "std_error": r.std_error, "mom_pct": r.mom_pct, "yoy_pct": r.yoy_pct,
            "coverage_pct": r.coverage_pct, "n_quotes": r.n_quotes,
        } for r in rows])
        df["ci_low"] = df["index_value"] - 1.96 * df["std_error"]
        df["ci_high"] = df["index_value"] + 1.96 * df["std_error"]
        df["index_7d"] = df["index_value"].rolling(7, min_periods=7).mean()
        cols = ["date", "index_value", "index_7d", "std_error", "ci_low", "ci_high",
                "mom_pct", "yoy_pct", "coverage_pct", "n_quotes"]
        df = df[cols].round(4)
        name = f"airis_national_{data_mode.lower()}_{basis}"
        if format == "json":
            body = JSONResponse(_sanitize({
                "data_mode": data_mode, "basis": basis, "method": INDEX_METHOD,
                "base_period": "first 30 days = 100", "series": _records(df)}))
            body.headers["Content-Disposition"] = f'attachment; filename="{name}.json"'
            return body
        return Response(df.to_csv(index=False), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{name}.csv"'})
    finally:
        session.close()


@router.get("/index/weekly")
def weekly(data_mode: str = Query("CONTROLLED"), basis: str = Query("fare")):
    """Weekly index: mean of the daily index over Monday-Sunday weeks."""
    return _level_series("WEEKLY", data_mode, basis)


@router.get("/index/monthly")
def monthly(data_mode: str = Query("CONTROLLED"), basis: str = Query("fare")):
    """Monthly index: mean of the daily index over the calendar month (the CPI frequency)."""
    return _level_series("MONTHLY", data_mode, basis)


def _level_series(level: str, data_mode: str, basis: str = "fare"):
    """Weekly and monthly are derived from the published daily series, for
    either price basis, so all three frequencies always agree."""
    from .index_engine import monthly_index, weekly_index
    key = _key_for(basis)
    session = SessionLocal()
    try:
        rows = (session.query(IndexValue)
                .filter(IndexValue.level == "NATIONAL", IndexValue.data_mode == data_mode,
                        IndexValue.key == key)
                .order_by(IndexValue.period).all())
        if not rows:
            raise HTTPException(404, f"Index not computed for data_mode={data_mode}, basis={basis}")
        nat = pd.DataFrame([{"collection_date": r.period, "index_value": r.index_value,
                             "n_quotes": r.n_quotes, "coverage_pct": r.coverage_pct}
                            for r in rows])
        agg = weekly_index(nat) if level == "WEEKLY" else monthly_index(
            nat.assign(mom_pct=None, yoy_pct=None))
        agg = agg.sort_values("collection_date").reset_index(drop=True)
        agg["change_pct"] = agg["index_value"].pct_change() * 100
        if level == "MONTHLY":
            agg["yoy_pct"] = agg["index_value"].pct_change(12) * 100
        last = pd.to_datetime(nat["collection_date"]).max().date()
        return _sanitize({
            "data_mode": data_mode, "level": level, "basis": basis,
            "latest_complete": str(last),
            "series": [{"date": str(r["collection_date"]),
                        "index_value": r["index_value"],
                        "change_pct": r["change_pct"],
                        "yoy_pct": r.get("yoy_pct"),
                        "coverage_pct": r["coverage_pct"], "n_quotes": int(r["n_quotes"])}
                       for _, r in agg.iterrows()],
        })
    finally:
        session.close()


@router.get("/index/routes")
def route_indices(days: int = Query(120, ge=1, le=1000),
                  data_mode: str = Query("CONTROLLED")):
    session = SessionLocal()
    try:
        since = date.today() - timedelta(days=days)
        q = session.query(IndexValue).filter(
            IndexValue.level == "ROUTE", IndexValue.data_mode == data_mode)
        q = _since_filter(q, IndexValue.period, data_mode, days)
        rows = q.order_by(IndexValue.period).all()
        if not rows:
            raise HTTPException(404, "Index not computed yet — run seed.py")
        df = pd.DataFrame([{
            "date": r.period.isoformat(), "route_code": r.key,
            "index_value": r.index_value, "n_quotes": r.n_quotes,
            "coverage_pct": r.coverage_pct,
        } for r in rows])
        info = _route_info(session)
        out = []
        for code, g in df.groupby("route_code"):
            g = g.sort_values("date")
            meta = info.get(code, {})
            first, last = g.iloc[0], g.iloc[-1]
            out.append({
                "route_code": code,
                "label": f"{meta.get('origin_city','?')} \u2191 {meta.get('destination_city','?')}".replace("\u2191", "\u2192"),
                "weight": meta.get("weight"),
                "inclusion_reason": meta.get("inclusion_reason"),
                "latest_index": round(float(last["index_value"]), 2),
                "change_pct": round(100 * (last["index_value"] / first["index_value"] - 1), 2),
                "series": _records(g[["date", "index_value"]]),
            })
        out.sort(key=lambda r: -(r["weight"] or 0))
        return _sanitize({"data_mode": data_mode, "routes": out})
    finally:
        session.close()


@router.get("/alerts")
def alerts(days: int = Query(120, ge=1, le=1000),
           data_mode: str = Query("CONTROLLED")):
    session = SessionLocal()
    try:
        since = date.today() - timedelta(days=days)
        q = session.query(IndexValue).filter(
            IndexValue.level == "ROUTE", IndexValue.data_mode == data_mode)
        q = _since_filter(q, IndexValue.period, data_mode, days)
        rows = q.order_by(IndexValue.period).all()
        df = pd.DataFrame([{
            "collection_date": r.period, "route_code": r.key,
            "index_value": r.index_value,
        } for r in rows])
        if df.empty:
            return {"alerts": []}
        hits = detect_surges(df)
        info = _route_info(session)
        for h in hits:
            meta = info.get(h["route_code"], {})
            h["label"] = f"{meta.get('origin_city','?')} \u2192 {meta.get('destination_city','?')}"
        return _sanitize({"data_mode": data_mode, "alerts": hits[:25]})
    finally:
        session.close()


_REASON_ORDER = [
    ("sold_out", "Sold out", "No seat on sale. Recorded as missing, never as Rs 0."),
    ("cancelled", "Cancelled flight", "Listed, then cancelled. Missing, not zero."),
    ("missing_price", "Price not readable", "The collector could not read a price."),
    ("out_of_band", "Implausible price", "Outside Rs 700 to Rs 90,000 (e.g. a Rs 99 banner)."),
    ("component_mismatch", "Breakdown does not add up", "Base + taxes + UDF + fee differs from the total."),
    ("duplicate", "Duplicate listing", "Same flight listed twice in one search."),
    ("mad_outlier", "Statistical outlier", "Robust MAD filter within its route and booking window."),
    ("window_unverified", "Date not confirmed", "Departure date not confirmed on the page."),
    ("reference_band", "Published fare band", "A regulatory band, not a price someone paid."),
]


def _funnel(qr: dict) -> dict:
    by = qr.get("by_reason", {}) or {}
    steps = [{"reason": k, "label": lab, "explain": ex, "count": int(by.get(k, 0))}
             for k, lab, ex in _REASON_ORDER if by.get(k, 0)]
    known = {k for k, _, _ in _REASON_ORDER}
    steps += [{"reason": k, "label": k, "explain": "", "count": int(v)}
              for k, v in by.items() if k not in known]
    return {"collected": int(qr.get("total", 0)), "steps": steps,
            "accepted": int(qr.get("accepted", 0))}


def _components(df: pd.DataFrame) -> dict:
    """Average fare split into base fare, taxes, UDF and convenience fee."""
    need = {"base_fare", "taxes", "udf_fee", "convenience_fee", "fare", "is_valid"}
    if df.empty or not need <= set(df.columns):
        return {"available": False, "rows": []}
    ok = df[df["is_valid"] & df["base_fare"].notna() & df["taxes"].notna()]
    if ok.empty:
        return {"available": False, "rows": []}
    rows = []
    for label, part in (("Airline website", ok[ok["source_kind"] == "AIRLINE"]),
                        ("Online travel agent", ok[ok["source_kind"] == "OTA"]),
                        ("All sources", ok)):
        if part.empty:
            continue
        m = part[["base_fare", "taxes", "udf_fee", "convenience_fee", "fare"]].fillna(0).mean()
        rows.append({"channel": label, "quotes": int(len(part)),
                     "base_fare": round(float(m["base_fare"]), 0),
                     "taxes": round(float(m["taxes"]), 0),
                     "udf_fee": round(float(m["udf_fee"]), 0),
                     "convenience_fee": round(float(m["convenience_fee"]), 0),
                     "total": round(float(m["fare"]), 0)})
    return {"available": True, "rows": rows,
            "coverage_pct": round(100 * len(ok) / max(1, int(df["is_valid"].sum())), 1)}


_QUALITY_CACHE: dict = {}


@router.get("/quality")
def quality(days: int = Query(30, ge=1, le=1000),
            data_mode: Optional[str] = Query(None)):
    # Cached per (window, mode, row count, latest day): the answer only changes
    # when new quotes arrive, and the page should open instantly.
    with engine.connect() as conn:
        stamp = conn.execute(text(
            "SELECT COUNT(*), MAX(collection_date), MAX(id) FROM fare_quotes")).fetchone()
    key = (days, data_mode, date.today().isoformat(), tuple(stamp))
    if key in _QUALITY_CACHE:
        return _QUALITY_CACHE[key]
    _QUALITY_CACHE.clear()
    _QUALITY_CACHE[key] = _quality(days, data_mode)
    return _QUALITY_CACHE[key]


def _quality(days, data_mode):
    session = SessionLocal()
    try:
        since = date.today() - timedelta(days=days)
        df = _quotes_df(session, since if data_mode in (None, "CONTROLLED") else None, data_mode)
        qr = quality_report(df) if not df.empty else {
            "total": 0, "accepted": 0, "rejection_rate_pct": 0, "by_reason": {}}
        by_source = (df.groupby("source_code")["is_valid"].agg(["size", "sum"])
                    .reset_index() if not df.empty else pd.DataFrame())
        source_rows = []
        for _, r in by_source.iterrows():
            source_rows.append({
                "source": r["source_code"], "quotes": int(r["size"]),
                "accept_rate_pct": round(100 * r["sum"] / r["size"], 1),
            })
        runs = session.query(ScrapeRun).order_by(ScrapeRun.id.desc()).limit(10).all()
        run_rows = [{
            "id": r.id, "started_at": r.started_at.isoformat() if r.started_at else None,
            "mode": r.mode, "data_mode": r.data_mode, "collected": r.collected,
            "rejected": r.rejected, "status": r.status, "note": r.note,
        } for r in runs]
        return _sanitize({"summary": qr, "by_source": source_rows,
                          "funnel": _funnel(qr),
                          "components": _components(df),
                          "fare_class": (df.loc[df["is_valid"], "fare_type"].fillna("UNSPECIFIED")
                                         .value_counts().to_dict()
                                         if not df.empty and "fare_type" in df.columns else {}),
                          "recent_runs": run_rows, "data_mode": data_mode})
    finally:
        session.close()


@router.get("/route/{route_code}/fares")
def route_fare_detail(route_code: str, days: int = Query(30, ge=1, le=365),
                      data_mode: Optional[str] = Query(None)):
    session = SessionLocal()
    try:
        since = date.today() - timedelta(days=days)
        q = session.query(FareQuote).filter(FareQuote.route_code == route_code)
        if data_mode in (None, "CONTROLLED"):
            q = q.filter(FareQuote.collection_date >= since)
        if data_mode:
            q = q.filter(FareQuote.data_mode == data_mode)
        rows = q.order_by(FareQuote.collection_date.desc()).limit(500).all()
        if not rows:
            raise HTTPException(404, f"No data for route {route_code}")
        return _sanitize({"route_code": route_code, "quotes": [{
            "collection_date": r.collection_date.isoformat(),
            "departure_date": r.departure_date.isoformat(),
            "booking_window": r.booking_window, "source_code": r.source_code,
            "airline": r.airline, "fare": r.fare, "stops": r.stops,
            "is_valid": r.is_valid, "reject_reason": r.reject_reason,
            "availability": r.availability, "data_mode": r.data_mode,
            "base_fare": r.base_fare, "taxes": r.taxes, "udf_fee": r.udf_fee,
            "convenience_fee": r.convenience_fee,
        } for r in rows]})
    finally:
        session.close()


def _safeguards() -> list:
    """How the collector meets each scraping requirement of SIH26056.

    Values are read from the code that enforces them, so the page cannot drift
    from the behaviour.
    """
    from .jobs.collect import DEFAULT_BUDGET, all_cells
    from .sources.live_indigo import PolicyAwareLiveSource
    from .config import STAT_USER_AGENT
    rps = PolicyAwareLiveSource.requests_per_second
    pol = public_policy()
    n = len(all_cells())
    return [
        {"need": "JavaScript-rendered pages", "how": "Headless Chromium via Playwright renders the booking page like a browser.",
         "value": "Playwright"},
        {"need": "robots.txt and terms of service", "how": "robots.txt is read before every host; disallowed paths are skipped and logged. OTAs stay off until terms are cleared.",
         "value": "checked per host"},
        {"need": "Rate limiting", "how": f"One search at a time, at most {rps:g} per second per site, with random jitter.",
         "value": f"≥ {1 / rps:.1f} s apart"},
        {"need": "Daily scheduled extraction", "how": f"GitHub Actions runs every morning: {min(DEFAULT_BUDGET, n)} route × window searches per site ({n} in the basket).",
         "value": "02:00 UTC daily"},
        {"need": "Dynamic CAPTCHAs and anti-bot", "how": "Detected and classified (CAPTCHA, WAF, 429). Never solved or evaded; that source pauses for the day.",
         "value": "detect, never bypass"},
        {"need": "IP rotation", "how": "Round-robin across the collector's own proxy pool (AIRIS_PROXY_LIST). Spreads load; not used to hide.",
         "value": (f"{pol['proxies_configured']} proxies in rotation" if pol['proxies_configured']
                   else "optional · one setting to enable")},
        {"need": "Session management", "how": "Cookies and session state kept per host (Playwright storage_state), so each search is not a new visitor.",
         "value": "per-host sessions"},
        {"need": "Identified, accountable traffic", "how": "Every request carries a statistical User-Agent with a contact URL.",
         "value": STAT_USER_AGENT.split(" (")[0]},
    ]


@router.get("/sources")
def sources():
    session = SessionLocal()
    try:
        regs = session.query(SourceRegistry).all()
        events = (session.query(SourceHealthEvent)
                  .order_by(SourceHealthEvent.id.desc()).limit(40).all())
        return _sanitize({
            "principle": "CAPTCHA_DETECTED does not mean CAPTCHA_BYPASSED. "
                         "One source failing does not stop the airis index. OTAs whose terms "
                         "prohibit automated harvesting stay excluded.",
            "collection_ops": public_policy(),
            "safeguards": _safeguards(),
            "exclusions": [
                "MakeMyTrip, Goibibo, Yatra, EaseMyTrip, Cleartrip, Ixigo: "
                "ToS typically prohibit automated fare collection — logged, not scraped.",
                "IndiGo live HTML: Akamai often serves a failover page to headless "
                "Chromium — classified BLOCKED, not bypassed.",
                "Sold-out / cancelled: missing, never ₹0.",
            ],
            "sources": [{
                "code": s.code, "name": s.name, "kind": s.kind,
                "source_type": s.source_type, "base_url": s.base_url,
                "policy_status": s.policy_status, "policy_note": s.policy_note,
                "health": s.health, "health_basis": s.health_basis,
                "js_required": s.js_required,
                "enabled": s.enabled,
            } for s in regs],
            "events": [{
                "source_code": e.source_code,
                "observed_at": e.observed_at.isoformat() if e.observed_at else None,
                "health": e.health, "collection_status": e.collection_status,
                "http_status": e.http_status, "detail": e.detail,
            } for e in events],
        })
    finally:
        session.close()


_COLLECT_LOCK = threading.Lock()
_LAST_COLLECT = {"at": 0.0}
_COLLECT_COOLDOWN_S = 60


def _is_loopback(request: Request) -> bool:
    host = request.client.host if request.client else ""
    return host in ("127.0.0.1", "::1", "localhost")


@router.post("/collect/live")
def collect_live(request: Request):
    """One polite REAL_LIVE sample. Classifies access; never bypasses CAPTCHA.

    Off by default. It launches a headless browser against a third party, so
    it must be switched on deliberately (AIRIS_ENABLE_LIVE_COLLECT=1), needs
    the API key when one is configured, is limited to loopback callers when it
    is not, runs one at a time, and cools down between runs.
    """
    if os.environ.get("AIRIS_ENABLE_LIVE_COLLECT") != "1":
        raise HTTPException(403, "Live collection is disabled. Set "
                                 "AIRIS_ENABLE_LIVE_COLLECT=1 on the server to enable it.")
    if not os.environ.get(API_KEY_ENV, "").strip() and not _is_loopback(request):
        raise HTTPException(403, "Without AIRIS_API_KEY, live collection accepts loopback callers only.")
    wait = _COLLECT_COOLDOWN_S - (time.monotonic() - _LAST_COLLECT["at"])
    if wait > 0 and _LAST_COLLECT["at"]:
        raise HTTPException(429, f"Cooling down; retry in {int(wait) + 1}s.")
    if not _COLLECT_LOCK.acquire(blocking=False):
        raise HTTPException(409, "A collection run is already in progress.")
    try:
        result = run_live_sample()
        _LAST_COLLECT["at"] = time.monotonic()
        return _sanitize(result)
    finally:
        _COLLECT_LOCK.release()


@router.get("/reference")
def reference():
    session = SessionLocal()
    try:
        rows = (session.query(OfficialReferenceSeries)
                .order_by(OfficialReferenceSeries.period_date).all())
        return _sanitize({
            "note": "Official statistical layer. Not flight-level fare observations.",
            "series": [{
                "source": r.source, "dataset": r.dataset,
                "reference_period": r.reference_period,
                "period_date": r.period_date.isoformat() if r.period_date else None,
                "geography": r.geography, "sector": r.sector,
                "item": r.item, "official_code": r.official_code,
                "weight": r.weight, "index": r.index_value,
                "inflation": r.inflation,
            } for r in rows],
        })
    finally:
        session.close()


_REAL_MODES = ("REAL_HISTORICAL", "REAL_LIVE")
_MIN_REAL_DAYS = 10


def _real_mode_panel(session, mode: str, official: pd.DataFrame) -> dict:
    rows = (session.query(IndexValue)
            .filter(IndexValue.level == "NATIONAL", IndexValue.data_mode == mode,
                    IndexValue.key == "ALL")
            .order_by(IndexValue.period).all())
    n_quotes = session.query(FareQuote).filter(FareQuote.data_mode == mode).count()
    if not rows:
        return {"mode": mode, "status": "no_index", "quotes": n_quotes, "n_days": 0,
                "detail": ("No real observations loaded." if not n_quotes else
                           f"{n_quotes} quotes stored but fewer than {_MIN_REAL_DAYS} "
                           "usable collection days, so no index is computed yet.")}
    daily = pd.DataFrame({"period": [r.period for r in rows],
                          "index_value": [r.index_value for r in rows]})
    apx_m = monthly_mean(daily)
    metrics = aligned_metrics(apx_m, official)
    return {
        "mode": mode, "status": "available", "quotes": n_quotes,
        "n_days": len(rows),
        "span": {"start": rows[0].period.isoformat(), "end": rows[-1].period.isoformat()},
        "daily": [{"date": r.period.isoformat(), "apx": r.index_value,
                   "std_error": r.std_error} for r in rows],
        "official_step": official_step_line(official, [r.period.isoformat() for r in rows]),
        "apx_monthly": [{"period_date": pd.Timestamp(r["period_date"]).date().isoformat(),
                         "apx": float(r["index_value"])} for _, r in apx_m.iterrows()],
        "metrics": metrics,
    }


@router.get("/validation")
def validation():
    session = SessionLocal()
    try:
        off = (session.query(OfficialReferenceSeries)
               .filter(OfficialReferenceSeries.source == "MoSPI")
               .order_by(OfficialReferenceSeries.period_date).all())
        official = pd.DataFrame({
            "period_date": [r.period_date for r in off],
            "index_value": [r.index_value for r in off],
        })
        real = [_real_mode_panel(session, m, official) for m in _REAL_MODES]
        recovery = read_recovery_report()
        return _sanitize({
            "disclaimer": (
                "Two different questions. (1) Does the ENGINE recover a known truth? "
                "That is answered on simulated data, below. (2) Does the INDEX track "
                "real fares? That can only be answered on real observations, and "
                "none are shown here unless they were loaded with provenance."),
            "engine_recovery": recovery,
            "real_data": {
                "panels": real,
                "has_real_backtest": any(p["status"] == "available" for p in real),
                "how_to_add": (
                    "python -m backend.ingest observations.csv --provenance prov.json  "
                    "(templates in data/templates/). The file must state "
                    "\"synthetic\": false and name its source, licence, collector, "
                    "method and period."),
                "min_days": _MIN_REAL_DAYS,
            },
            "official": {
                "series": "MoSPI CPI airfare item 07.3.3.1.2.01",
                "sector": (off[-1].sector if off else None),
                "note": ("Official monthly values are held constant across the days of "
                         "the month; they are not daily observations. The bundled "
                         "series is the Rural All-India sample - substitute the "
                         "Combined series for headline comparisons."),
                "monthly": [
                    {"period_date": r.period_date.isoformat() if r.period_date else None,
                     "index": r.index_value, "inflation": r.inflation,
                     "sector": r.sector, "code": r.official_code}
                    for r in off],
            },
            "dgca": dgca_backtest_payload(),
        })
    finally:
        session.close()


@router.get("/diagnostics")
def diagnostics(data_mode: str = Query("CONTROLLED")):
    """Lead-time price surface (fare levels vs T+30) plus route x day heatmap."""
    session = SessionLocal()
    try:
        routes = (session.query(IndexValue)
                  .filter(IndexValue.level == "ROUTE",
                          IndexValue.data_mode == data_mode)
                  .order_by(IndexValue.period.desc()).limit(400).all())
        heatmap = [{
            "date": r.period.isoformat(), "route_code": r.key,
            "index_value": r.index_value,
        } for r in routes]
        return _sanitize({
            "data_mode": data_mode,
            "lead_time": _lead_time(data_mode),
            "heatmap": heatmap,
        })
    finally:
        session.close()


@router.get("/lead-time")
def lead_time(data_mode: str = Query("CONTROLLED")):
    """NSO/RBI-facing lead-time premium curve, by window and by route."""
    surface = _lead_time(data_mode)
    if not surface:
        raise HTTPException(404, f"No quotes for data_mode={data_mode}")
    return _sanitize({"data_mode": data_mode, **surface})


@router.get("/basket")
def basket():
    """The route basket, its weights, and who issued them."""
    session = SessionLocal()
    try:
        info = _route_info(session)
        src = {r.route_code: r.source for r in session.query(RouteBasketVersion).all()}
        return _sanitize({
            "basket": [{**v, "weight_source": src.get(k)} for k, v in info.items()],
            "precedence": "PSD file (data/reference/psd_basket.csv) > DGCA traffic > fallback",
            "note": ("Weights are passenger shares unless the PSD supplies its own. "
                     "They are relative and renormalised over routes observed each day."),
        })
    finally:
        session.close()


@app.on_event("startup")
def _warm_caches():
    """Pre-compute the two slow views so the first page load is instant."""
    try:
        _lead_time("CONTROLLED")
        quality(30, None)
    except Exception:      # an empty database must not stop the API starting
        pass


app.include_router(router, prefix="/api")
app.include_router(router, prefix="/api/v1", include_in_schema=True)
