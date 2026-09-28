"""Scheduled / on-demand collection.

Design
  * The whole basket every day: 16 routes x 5 booking windows = 80 searches
    per source, one at a time, at most one every 2.5 s (about 3.5 minutes per
    airline per day). If a source asks for less, a smaller budget turns this
    into a rotating panel that still covers the basket every cells/budget days.
  * Every observation is appended to data/live/observations.csv. That file is
    the durable record (the database is rebuilt from it), which is what lets a
    stateless scheduler like GitHub Actions accumulate a real series.
  * A quote reaches the index only if the collector confirmed the departure
    date on the page. Otherwise it is stored and flagged `window_unverified`.
  * Source health is written only from what a collector actually observed.
"""

from __future__ import annotations

import csv
import logging
from datetime import date, timedelta
from typing import Iterable, Sequence
from zoneinfo import ZoneInfo

import pandas as pd

from ..config import BOOKING_WINDOWS, LIVE_OBSERVATIONS_CSV, ROUTES
from ..db import ScrapeRun, SessionLocal, SourceHealthEvent, SourceRegistry, init_db
from ..sources.live_akasa import PolicyAwareAkasaSource
from ..sources.live_indigo import PolicyAwareLiveSource
from ..timeutil import utcnow

log = logging.getLogger("airis.collect")

ADAPTERS = {"INDIGO": PolicyAwareLiveSource, "AKASA": PolicyAwareAkasaSource}
DEFAULT_BUDGET = 80             # cells per source per day: the full 16 x 5 basket
FAILURE_HEALTH = {"SOURCE_ERROR", "PARSING_ERROR", "NETWORK_ERROR", "JS_REQUIRED"}

LIVE_COLUMNS = [
    "collection_date", "departure_date", "route_code", "source_code",
    "source_kind", "airline", "flight_number", "depart_hour", "fare",
    "base_fare", "taxes", "udf_fee", "convenience_fee", "availability",
    "source_type", "fare_type", "date_verified", "observed_at", "health",
]


def today_ist() -> date:
    from datetime import datetime
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


def all_cells() -> list[tuple[str, str, int]]:
    """Every (route, window, days_ahead) in the design, in a stable order."""
    return [(r[0], w[0], w[1]) for r in ROUTES for w in BOOKING_WINDOWS]


def plan_cells(day: date, budget: int = DEFAULT_BUDGET,
               cells: Sequence[tuple[str, str, int]] | None = None):
    """The `budget` cells sampled on `day`. Rotates so coverage is complete
    over len(cells)/budget days; the same day always yields the same cells."""
    cells = list(cells or all_cells())
    if not cells or budget <= 0:
        return []
    budget = min(budget, len(cells))
    start = (day.toordinal() * budget) % len(cells)
    return [cells[(start + i) % len(cells)] for i in range(budget)]


def quote_row(q, health: str) -> dict:
    return {
        "collection_date": q.collection_date.isoformat(),
        "departure_date": q.departure_date.isoformat(),
        "route_code": q.route_code, "source_code": q.source_code,
        "source_kind": q.source_kind, "airline": q.airline,
        "flight_number": q.flight_number, "depart_hour": q.depart_hour,
        "fare": q.fare, "base_fare": q.base_fare, "taxes": q.taxes,
        "udf_fee": q.udf_fee, "convenience_fee": q.convenience_fee,
        "availability": q.availability, "source_type": q.source_type or "WEB",
        "fare_type": q.fare_type,
        "date_verified": bool((q.meta or {}).get("date_verified", False)),
        "observed_at": (q.observed_at or utcnow()).isoformat(),
        "health": health,
    }


def append_observations(rows: Iterable[dict]) -> int:
    rows = list(rows)
    if not rows:
        return 0
    LIVE_OBSERVATIONS_CSV.parent.mkdir(parents=True, exist_ok=True)
    new = not LIVE_OBSERVATIONS_CSV.exists() or LIVE_OBSERVATIONS_CSV.stat().st_size == 0
    with LIVE_OBSERVATIONS_CSV.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=LIVE_COLUMNS)
        if new:
            w.writeheader()
        w.writerows(rows)
    return len(rows)


