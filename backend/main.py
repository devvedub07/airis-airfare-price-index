"""
FastAPI service layer. Thin on purpose - all statistical logic lives in
`index_engine.py` / `cleaning.py`; this module only serves it and handles a
few live actions (trigger a fresh collection run).
"""

from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Optional

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .config import BOOKING_WINDOWS, CPI_AIRFARE_WEIGHT_PCT, ROUTES, SOURCES
from .db import FareQuote, IndexValue, ScrapeRun, SessionLocal, init_db
from .index_engine import (add_growth_rates, compute_all, cpi_contribution,
                           detect_surges, holt_forecast, seasonal_adjust)
from .cleaning import quality_report

app = FastAPI(title="airis — Real-time Airfare Price Index API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()

ROUTE_INFO = {r[0]: {"code": r[0], "origin": r[1], "destination": r[2],
                      "origin_city": r[3], "destination_city": r[4],
                      "weight": r[5]} for r in ROUTES}


def _sanitize(obj):
    """Recursively replace float NaN/Inf with None.

    pandas 3.0's ``DataFrame.where(cond, None)`` silently re-coerces back to
    NaN on float columns, so NaN has to be scrubbed post-``to_dict`` instead.
    Starlette's JSONResponse uses ``allow_nan=False`` (correctly — NaN is not
    valid JSON), so any that slip through 500 the request."""
    if isinstance(obj, float):
        return None if (math.isnan(obj) or math.isinf(obj)) else obj
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(v) for v in obj]
    return obj


def _records(df: pd.DataFrame) -> list:
    """DataFrame -> JSON-safe list of dicts (NaN -> None)."""
    return _sanitize(df.to_dict("records"))


def _quotes_df(session, since: Optional[date] = None) -> pd.DataFrame:
    q = session.query(FareQuote)
    if since:
        q = q.filter(FareQuote.collection_date >= since)
    rows = q.all()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([{
        "collection_date": r.collection_date, "route_code": r.route_code,
        "departure_date": r.departure_date, "booking_window": r.booking_window,
        "days_ahead": r.days_ahead, "source_code": r.source_code,
        "source_kind": r.source_kind, "airline": r.airline, "fare": r.fare,
        "stops": r.stops, "is_valid": r.is_valid, "reject_reason": r.reject_reason,
    } for r in rows])


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/meta")
def meta():
    """Basket composition, sources, methodology parameters - for the
    'About this index' panel."""
    return {
        "routes": list(ROUTE_INFO.values()),
        "booking_windows": [
            {"label": w[0], "days_ahead": w[1], "consumer_weight": w[2],
             "surcharge_multiplier": w[3]} for w in BOOKING_WINDOWS
        ],
        "sources": [
            {"code": s[0], "name": s[1], "kind": s[2]} for s in SOURCES
        ],
        "cpi_airfare_weight_pct": CPI_AIRFARE_WEIGHT_PCT,
    }


@app.get("/api/index/national")
def national_index(days: int = Query(395, ge=1, le=1000)):
    """Daily national index, seasonally-adjusted series, MoM/YoY, and a
    30-day nowcast — everything the headline chart needs in one call."""
    session = SessionLocal()
    try:
        since = date.today() - timedelta(days=days)
        rows = (session.query(IndexValue)
                       .filter(IndexValue.level == "NATIONAL",
                              IndexValue.period >= since)
                       .order_by(IndexValue.period).all())
        if not rows:
            raise HTTPException(404, "Index not computed yet — run seed.py")
        df = pd.DataFrame([{
            "date": r.period.isoformat(), "index_value": r.index_value,
            "index_sa": r.index_sa, "mom_pct": r.mom_pct, "yoy_pct": r.yoy_pct,
            "n_quotes": r.n_quotes, "coverage_pct": r.coverage_pct,
        } for r in rows])

        series = pd.Series(df["index_value"].values, index=pd.to_datetime(df["date"]))
        forecast = holt_forecast(series, horizon=30)
        last_date = pd.to_datetime(df["date"].iloc[-1])
        forecast_dates = [(last_date + timedelta(days=i + 1)).date().isoformat()
                          for i in range(len(forecast))]

        latest = df.iloc[-1]
        return _sanitize({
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
            },
            "cpi_contribution": cpi_contribution(df.rename(
                columns={"date": "collection_date"})),
        })
    finally:
        session.close()


