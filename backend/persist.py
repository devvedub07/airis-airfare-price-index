"""Persistence helpers shared by seed, ingest and the collection job."""

from __future__ import annotations

import hashlib
import json
import logging

import pandas as pd

from .db import FareQuote, IndexValue, SessionLocal
from .timeutil import utcnow

log = logging.getLogger("airis.persist")

BASE_FARE_KEY = "BASE_FARE"


def _clean_val(v):
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    return v


def _quote_obj(r: dict, run_id: int | None, data_mode: str) -> FareQuote:
    g = lambda k: _clean_val(r.get(k))       # noqa: E731
    fare = g("fare")
    return FareQuote(
        observation_id=g("observation_id"),
        observed_at=utcnow(),
        collection_date=r["collection_date"],
        route_code=r["route_code"],
        departure_date=r["departure_date"],
        booking_window=r["booking_window"],
        days_ahead=int(r["days_ahead"]),
        source_code=r["source_code"],
        source_kind=g("source_kind") or "UNKNOWN",
        source_type=g("source_type"),
        airline=g("airline"),
        flight_number=g("flight_number"),
        cabin=g("cabin") or "ECONOMY",
        fare_type=g("fare_type"),
        fare=fare,
        base_fare=g("base_fare"),
        taxes=g("taxes"),
        udf_fee=g("udf_fee"),
        convenience_fee=g("convenience_fee"),
        other_fees=g("other_fees"),
        stops=int(g("stops") or 0),
        depart_hour=(int(g("depart_hour")) if g("depart_hour") is not None else None),
        availability=g("availability") or "AVAILABLE",
        collection_status=g("collection_status") or "OK",
        data_mode=data_mode,
        is_valid=bool(r.get("is_valid", True)),
        reject_reason=g("reject_reason"),
        run_id=run_id,
    )


def persist_quotes(df: pd.DataFrame, run_id: int | None, data_mode: str) -> int:
    session = SessionLocal()
    try:
        objs = [_quote_obj(r, run_id, data_mode) for r in df.to_dict("records")]
        session.bulk_save_objects(objs)
        session.commit()
        log.info("persisted %d %s quotes", len(objs), data_mode)
        return len(objs)
    finally:
        session.close()


def _rows(frame: pd.DataFrame, level: str, key_col, data_mode: str, run_id,
          fixed_key: str | None = None, extra=()):
    objs = []
    for _, r in frame.iterrows():
        objs.append(IndexValue(
            period=r["collection_date"], level=level,
            key=fixed_key or (str(r[key_col]) if key_col else "ALL"),
            index_value=r["index_value"],
            index_sa=r.get("index_sa") if "index_sa" in extra else None,
            mom_pct=r.get("mom_pct") if "mom_pct" in extra else None,
            yoy_pct=r.get("yoy_pct") if "yoy_pct" in extra else None,
            n_quotes=int(r["n_quotes"]),
            coverage_pct=r.get("coverage_pct"),
            std_error=r.get("std_error") if "std_error" in extra else None,
            data_mode=data_mode, run_id=run_id,
        ))
    return objs


def persist_index(results: dict, data_mode: str, run_id: int | None = None,
                  basis: str = "fare") -> int:
    """Replace the stored index for `data_mode`.

    basis="fare"       total fare: every level (national, route, window, ...)
    basis="base_fare"  base fare only: the national series under key BASE_FARE
    """
    session = SessionLocal()
    try:
        if basis == "fare":
            session.query(IndexValue).filter(
                IndexValue.data_mode == data_mode,
                IndexValue.key != BASE_FARE_KEY).delete()
            objs = _rows(results["national"], "NATIONAL", None, data_mode, run_id,
                         extra=("index_sa", "mom_pct", "yoy_pct", "std_error"))
            objs += _rows(results["routes"], "ROUTE", "route_code", data_mode, run_id)
            for name, level, kc in (("windows", "WINDOW", "booking_window"),
                                    ("weekly", "WEEKLY", None),
                                    ("monthly", "MONTHLY", None)):
                if name in results and results[name] is not None:
                    extra = ("mom_pct", "yoy_pct") if name == "monthly" else ()
                    objs += _rows(results[name], level, kc, data_mode, run_id, extra=extra)
        else:
            session.query(IndexValue).filter(
                IndexValue.data_mode == data_mode,
                IndexValue.key == BASE_FARE_KEY).delete()
            objs = _rows(results["national"], "NATIONAL", None, data_mode, run_id,
                         fixed_key=BASE_FARE_KEY,
                         extra=("mom_pct", "yoy_pct", "std_error"))
        session.bulk_save_objects(objs)
        session.commit()
        log.info("persisted %d %s index rows (basis=%s)", len(objs), data_mode, basis)
        return len(objs)
    finally:
        session.close()


def stable_hash(payload) -> str:
    return hashlib.sha256(
        json.dumps(payload, default=str, sort_keys=True).encode()
    ).hexdigest()[:16]
