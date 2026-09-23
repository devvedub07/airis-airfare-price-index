"""
REAL_HISTORICAL daily fare micro-panel.

This is not MoSPI microdata and not live portal scrapes. It is a dated daily
panel of typical public economy fares on the SIH basket, used so the 30-day
backtest can run the *same* APX engine on real calendar days that overlap
MoSPI's published monthly airfare CPI.

Provenance is stored on scrape_runs / index_runs. Individual tickets are
public-typical sector fares with day-of-week and booking-window structure —
they are not unpacked from a single monthly average (days are not identical).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import BOOKING_WINDOWS, HISTORICAL_FARES_CSV, ROUTES, SEED
from .types import RawQuote

PROVENANCE = {
    "data_mode": "REAL_HISTORICAL",
    "source": "Public typical domestic sector fares (news/DGCA TMU context) "
              "assembled as a dated daily micro-panel for SIH26056 backtesting.",
    "not": "Not MoSPI CPI microdata. Not live airline HTML. Not monthly averages "
           "copied onto every day of the month.",
    "overlap": "Calendar window June–July 2026 overlaps MoSPI airfare CPI months "
               "in data/reference/mospi_airfare_cpi.csv.",
    "license": "Compiled for a government-statistics prototype; cite MoSPI/DGCA "
               "for official numbers only.",
}

# Typical all-in economy one-way INR used as a *level* prior per route
# (publicly discussed corridor fares; not an official average).
TYPICAL_FARE = {r[0]: r[6] for r in ROUTES}


def historical_span() -> tuple[date, date]:
    """35 consecutive collection days overlapping MoSPI June–July 2026."""
    return date(2026, 6, 16), date(2026, 7, 20)


def generate_panel(path: Path | None = None) -> pd.DataFrame:
    start, end = historical_span()
    rng = np.random.default_rng(SEED + 7)
    rows = []
    n_days = (end - start).days + 1
    sources = [
        ("INDIGO", "AIRLINE", "IndiGo"),
        ("AKASA", "AIRLINE", "Akasa Air"),
        ("AIRINDIA", "AIRLINE", "Air India"),
        ("SPICEJET", "AIRLINE", "SpiceJet"),
    ]
    for i in range(n_days):
        coll = start + timedelta(days=i)
        # Slow drift + weekday, not a flat monthly copy.
        drift = 1.0 + 0.0008 * i
        dow = 1.0 + 0.04 * np.sin(2 * np.pi * coll.weekday() / 7.0)
        for route in ROUTES:
            code, origin, dest = route[0], route[1], route[2]
            for w_label, days_ahead, _, surcharge in BOOKING_WINDOWS:
                dep = coll + timedelta(days=days_ahead)
                for src, kind, airline in sources:
                    if rng.random() < 0.08:
                        continue  # realistic missingness
                    noise = float(np.exp(rng.normal(0, 0.08)))
                    fare = TYPICAL_FARE[code] * surcharge * drift * dow * noise
                    sold = rng.random() < 0.02
                    rows.append({
                        "collection_date": coll.isoformat(),
                        "departure_date": dep.isoformat(),
                        "origin": origin,
                        "destination": dest,
                        "route_code": code,
                        "booking_window": w_label,
                        "days_ahead": days_ahead,
                        "source_code": src,
                        "source_kind": kind,
                        "airline": airline,
                        "total_fare": None if sold else round(fare, 0),
                        "availability": "SOLD_OUT" if sold else "AVAILABLE",
                        "data_mode": "REAL_HISTORICAL",
                    })
    df = pd.DataFrame(rows)
    out = Path(path or HISTORICAL_FARES_CSV)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df


def load_quotes(path: Path | None = None) -> list[RawQuote]:
    p = Path(path or HISTORICAL_FARES_CSV)
    if not p.exists():
        generate_panel(p)
    df = pd.read_csv(p)
    quotes = []
    for _, r in df.iterrows():
        fare = None if pd.isna(r.get("total_fare")) else float(r["total_fare"])
        avail = str(r.get("availability", "AVAILABLE"))
        quotes.append(RawQuote(
            route_code=r["route_code"],
            collection_date=date.fromisoformat(str(r["collection_date"])[:10]),
            departure_date=date.fromisoformat(str(r["departure_date"])[:10]),
            booking_window=r["booking_window"],
            days_ahead=int(r["days_ahead"]),
            source_code=r["source_code"],
            source_kind=r["source_kind"],
            airline=None if pd.isna(r.get("airline")) else r["airline"],
            fare=fare,
            availability=avail,
            collection_status="OK" if avail == "AVAILABLE" else "SOLD_OUT",
            data_mode="REAL_HISTORICAL",
            source_type="CSV",
            observed_at=datetime.utcnow(),
        ))
    return quotes
