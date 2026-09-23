"""FastAPI service. Statistical logic stays in index_engine / cleaning / validation."""

from __future__ import annotations

import math
import os
from datetime import date, timedelta
from typing import Optional

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .cleaning import quality_report
from .config import BOOKING_WINDOWS, CPI_AIRFARE_WEIGHT_PCT, ROUTES
from .db import (
    FareQuote, IndexValue, OfficialReferenceSeries, Route, ScrapeRun,
    SessionLocal, SourceHealthEvent, SourceRegistry, init_db,
)
from .index_engine import (
    cpi_contribution, detect_surges, holt_forecast, set_route_weights,
)
from .jobs.collect import run_live_sample
from .sources.ip_policy import public_policy
from .validation.dgca_backtest import dgca_backtest_payload
from .validation.metrics import aligned_metrics, monthly_mean, official_step_line

app = FastAPI(
    title="airis — Real-time Airfare Price Index API",
    version="2.0.0",
    description=(
        "NSO/RBI consumer surface: GET /api/v1/index/national|weekly|monthly "
        "and /api/v1/validation. Set AIRIS_API_KEY on the server and send "
        "X-API-Key for /api/v1. Dashboard /api stays open for the local demo."
    ),
)
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)


@app.middleware("http")
async def nso_api_key(request, call_next):
    if request.url.path.startswith("/api/v1"):
        expected = os.environ.get("AIRIS_API_KEY", "").strip()
        if expected and request.headers.get("x-api-key") != expected:
            return JSONResponse(
                {"detail": "invalid or missing X-API-Key"}, status_code=401
            )
    return await call_next(request)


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
        "collection_status": r.collection_status,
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


@app.get("/api/health")
@app.get("/api/v1/health")
def health():
    return {"status": "ok"}


@app.get("/api/meta")
@app.get("/api/v1/meta")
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
                 "health": s.health, "policy_status": s.policy_status,
                 "enabled": s.enabled} for s in session.query(SourceRegistry).all()
            ],
            "cpi_airfare_weight_pct": CPI_AIRFARE_WEIGHT_PCT,
            "data_modes": _modes(session),
            "collection_ops": public_policy(),
            "nso_api": {
                "base": "/api/v1",
                "auth": "X-API-Key when AIRIS_API_KEY is set",
                "index": ["/api/v1/index/national", "/api/v1/index/weekly",
                          "/api/v1/index/monthly"],
            },
            "thesis": "A measurement layer between heterogeneous airfare data and India's official inflation system.",
            "demo_path": ["/", "/diagnostics", "/sources", "/validation"],
        }
    finally:
        session.close()


