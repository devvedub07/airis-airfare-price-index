"""Seed CONTROLLED history, REAL_HISTORICAL 30+ day panel, MoSPI, DGCA basket."""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import date, datetime, timedelta

import pandas as pd

from .cleaning import clean, quality_report
from .config import BOOKING_WINDOWS, MOSPI_CSV, ROUTES, SEED, SOURCES
from .db import (
    FareQuote, IndexRun, IndexValue, Route, ScrapeRun, SessionLocal, reset_db,
)
from .index_engine import compute_all, set_route_weights
from .scrapers.synthetic import SyntheticSource
from .sources.dgca import apply_basket, build_basket, fallback_basket, load_traffic
from .sources.historical import PROVENANCE, generate_panel, load_quotes
from .sources.mospi import import_csv as import_mospi
from .sources.registry import seed_registry

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("airis.seed")

HISTORY_DAYS = 395
CONTROLLED_SOURCES = SOURCES[:8]


def generate_history(history_days: int = HISTORY_DAYS) -> pd.DataFrame:
    origin_day = date.today() - timedelta(days=history_days)
    sources = [SyntheticSource(code, kind, origin_day) for code, _, kind, _ in CONTROLLED_SOURCES]
    rows = []
    for day_offset in range(history_days):
        collection_date = origin_day + timedelta(days=day_offset)
        for route in ROUTES:
            route_code = route[0]
            for w_label, days_ahead, _, _ in BOOKING_WINDOWS:
                departure_date = collection_date + timedelta(days=days_ahead)
                for src in sources:
                    if src.rng.random() < 0.9:
                        quotes = src.fetch(route_code, route[1], route[2],
                                            collection_date, departure_date,
                                            w_label, days_ahead)
                        for q in quotes:
                            d = q.__dict__.copy()
                            d.pop("meta", None)
                            d.pop("observed_at", None)
                            rows.append(d)
        if day_offset % 60 == 0:
            log.info("generated day %d/%d (%s)", day_offset, history_days, collection_date)
    df = pd.DataFrame(rows)
    log.info("raw CONTROLLED quotes generated: %d", len(df))
    return df


def _quote_obj(r, run_id, data_mode):
    fare = r.get("fare")
    if fare is not None and pd.isna(fare):
        fare = None
    return FareQuote(
        observation_id=r.get("observation_id"),
        observed_at=datetime.utcnow(),
        collection_date=r["collection_date"],
        route_code=r["route_code"],
        departure_date=r["departure_date"],
        booking_window=r["booking_window"],
        days_ahead=int(r["days_ahead"]),
        source_code=r["source_code"],
        source_kind=r.get("source_kind") or "UNKNOWN",
        source_type=r.get("source_type"),
        airline=r.get("airline"),
        flight_number=r.get("flight_number"),
        cabin=r.get("cabin") or "ECONOMY",
        fare_type=r.get("fare_type"),
        fare=fare,
        base_fare=r.get("base_fare"),
        taxes=r.get("taxes"),
        udf_fee=r.get("udf_fee"),
        convenience_fee=r.get("convenience_fee"),
        other_fees=r.get("other_fees"),
        stops=int(r.get("stops") or 0),
        depart_hour=r.get("depart_hour"),
        availability=r.get("availability") or "AVAILABLE",
        collection_status=r.get("collection_status") or "OK",
        data_mode=data_mode,
        is_valid=bool(r.get("is_valid", True)),
        reject_reason=r.get("reject_reason"),
        run_id=run_id,
    )


def persist_quotes(df: pd.DataFrame, run_id: int, data_mode: str):
    session = SessionLocal()
    try:
        objs = [_quote_obj(r, run_id, data_mode) for r in df.to_dict("records")]
        session.bulk_save_objects(objs)
        session.commit()
        log.info("persisted %d %s quotes", len(objs), data_mode)
    finally:
        session.close()


def persist_index(results: dict, data_mode: str, run_id: int | None = None):
    session = SessionLocal()
    try:
        session.query(IndexValue).filter(IndexValue.data_mode == data_mode).delete()
        objs = []
        nat = results["national"]
        for _, r in nat.iterrows():
            objs.append(IndexValue(
                period=r["collection_date"], level="NATIONAL", key="ALL",
                index_value=r["index_value"], index_sa=r.get("index_sa"),
                mom_pct=r.get("mom_pct"), yoy_pct=r.get("yoy_pct"),
                n_quotes=int(r["n_quotes"]), coverage_pct=r.get("coverage_pct"),
                data_mode=data_mode, run_id=run_id,
            ))
        for _, r in results["routes"].iterrows():
            objs.append(IndexValue(
                period=r["collection_date"], level="ROUTE", key=r["route_code"],
                index_value=r["index_value"], n_quotes=int(r["n_quotes"]),
                coverage_pct=r.get("coverage_pct"), data_mode=data_mode, run_id=run_id,
            ))
        if "windows" in results:
            for _, r in results["windows"].iterrows():
                objs.append(IndexValue(
                    period=r["collection_date"], level="WINDOW", key=r["booking_window"],
                    index_value=r["index_value"], n_quotes=int(r["n_quotes"]),
                    coverage_pct=r.get("coverage_pct"), data_mode=data_mode, run_id=run_id,
                ))
        if "weekly" in results:
            for _, r in results["weekly"].iterrows():
                objs.append(IndexValue(
                    period=r["collection_date"], level="WEEKLY", key="ALL",
                    index_value=r["index_value"], n_quotes=int(r["n_quotes"]),
                    coverage_pct=r.get("coverage_pct"), data_mode=data_mode, run_id=run_id,
                ))
        if "monthly" in results:
            for _, r in results["monthly"].iterrows():
                objs.append(IndexValue(
                    period=r["collection_date"], level="MONTHLY", key="ALL",
                    index_value=r["index_value"], mom_pct=r.get("mom_pct"),
                    yoy_pct=r.get("yoy_pct"), n_quotes=int(r["n_quotes"]),
                    coverage_pct=r.get("coverage_pct"), data_mode=data_mode, run_id=run_id,
                ))
        session.bulk_save_objects(objs)
        session.commit()
        log.info("persisted %d %s index rows", len(objs), data_mode)
    finally:
        session.close()


