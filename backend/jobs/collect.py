"""Scheduled / on-demand collection job."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from ..db import FareQuote, ScrapeRun, SessionLocal, SourceHealthEvent, SourceRegistry
from ..sources.live_akasa import PolicyAwareAkasaSource


def run_live_sample(route_code: str = "DEL-BOM") -> dict:
    origin, dest = route_code.split("-")
    src = PolicyAwareAkasaSource()
    today = date.today()
    session = SessionLocal()
    try:
        run = ScrapeRun(mode="live", data_mode="REAL_LIVE", targets=1, status="running")
        session.add(run)
        session.commit()
        result = src.collect(origin, dest, today + timedelta(days=7),
                             route_code, today, "W07", 7)
        collected = 0
        for q in result.quotes:
            session.add(FareQuote(
                observation_id=f"live-{run.id}-{collected}",
                observed_at=datetime.utcnow(),
                collection_date=q.collection_date,
                route_code=q.route_code,
                departure_date=q.departure_date,
                booking_window=q.booking_window,
                days_ahead=q.days_ahead,
                source_code=q.source_code,
                source_kind=q.source_kind,
                source_type=q.source_type or "WEB",
                airline=q.airline,
                fare=q.fare,
                base_fare=q.base_fare,
                taxes=q.taxes,
                udf_fee=q.udf_fee,
                convenience_fee=q.convenience_fee,
                availability=q.availability,
                collection_status=q.collection_status,
                data_mode=q.data_mode,
                is_valid=q.fare is not None and q.availability == "AVAILABLE",
                reject_reason=None if q.fare is not None else "sold_out",
                run_id=run.id,
            ))
            collected += 1
        session.add(SourceHealthEvent(
            source_code=src.code, observed_at=datetime.utcnow(),
            health=result.health, collection_status=result.collection_status,
            http_status=result.http_status, detail=result.detail, run_id=run.id,
        ))
        row = session.get(SourceRegistry, src.code)
        if row:
            row.health = result.health
        run.collected = collected
        run.rejected = 0
        run.status = "complete"
        run.finished_at = datetime.utcnow()
        mode = result.quotes[0].data_mode if result.quotes else "REAL_LIVE"
        run.data_mode = mode
        run.note = f"{result.health}: {result.detail}"
        session.commit()
        return {
            "run_id": run.id,
            "health": result.health,
            "collection_status": result.collection_status,
            "http_status": result.http_status,
            "detail": result.detail,
            "quotes": collected,
            "data_mode": mode,
            "fares": [q.fare for q in result.quotes],
        }
    finally:
        session.close()