@app.get("/api/index/routes")
def route_indices(days: int = Query(120, ge=1, le=1000)):
    """Latest index value per route, plus its own 120-day series, for the
    route-comparison view."""
    session = SessionLocal()
    try:
        since = date.today() - timedelta(days=days)
        rows = (session.query(IndexValue)
                       .filter(IndexValue.level == "ROUTE", IndexValue.period >= since)
                       .order_by(IndexValue.period).all())
        if not rows:
            raise HTTPException(404, "Index not computed yet — run seed.py")
        df = pd.DataFrame([{
            "date": r.period.isoformat(), "route_code": r.key,
            "index_value": r.index_value, "n_quotes": r.n_quotes,
            "coverage_pct": r.coverage_pct,
        } for r in rows])

        out = []
        for code, g in df.groupby("route_code"):
            g = g.sort_values("date")
            info = ROUTE_INFO.get(code, {})
            first, last = g.iloc[0], g.iloc[-1]
            out.append({
                "route_code": code,
                "label": f"{info.get('origin_city','?')} \u2192 {info.get('destination_city','?')}",
                "weight": info.get("weight"),
                "latest_index": round(float(last["index_value"]), 2),
                "change_pct": round(100 * (last["index_value"] / first["index_value"] - 1), 2),
                "series": _records(g[["date", "index_value"]]),
            })
        out.sort(key=lambda r: -(r["weight"] or 0))
        return _sanitize({"routes": out})
    finally:
        session.close()


@app.get("/api/alerts")
def alerts(days: int = Query(120, ge=1, le=1000)):
    """Fare-surge / fare-drop alerts from the route-level index."""
    session = SessionLocal()
    try:
        since = date.today() - timedelta(days=days)
        rows = (session.query(IndexValue)
                       .filter(IndexValue.level == "ROUTE", IndexValue.period >= since)
                       .order_by(IndexValue.period).all())
        df = pd.DataFrame([{
            "collection_date": r.period, "route_code": r.key,
            "index_value": r.index_value,
        } for r in rows])
        if df.empty:
            return {"alerts": []}
        hits = detect_surges(df)
        for h in hits:
            info = ROUTE_INFO.get(h["route_code"], {})
            h["label"] = f"{info.get('origin_city','?')} \u2192 {info.get('destination_city','?')}"
        return _sanitize({"alerts": hits[:25]})
    finally:
        session.close()


@app.get("/api/quality")
def quality(days: int = Query(30, ge=1, le=1000)):
    """Data-quality panel: rejection rates by reason, coverage, run log."""
    session = SessionLocal()
    try:
        since = date.today() - timedelta(days=days)
        df = _quotes_df(session, since)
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

        runs = (session.query(ScrapeRun).order_by(ScrapeRun.id.desc()).limit(10).all())
        run_rows = [{
            "id": r.id, "started_at": r.started_at.isoformat() if r.started_at else None,
            "mode": r.mode, "collected": r.collected, "rejected": r.rejected,
            "status": r.status, "note": r.note,
        } for r in runs]

        return _sanitize({"summary": qr, "by_source": source_rows, "recent_runs": run_rows})
    finally:
        session.close()


@app.get("/api/route/{route_code}/fares")
def route_fare_detail(route_code: str, days: int = Query(30, ge=1, le=365)):
    """Raw fare points for one route — powers the 'inspect the data' drill-down
    so judges can see this isn't a black box."""
    session = SessionLocal()
    try:
        since = date.today() - timedelta(days=days)
        rows = (session.query(FareQuote)
                       .filter(FareQuote.route_code == route_code,
                              FareQuote.collection_date >= since)
                       .order_by(FareQuote.collection_date.desc())
                       .limit(500).all())
        if not rows:
            raise HTTPException(404, f"No data for route {route_code}")
        return _sanitize({"route_code": route_code, "quotes": [{
            "collection_date": r.collection_date.isoformat(),
            "departure_date": r.departure_date.isoformat(),
            "booking_window": r.booking_window, "source_code": r.source_code,
            "airline": r.airline, "fare": r.fare, "stops": r.stops,
            "is_valid": r.is_valid, "reject_reason": r.reject_reason,
        } for r in rows]})
    finally:
        session.close()
