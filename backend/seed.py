"""Populate the database with a year of synthetic collection history, then
compute and persist the index. Run once: `python -m backend.seed`."""

from __future__ import annotations

import logging
from datetime import date, timedelta

import pandas as pd

from .cleaning import clean, quality_report
from .config import BOOKING_WINDOWS, ROUTES, SOURCES
from .db import FareQuote, IndexValue, Route, ScrapeRun, SessionLocal, reset_db
from .index_engine import compute_all
from .scrapers.synthetic import SyntheticSource

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("airis.seed")

HISTORY_DAYS = 395   # >1 year so YoY has something to compare against


def _next_weekday_offset(n_ahead: int) -> int:
    return n_ahead


def generate_history(history_days: int = HISTORY_DAYS) -> pd.DataFrame:
    origin_day = date.today() - timedelta(days=history_days)
    sources = [SyntheticSource(code, kind, origin_day) for code, _, kind, _ in SOURCES]

    rows = []
    for day_offset in range(history_days):
        collection_date = origin_day + timedelta(days=day_offset)
        for route in ROUTES:
            route_code = route[0]
            for w_label, days_ahead, _, _ in BOOKING_WINDOWS:
                departure_date = collection_date + timedelta(days=days_ahead)
                # not every source scraped every cell every day (missingness)
                for src in sources:
                    if src.rng.random() < 0.9:   # 90% scrape success by design
                        quotes = src.fetch(route_code, route[1], route[2],
                                            collection_date, departure_date,
                                            w_label, days_ahead)
                        for q in quotes:
                            rows.append(q.__dict__)
        if day_offset % 60 == 0:
            log.info("generated day %d/%d (%s)", day_offset, history_days, collection_date)

    df = pd.DataFrame(rows)
    log.info("raw quotes generated: %d", len(df))
    return df


def persist_quotes(df: pd.DataFrame, run_id: int):
    session = SessionLocal()
    try:
        records = df.to_dict("records")
        objs = [FareQuote(
            collection_date=r["collection_date"], route_code=r["route_code"],
            departure_date=r["departure_date"], booking_window=r["booking_window"],
            days_ahead=r["days_ahead"], source_code=r["source_code"],
            source_kind=r["source_kind"], airline=r.get("airline"),
            fare=r["fare"], base_fare=r.get("base_fare"), taxes=r.get("taxes"),
            stops=r.get("stops", 0), depart_hour=r.get("depart_hour"),
            is_valid=bool(r["is_valid"]), reject_reason=r.get("reject_reason"),
            run_id=run_id,
        ) for r in records]
        session.bulk_save_objects(objs)
        session.commit()
        log.info("persisted %d quotes", len(objs))
    finally:
        session.close()


def persist_index(nat: pd.DataFrame, routes_df: pd.DataFrame):
    session = SessionLocal()
    try:
        session.query(IndexValue).delete()
        objs = []
        for _, r in nat.iterrows():
            objs.append(IndexValue(
                period=r["collection_date"], level="NATIONAL", key="ALL",
                index_value=r["index_value"], index_sa=r.get("index_sa"),
                mom_pct=r.get("mom_pct"), yoy_pct=r.get("yoy_pct"),
                n_quotes=int(r["n_quotes"]), coverage_pct=r.get("coverage_pct"),
            ))
        for _, r in routes_df.iterrows():
            objs.append(IndexValue(
                period=r["collection_date"], level="ROUTE", key=r["route_code"],
                index_value=r["index_value"], n_quotes=int(r["n_quotes"]),
                coverage_pct=r.get("coverage_pct"),
            ))
        session.bulk_save_objects(objs)
        session.commit()
        log.info("persisted %d index rows", len(objs))
    finally:
        session.close()


def seed():
    reset_db()
    session = SessionLocal()
    try:
        session.bulk_save_objects([
            Route(code=r[0], origin=r[1], destination=r[2],
                  origin_city=r[3], destination_city=r[4], weight=r[5])
            for r in ROUTES
        ])
        run = ScrapeRun(mode="synthetic", targets=len(ROUTES) * len(BOOKING_WINDOWS) * len(SOURCES))
        session.add(run)
        session.commit()
        run_id = run.id
    finally:
        session.close()

    df = generate_history()
    df = clean(df)
    qr = quality_report(df)
    log.info("quality report: %s", qr)
    persist_quotes(df, run_id)

    results = compute_all(df)
    if results:
        persist_index(results["national"], results["routes"])

    session = SessionLocal()
    try:
        run = session.get(ScrapeRun, run_id)
        run.collected = qr["accepted"]
        run.rejected = qr["total"] - qr["accepted"]
        run.status = "complete"
        run.note = f"rejection_rate={qr['rejection_rate_pct']}%"
        session.commit()
    finally:
        session.close()

    log.info("seed complete.")


if __name__ == "__main__":
    seed()
