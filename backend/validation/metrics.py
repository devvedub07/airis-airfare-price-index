"""Validation: monthly AIRIS index vs official series. Never unpacks monthly into daily quotes."""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd


def monthly_mean(daily: pd.DataFrame, date_col="period", value_col="index_value") -> pd.DataFrame:
    d = daily.copy()
    d[date_col] = pd.to_datetime(d[date_col])
    d["month"] = d[date_col].dt.to_period("M")
    out = d.groupby("month", as_index=False)[value_col].mean()
    out["period_date"] = out["month"].dt.to_timestamp()
    return out


def aligned_metrics(apx_monthly: pd.DataFrame, official: pd.DataFrame) -> dict:
    """Compare month-to-month *changes*, not raw levels (bases differ)."""
    a = apx_monthly.rename(columns={"index_value": "apx"}).copy()
    o = official.rename(columns={"index_value": "official"}).copy()
    a["period_date"] = pd.to_datetime(a["period_date"])
    o["period_date"] = pd.to_datetime(o["period_date"])
    m = a.merge(o[["period_date", "official"]], on="period_date", how="inner")
    if len(m) < 2:
        return {
            "n_months": int(len(m)),
            "note": "Need at least two overlapping months to compare growth rates.",
            "mae": None, "rmse": None, "correlation": None,
            "direction_agreement_pct": None, "tracking_error": None,
        }
    m = m.sort_values("period_date")
    m["apx_mom"] = m["apx"].pct_change() * 100
    m["off_mom"] = m["official"].pct_change() * 100
    g = m.dropna(subset=["apx_mom", "off_mom"])
    if g.empty:
        return {"n_months": int(len(m)), "mae": None, "rmse": None,
                "correlation": None, "direction_agreement_pct": None,
                "tracking_error": None}
    err = g["apx_mom"] - g["off_mom"]
    corr = float(g["apx_mom"].corr(g["off_mom"])) if len(g) >= 3 else None
    # MAPE is deliberately absent: month-on-month changes sit near zero, so a
    # percentage error explodes (it once printed 1,372%) without meaning anything.
    both = g[(g["apx_mom"] != 0) & (g["off_mom"] != 0)]
    direction = (float(100 * (np.sign(both["apx_mom"]) == np.sign(both["off_mom"])).mean())
                 if len(both) else None)
    return {
        "n_months": int(len(m)),
        "n_growth_points": int(len(g)),
        "mae": round(float(np.mean(np.abs(err))), 4),
        "rmse": round(float(np.sqrt(np.mean(err ** 2))), 4),
        "correlation": round(corr, 4) if corr is not None and np.isfinite(corr) else None,
        "direction_agreement_pct": round(direction, 1) if direction is not None else None,
        "tracking_error": round(float(np.std(err, ddof=1)), 4) if len(g) > 1 else None,
        "method": "MoM percent-change comparison after monthly mean of the daily airis index. "
                  "Official monthly is a step/hold reference, not daily observations. "
                  "Meaningful only on real observations.",
    }


def official_step_line(official: pd.DataFrame, daily_dates: list) -> list[dict]:
    """Hold each monthly official index across days of that month."""
    if official.empty:
        return []
    o = official.copy()
    o["period_date"] = pd.to_datetime(o["period_date"])
    o["month"] = o["period_date"].dt.to_period("M")
    by_m = {str(p): float(v) for p, v in zip(o["month"], o["index_value"])}
    out = []
    for d in daily_dates:
        dt = pd.to_datetime(d)
        key = str(dt.to_period("M"))
        if key in by_m:
            out.append({
                "date": dt.date().isoformat() if hasattr(dt, "date") else str(d)[:10],
                "official_monthly_held": by_m[key],
            })
    return out