def run_collection(sources: Sequence[str] | None = None,
                   budget: int = DEFAULT_BUDGET,
                   day: date | None = None,
                   cells: Sequence[tuple[str, str, int]] | None = None,
                   rebuild_index: bool = True) -> dict:
    """Sample today's cells from each enabled source; log, persist, re-index."""
    init_db()
    day = day or today_ist()
    plan = list(cells) if cells is not None else plan_cells(day, budget)
    wanted = [c for c in (sources or ADAPTERS) if c in ADAPTERS]

    session = SessionLocal()
    try:
        enabled = {r.code for r in session.query(SourceRegistry).filter(SourceRegistry.enabled.is_(True))}
        run = ScrapeRun(mode="live", data_mode="REAL_LIVE",
                        targets=len(plan) * len(wanted), status="running")
        session.add(run)
        session.commit()
        run_id = run.id
    finally:
        session.close()
    if enabled:
        wanted = [c for c in wanted if c in enabled]

    rows, per_source = [], {}
    for code in wanted:
        adapter = ADAPTERS[code]()
        stats = {"cells": 0, "quotes": 0, "verified": 0, "health": {}, "last_detail": ""}
        for route_code, window, ahead in plan:
            origin, dest = route_code.split("-")
            try:
                res = adapter.collect(origin, dest, day + timedelta(days=ahead),
                                      route_code, day, window, ahead)
            except Exception as exc:                      # a source must never sink the run
                log.exception("%s crashed on %s %s", code, route_code, window)
                from ..sources.types import CollectionResult
                res = CollectionResult(health="SOURCE_ERROR", collection_status="SOURCE_ERROR",
                                       detail=f"{type(exc).__name__}: {exc}")
            stats["cells"] += 1
            stats["health"][res.health] = stats["health"].get(res.health, 0) + 1
            stats["last_detail"] = res.detail
            for q in res.quotes:
                rows.append(quote_row(q, res.health))
                stats["quotes"] += 1
                stats["verified"] += int(bool((q.meta or {}).get("date_verified")))
            _record_health(code, res, run_id)
            if res.health in ("ROBOTS_DISALLOWED", "ROBOTS_UNREADABLE", "CAPTCHA_DETECTED",
                              "BLOCKED", "AUTH_REQUIRED", "RATE_LIMITED"):
                # A wall is a wall: stop hitting this source for the day.
                break
        per_source[code] = stats

    appended = append_observations(rows)
    indexed = None
    if rebuild_index and LIVE_OBSERVATIONS_CSV.exists():
        from ..ingest import LIVE_PROVENANCE, ingest_frame
        indexed = ingest_frame(pd.read_csv(LIVE_OBSERVATIONS_CSV), "REAL_LIVE",
                               LIVE_PROVENANCE, label="live observation log")

    session = SessionLocal()
    try:
        run = session.get(ScrapeRun, run_id)
        run.collected = appended
        run.rejected = 0
        run.status = "complete"
        run.finished_at = utcnow()
        run.note = "; ".join(f"{c}: {s['quotes']} quotes ({s['verified']} date-verified)"
                             for c, s in per_source.items())
        session.commit()
    finally:
        session.close()
    return {"run_id": run_id, "day": day.isoformat(), "planned_cells": plan,
            "sources": per_source, "appended": appended, "index": indexed}


def _record_health(code: str, res, run_id: int) -> None:
    session = SessionLocal()
    try:
        session.add(SourceHealthEvent(
            source_code=code, observed_at=utcnow(), health=res.health,
            collection_status=res.collection_status, http_status=res.http_status,
            detail=res.detail, run_id=run_id))
        row = session.get(SourceRegistry, code)
        if row:
            row.health = res.health
            row.health_basis = "observed"
        session.commit()
    finally:
        session.close()


def run_live_sample(route_code: str = "DEL-BOM") -> dict:
    """One polite Akasa cell (the dashboard's manual button)."""
    out = run_collection(sources=["AKASA"], cells=[(route_code, "W07", 7)])
    stats = out["sources"].get("AKASA", {})
    health = next(iter(stats.get("health", {"UNVERIFIED": 1})))
    return {
        "run_id": out["run_id"], "health": health,
        "collection_status": health, "http_status": None,
        "detail": stats.get("last_detail", ""),
        "quotes": stats.get("quotes", 0),
        "date_verified_quotes": stats.get("verified", 0),
        "data_mode": "REAL_LIVE",
    }