@app.get("/api/index/national")
@app.get("/api/v1/index/national")
def national_index(
    days: int = Query(395, ge=1, le=1000),
    data_mode: str = Query("CONTROLLED"),
):
    session = SessionLocal()
    try:
        since = date.today() - timedelta(days=days)
        q = session.query(IndexValue).filter(
            IndexValue.level == "NATIONAL", IndexValue.data_mode == data_mode)
        if data_mode != "REAL_HISTORICAL":
            q = q.filter(IndexValue.period >= since)
        rows = q.order_by(IndexValue.period).all()
        if not rows:
            raise HTTPException(404, f"Index not computed for data_mode={data_mode}")
        df = pd.DataFrame([{
            "date": r.period.isoformat(), "index_value": r.index_value,
            "index_sa": r.index_sa, "mom_pct": r.mom_pct, "yoy_pct": r.yoy_pct,
            "n_quotes": r.n_quotes, "coverage_pct": r.coverage_pct,
            "data_mode": r.data_mode,
        } for r in rows])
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
                    "label": f"{info.get(r.key, {}).get('origin_city','?')} → {info.get(r.key, {}).get('destination_city','?')}",
                    "contribution": round(w / wsum * delta, 4),
                    "weight": w,
                })
            contributions.sort(key=lambda x: abs(x["contribution"]), reverse=True)
        return _sanitize({
            "data_mode": data_mode,
            "series": _records(df),
            "forecast": [{"date": d, "index_value": v}
                        for d, v in zip(forecast_dates, forecast)],
            "latest": {
                "date": latest["date"], "index_value": round(float(latest["index_value"]), 2),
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


@app.get("/api/index/weekly")
@app.get("/api/v1/index/weekly")
def weekly(data_mode: str = Query("CONTROLLED")):
    return _level_series("WEEKLY", data_mode)


@app.get("/api/index/monthly")
@app.get("/api/v1/index/monthly")
def monthly(data_mode: str = Query("CONTROLLED")):
    return _level_series("MONTHLY", data_mode)


def _level_series(level: str, data_mode: str):
    session = SessionLocal()
    try:
        rows = (session.query(IndexValue)
                .filter(IndexValue.level == level, IndexValue.data_mode == data_mode)
                .order_by(IndexValue.period).all())
        return _sanitize({
            "data_mode": data_mode, "level": level,
            "series": [{"date": r.period.isoformat(), "index_value": r.index_value,
                        "coverage_pct": r.coverage_pct, "n_quotes": r.n_quotes}
                       for r in rows],
        })
    finally:
        session.close()


@app.get("/api/index/routes")
def route_indices(days: int = Query(120, ge=1, le=1000),
                  data_mode: str = Query("CONTROLLED")):
    session = SessionLocal()
    try:
        since = date.today() - timedelta(days=days)
        q = session.query(IndexValue).filter(
            IndexValue.level == "ROUTE", IndexValue.data_mode == data_mode)
        if data_mode != "REAL_HISTORICAL":
            q = q.filter(IndexValue.period >= since)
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


@app.get("/api/alerts")
def alerts(days: int = Query(120, ge=1, le=1000),
           data_mode: str = Query("CONTROLLED")):
    session = SessionLocal()
    try:
        since = date.today() - timedelta(days=days)
        q = session.query(IndexValue).filter(
            IndexValue.level == "ROUTE", IndexValue.data_mode == data_mode)
        if data_mode != "REAL_HISTORICAL":
            q = q.filter(IndexValue.period >= since)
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


@app.get("/api/quality")
def quality(days: int = Query(30, ge=1, le=1000),
            data_mode: Optional[str] = Query(None)):
    session = SessionLocal()
    try:
        since = date.today() - timedelta(days=days)
        df = _quotes_df(session, None if data_mode == "REAL_HISTORICAL" else since, data_mode)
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
                          "recent_runs": run_rows, "data_mode": data_mode})
    finally:
        session.close()


@app.get("/api/route/{route_code}/fares")
def route_fare_detail(route_code: str, days: int = Query(30, ge=1, le=365),
                      data_mode: Optional[str] = Query(None)):
    session = SessionLocal()
    try:
        since = date.today() - timedelta(days=days)
        q = session.query(FareQuote).filter(FareQuote.route_code == route_code)
        if data_mode != "REAL_HISTORICAL":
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


@app.get("/api/sources")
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
                "health": s.health, "js_required": s.js_required,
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


@app.post("/api/collect/live")
def collect_live():
    """One polite REAL_LIVE sample. Classifies access; never bypasses CAPTCHA."""
    return _sanitize(run_live_sample())


@app.get("/api/reference")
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


@app.get("/api/validation")
@app.get("/api/v1/validation")
def validation():
    session = SessionLocal()
    try:
        hist = (session.query(IndexValue)
                .filter(IndexValue.level == "NATIONAL",
                        IndexValue.data_mode == "REAL_HISTORICAL")
                .order_by(IndexValue.period).all())
        off = (session.query(OfficialReferenceSeries)
               .filter(OfficialReferenceSeries.source == "MoSPI")
               .order_by(OfficialReferenceSeries.period_date).all())
        if not hist:
            raise HTTPException(404, "REAL_HISTORICAL index missing — run seed.py")
        daily = pd.DataFrame({
            "period": [r.period for r in hist],
            "index_value": [r.index_value for r in hist],
        })
        apx_m = monthly_mean(daily)
        official = pd.DataFrame({
            "period_date": [r.period_date for r in off],
            "index_value": [r.index_value for r in off],
        })
        metrics = aligned_metrics(apx_m.rename(columns={"index_value": "index_value"}), official)
        live = (session.query(IndexValue)
                .filter(IndexValue.level == "NATIONAL",
                        IndexValue.data_mode == "REAL_LIVE")
                .order_by(IndexValue.period).all())
        return _sanitize({
            "data_mode_backtest": "REAL_HISTORICAL",
            "disclaimer": "Official monthly values are held constant across days of the month. "
                          "They are not daily observations. Historical quotes are a dated micro-panel, "
                          "not MoSPI CPI unpacked into tickets. REAL_LIVE is a separate overlay.",
            "span": {
                "start": hist[0].period.isoformat(),
                "end": hist[-1].period.isoformat(),
                "n_days": len(hist),
            },
            "historical_daily": [
                {"date": r.period.isoformat(), "apx": r.index_value,
                 "coverage_pct": r.coverage_pct} for r in hist
            ],
            "official_step": official_step_line(
                official, [r.period.isoformat() for r in hist]),
            "apx_monthly": [
                {"period_date": pd.Timestamp(r["period_date"]).date().isoformat(),
                 "apx": float(r["index_value"])}
                for _, r in apx_m.iterrows()
            ],
            "official_monthly": [
                {"period_date": r.period_date.isoformat() if r.period_date else None,
                 "index": r.index_value, "inflation": r.inflation,
                 "sector": r.sector, "code": r.official_code}
                for r in off
            ],
            "metrics": metrics,
            "dgca": dgca_backtest_payload(),
            "live_overlay": [
                {"date": r.period.isoformat(), "apx": r.index_value}
                for r in live
            ],
        })
    finally:
        session.close()


@app.get("/api/diagnostics")
def diagnostics(data_mode: str = Query("CONTROLLED")):
    session = SessionLocal()
    try:
        windows = (session.query(IndexValue)
                   .filter(IndexValue.level == "WINDOW",
                           IndexValue.data_mode == data_mode)
                   .order_by(IndexValue.period).all())
        by_w = {}
        for r in windows:
            by_w.setdefault(r.key, []).append({
                "date": r.period.isoformat(), "index_value": r.index_value,
            })
        # Elasticity: latest window index ratio W01 / W45
        latest = {}
        for key, series in by_w.items():
            if series:
                latest[key] = series[-1]["index_value"]
        elasticity = None
        if "W01" in latest and "W45" in latest and latest["W45"]:
            elasticity = {
                "t_plus_1": latest["W01"],
                "t_plus_45": latest["W45"],
                "ratio": round(latest["W01"] / latest["W45"], 3),
                "note": "Same-day window indices; T+1 vs T+45 is the lead-time price surface.",
            }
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
            "windows": by_w,
            "elasticity": elasticity,
            "heatmap": heatmap,
        })
    finally:
        session.close()
