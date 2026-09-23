"""MoSPI / eSankhyiki official airfare CPI importer. Never writes fare_quotes."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from ..config import MOSPI_CSV
from ..db import OfficialReferenceSeries, SessionLocal
from ..timeutil import utcnow

MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
}


def period_date(year, month_name) -> date:
    m = MONTHS[str(month_name).strip().lower()]
    return date(int(year), m, 1)


def import_csv(path: Path | None = None) -> int:
    path = Path(path or MOSPI_CSV)
    df = pd.read_csv(path)
    session = SessionLocal()
    n = 0
    try:
        session.query(OfficialReferenceSeries).filter(
            OfficialReferenceSeries.source == "MoSPI"
        ).delete()
        for _, r in df.iterrows():
            extra = {
                "base_year": r.get("base_year"),
                "month_code": r.get("month_code"),
                "series": r.get("series"),
                "imputation": r.get("imputation"),
                "value": r.get("value"),
            }
            session.add(OfficialReferenceSeries(
                source="MoSPI",
                dataset="CPI Airfare eSankhyiki",
                reference_period=f"{int(r['year'])}-{str(r['month']).strip()}",
                period_date=period_date(r["year"], r["month"]),
                geography=str(r.get("state", "")),
                sector=str(r.get("sector", "")),
                division=str(r.get("division", "")),
                group_name=str(r.get("group", "")),
                class_name=str(r.get("class", "")),
                subclass=str(r.get("sub_class", "")),
                item=str(r.get("item", "")),
                official_code=str(r.get("code", "")),
                weight=float(r["weight"]) if pd.notna(r.get("weight")) else None,
                index_value=float(r["index"]) if pd.notna(r.get("index")) else None,
                inflation=float(r["inflation"]) if pd.notna(r.get("inflation")) else None,
                extra=json.dumps(extra, default=str),
                imported_at=utcnow(),
            ))
            n += 1
        session.commit()
    finally:
        session.close()
    return n