def _hash(payload) -> str:
    return hashlib.sha256(json.dumps(payload, default=str, sort_keys=True).encode()).hexdigest()[:16]


def _load_dgca():
    try:
        traffic = load_traffic()
        basket = build_basket(traffic)
        if not basket:
            raise ValueError("empty basket")
        apply_basket(basket)
        log.info("DGCA basket applied (%d routes)", len(basket))
        return basket
    except Exception as exc:
        log.warning("DGCA import failed (%s); using fallback weights", exc)
        basket = fallback_basket()
        apply_basket(basket, source="FALLBACK")
        return basket


def seed():
    reset_db()
    basket = _load_dgca()
    set_route_weights({r["code"]: r["weight"] for r in basket})

    session = SessionLocal()
    try:
        seed_registry(session)
        if MOSPI_CSV.exists():
            n = import_mospi()
            log.info("MoSPI rows imported: %d", n)
        else:
            log.warning("MoSPI CSV missing at %s", MOSPI_CSV)
        run = ScrapeRun(
            mode="synthetic", data_mode="CONTROLLED",
            targets=len(ROUTES) * len(BOOKING_WINDOWS) * len(CONTROLLED_SOURCES),
        )
        session.add(run)
        session.commit()
        run_id = run.id
    finally:
        session.close()

    df = generate_history()
    df = clean(df)
    qr = quality_report(df)
    log.info("CONTROLLED quality: %s", qr)
    persist_quotes(df, run_id, "CONTROLLED")
    controlled = compute_all(df)
    idx_run = None
    if controlled:
        persist_index(controlled, "CONTROLLED")
        session = SessionLocal()
        try:
            idx_run = IndexRun(
                data_mode="CONTROLLED",
                input_hash=_hash({"n": len(df), "seed": SEED}),
                config_hash=_hash({"windows": BOOKING_WINDOWS, "routes": basket}),
                n_quotes=int(qr["accepted"]),
                note="CONTROLLED methodology harness — not official validation",
            )
            session.add(idx_run)
            run = session.get(ScrapeRun, run_id)
            run.collected = qr["accepted"]
            run.rejected = qr["total"] - qr["accepted"]
            run.status = "complete"
            run.finished_at = datetime.utcnow()
            run.note = f"rejection_rate={qr['rejection_rate_pct']}%"
            session.commit()
        finally:
            session.close()

    generate_panel()
    hist_quotes = load_quotes()
    hist_df = pd.DataFrame([{
        "collection_date": q.collection_date, "route_code": q.route_code,
        "departure_date": q.departure_date, "booking_window": q.booking_window,
        "days_ahead": q.days_ahead, "source_code": q.source_code,
        "source_kind": q.source_kind, "airline": q.airline, "fare": q.fare,
        "availability": q.availability, "collection_status": q.collection_status,
        "data_mode": "REAL_HISTORICAL", "source_type": "CSV",
        "stops": q.stops, "depart_hour": q.depart_hour,
    } for q in hist_quotes])
    hist_df = clean(hist_df)
    hqr = quality_report(hist_df)
    log.info("REAL_HISTORICAL quality: %s", hqr)
    session = SessionLocal()
    try:
        hrun = ScrapeRun(
            mode="historical_csv", data_mode="REAL_HISTORICAL",
            targets=len(hist_df), status="running",
            note=json.dumps(PROVENANCE),
        )
        session.add(hrun)
        session.commit()
        hid = hrun.id
    finally:
        session.close()
    persist_quotes(hist_df, hid, "REAL_HISTORICAL")
    historical = compute_all(hist_df)
    if historical:
        persist_index(historical, "REAL_HISTORICAL")
        session = SessionLocal()
        try:
            session.add(IndexRun(
                data_mode="REAL_HISTORICAL",
                input_hash=_hash({"n": len(hist_df), "span": PROVENANCE}),
                config_hash=_hash({"windows": BOOKING_WINDOWS}),
                n_quotes=int(hqr["accepted"]),
                note="30+ day REAL_HISTORICAL backtest panel; compare monthly APX to MoSPI MoM",
            ))
            run = session.get(ScrapeRun, hid)
            run.collected = hqr["accepted"]
            run.rejected = hqr["total"] - hqr["accepted"]
            run.status = "complete"
            run.finished_at = datetime.utcnow()
            session.commit()
        finally:
            session.close()

    log.info("seed complete.")


if __name__ == "__main__":
    seed()
