"""DGCA backtest inputs. Monthly traffic is public. Route-level average fares are not."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..config import DGCA_FARE_STATEMENTS_CSV, DGCA_TRAFFIC_CSV, MOSPI_CSV
from ..sources.dgca import load_traffic, traffic_coverage
from ..sources.mospi import period_date


def load_fare_statements(path: Path | None = None) -> pd.DataFrame:
    path = Path(path or DGCA_FARE_STATEMENTS_CSV)
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def mospi_percent_change(start: str, end: str, path: Path | None = None) -> dict | None:
    """Percent change in the airfare CPI between two YYYY-MM months. Levels are not daily."""
    path = Path(path or MOSPI_CSV)
    if not path.exists():
        return None
    df = pd.read_csv(path)
    df["period"] = [
        period_date(y, m).strftime("%Y-%m") for y, m in zip(df["year"], df["month"])
    ]
    by = {p: float(v) for p, v in zip(df["period"], df["index"]) if pd.notna(v)}
    if start not in by or end not in by or by[start] == 0:
        return None
    change = (by[end] / by[start] - 1.0) * 100.0
    return {
        "start": start,
        "end": end,
        "start_index": round(by[start], 2),
        "end_index": round(by[end], 2),
        "change_pct": round(change, 2),
        "series": "MoSPI CPI airfare 07.3.3.1.2.01",
    }


def dgca_backtest_payload() -> dict:
    traffic = load_traffic(DGCA_TRAFFIC_CSV) if DGCA_TRAFFIC_CSV.exists() else pd.DataFrame()
    coverage = traffic_coverage(traffic) if not traffic.empty else {"n_months": 0, "routes": []}
    statements = load_fare_statements()
    published = []
    for _, r in statements.iterrows():
        start = str(r["start_month"])
        end = str(r["end_month"])
        published.append({
            "statement": r["statement"],
            "change_pct": float(r["change_pct"]),
            "start": start,
            "end": end,
            "scope": r["scope"],
            "routes_disclosed": str(r["routes_disclosed"]).lower() == "yes",
            "source_title": r["source_title"],
            "source_url": r["source_url"],
            "note": r["note"],
            "mospi_same_span": mospi_percent_change(start, end),
        })
    return {
        "traffic": coverage,
        "average_fare": {
            "route_month_series_published": False,
            "statements": published,
            "method": (
                "DGCA city-pair files used here are monthly passenger counts, "
                "24 months from Aug 2024 through Jul 2026. Basket weights are the "
                "mean of those months. The Tariff Monitoring Unit's route-level "
                "monthly average fares were not released; the only published fare "
                "figure is the 72-sector aggregate. Missing route-months are left "
                "missing. MoSPI CPI airfare over the same span is a different series."
            ),
        },
    }
