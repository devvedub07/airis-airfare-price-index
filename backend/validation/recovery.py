"""Engine validation against a known truth.

The one thing a simulator is genuinely good for is checking the estimator:
because the generating model is explicit, the "right answer" can be computed
exactly, and the index engine is graded on how closely it recovers it from
noisy, incomplete quotes.

  truth      = the SAME index arithmetic (same base period, same weights,
               same window and route aggregation) run on the noise-free
               structural price surface: booking curve x trend x season x
               day-of-week x scripted shocks, with no source bias, promo
               shocks, inventory noise, missing sources or outlier cleaning.
  recovered  = the index the pipeline actually produces from the noisy quotes.

The gap between them is the estimator's error: what noise, missing sources
and cleaning cost. It says nothing about how well the index tracks real fares
(only real data can do that; see `python -m backend.ingest`).
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import BOOKING_WINDOWS, ROUTES, VALIDATION_DIR
from ..index_engine import compute_all
from ..scrapers.synthetic import SyntheticSource

RECOVERY_JSON = VALIDATION_DIR / "recovery.json"


def truth_quotes(origin_day: date, days: int, routes=None) -> pd.DataFrame:
    routes = routes or ROUTES
    rows = []
    for t in range(days):
        coll = origin_day + timedelta(days=t)
        for r in routes:
            for label, ahead, _, _ in BOOKING_WINDOWS:
                level = SyntheticSource.structural_level(
                    r[0], label, t, coll + timedelta(days=ahead))
                rows.append({"collection_date": coll, "route_code": r[0],
                             "booking_window": label, "source_code": "TRUTH",
                             "fare": float(level), "is_valid": True})
    return pd.DataFrame(rows)


def _metrics(recovered: pd.DataFrame, truth: pd.DataFrame) -> dict:
    m = recovered.merge(truth[["collection_date", "index_value"]],
                        on="collection_date", suffixes=("", "_truth"))
    if m.empty:
        return {"n_days": 0}
    err = m["index_value"] - m["index_value_truth"]
    out = {
        "n_days": int(len(m)),
        "bias": round(float(err.mean()), 3),
        "mae": round(float(err.abs().mean()), 3),
        "rmse": round(float(np.sqrt((err ** 2).mean())), 3),
        "max_abs_error": round(float(err.abs().max()), 3),
        "correlation": round(float(m["index_value"].corr(m["index_value_truth"])), 4),
    }
    if "std_error" in m.columns and m["std_error"].notna().any():
        se = m["std_error"].astype(float)
        inside = (err.abs() <= 1.96 * se)[se.notna()]
        out["mean_std_error"] = round(float(se.mean()), 3)
        out["ci95_coverage_pct"] = round(float(100 * inside.mean()), 1)
    return out


def _outage_stress(quotes: pd.DataFrame, truth: pd.DataFrame, origin_day: date,
                   days: int, source: str = "AIRINDIA") -> dict | None:
    """Knock out the highest-priced source for the second half of the series.

    Real prices did not move (the truth is unchanged), so any error against
    it is the design mistaking a change of composition for a change of price.
    """
    if source not in set(quotes["source_code"]):
        return None
    cut = origin_day + timedelta(days=days // 2)
    dates = pd.to_datetime(quotes["collection_date"]).dt.date
    kept = quotes[~((quotes["source_code"] == source) & (dates >= cut))]
    out = {"scenario": f"{source} (highest price level) goes offline from {cut}; "
                       "true prices are unchanged"}
    for name in ("matched", "pooled"):
        nat = compute_all(kept, method=name)["national"]
        m = nat.merge(truth[["collection_date", "index_value"]], on="collection_date",
                      suffixes=("", "_truth"))
        dts = pd.to_datetime(m["collection_date"]).dt.date
        err_all = m["index_value"] - m["index_value_truth"]
        before, after = err_all[dts < cut], err_all[dts >= cut]
        out[name] = {
            "mean_error_before_outage": round(float(before.mean()), 3),
            "mean_error_after_outage": round(float(after.mean()), 3),
            # the part of the error the outage itself caused
            "outage_shift": round(float(after.mean() - before.mean()), 3),
            "max_abs_error_after_outage": round(float(after.abs().max()), 3)}
    return out


def recovery_report(quotes_clean: pd.DataFrame, origin_day: date, days: int,
                    routes=None, matched: dict | None = None) -> dict:
    """Grade both index designs against the noise-free truth."""
    truth = compute_all(truth_quotes(origin_day, days, routes))["national"]
    matched = matched or compute_all(quotes_clean, method="matched")
    pooled = compute_all(quotes_clean, method="pooled")
    rec_m, rec_p = matched["national"], pooled["national"]
    series = (rec_m[["collection_date", "index_value", "std_error"]]
              .merge(truth[["collection_date", "index_value"]],
                     on="collection_date", suffixes=("", "_truth")))
    stress = _outage_stress(quotes_clean, truth, origin_day, days)
    return {
        "what": ("Noise-free structural truth vs the index recovered from noisy "
                 "simulated quotes. Grades the estimator, not real-world accuracy."),
        "truth_definition": ("Same index arithmetic on the structural surface: booking "
                             "curve x 6% annual trend x season x day-of-week x scripted "
                             "shocks; no source bias, promos, noise or cleaning."),
        "matched": _metrics(rec_m, truth),
        "pooled": _metrics(rec_p, truth),
        "outage_stress": stress,
        "series": [{"date": str(r["collection_date"]),
                    "recovered": round(float(r["index_value"]), 3),
                    "truth": round(float(r["index_value_truth"]), 3),
                    "std_error": (None if pd.isna(r["std_error"])
                                  else round(float(r["std_error"]), 3))}
                   for _, r in series.iterrows()],
    }


def write_recovery_report(report: dict, path: Path | None = None) -> Path:
    path = Path(path or RECOVERY_JSON)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report), encoding="utf-8")
    return path


def read_recovery_report(path: Path | None = None) -> dict | None:
    path = Path(path or RECOVERY_JSON)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))
