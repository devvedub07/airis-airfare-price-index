"""
Stage 2 of the pipeline: turn scraped noise into a statistical observation.

Scraped fares are dirty in four specific ways, and each gets its own rule:

  1. Parse errors      -> a '₹' that captured '2' from '2 stops'. Killed by
                          the plausibility band [MIN_VALID_FARE, MAX_VALID_FARE].
  2. Wrong product     -> business-class or multi-city results leaking into an
                          economy one-way query. Killed by the same band plus
                          the cabin filter at query time.
  3. Genuine outliers  -> the last unsold seat at 4x. Kept in the raw table for
                          audit but excluded from the index by a
                          Median-Absolute-Deviation filter within each
                          (date, route, booking-window) cell.
  4. Duplicates        -> the same itinerary listed twice by one OTA. Killed by
                          de-duplicating on (source, route, departure, fare).

We flag rather than delete. `is_valid=False` rows stay in the database so that
the rejection rate itself becomes a published quality indicator.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import MAD_THRESHOLD, MAX_VALID_FARE, MIN_VALID_FARE


def modified_zscore(x: np.ndarray) -> np.ndarray:
    """Iglewicz-Hoaglin modified z-score. Uses the median and the MAD instead
    of mean and standard deviation, so a single extreme fare cannot inflate
    the spread and hide itself."""
    med = np.median(x)
    mad = np.median(np.abs(x - med))
    if mad == 0:
        # Degenerate cell (all identical fares) - nothing to reject.
        return np.zeros_like(x)
    return 0.6745 * (x - med) / mad


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Adds `is_valid` and `reject_reason` columns. Never drops rows."""
    if df.empty:
        return df

    df = df.copy()
    df["is_valid"] = True
    df["reject_reason"] = None
    if "availability" not in df.columns:
        df["availability"] = "AVAILABLE"

    sold = df["availability"].isin(["SOLD_OUT", "CANCELLED", "UNAVAILABLE"]) | df["fare"].isna()
    df.loc[sold, ["is_valid", "reject_reason"]] = [False, "sold_out"]
    zero_sold = df["availability"].eq("SOLD_OUT") & df["fare"].notna() & (df["fare"] == 0)
    df.loc[zero_sold, "is_valid"] = False
    df.loc[zero_sold, "reject_reason"] = "sold_out"
    df.loc[zero_sold, "fare"] = np.nan

    priced = df["is_valid"] & df["fare"].notna()
    band = priced & ((df["fare"] < MIN_VALID_FARE) | (df["fare"] > MAX_VALID_FARE))
    df.loc[band, ["is_valid", "reject_reason"]] = [False, "out_of_band"]

    dupe_keys = ["source_code", "route_code", "departure_date", "fare"]
    priced_valid = df["is_valid"] & df["fare"].notna()
    dupes = df.duplicated(subset=dupe_keys, keep="first")
    df.loc[dupes & priced_valid, ["is_valid", "reject_reason"]] = [False, "duplicate"]

    cell = ["collection_date", "route_code", "booking_window"]
    live = df["is_valid"] & df["fare"].notna()
    if live.any():
        def flag(g):
            if len(g) < 4:
                return pd.Series(False, index=g.index)
            return pd.Series(np.abs(modified_zscore(g.to_numpy(dtype=float)))
                             > MAD_THRESHOLD, index=g.index)

        out = (df.loc[live].groupby(cell, sort=False, observed=True)["fare"]
                 .transform(lambda g: flag(g)))
        out = out.fillna(False).astype(bool)
        idx = out[out].index
        df.loc[idx, ["is_valid", "reject_reason"]] = [False, "mad_outlier"]

    return df


def quality_report(df: pd.DataFrame) -> dict:
    total = len(df)
    if total == 0:
        return {"total": 0, "accepted": 0, "rejection_rate_pct": 0.0, "by_reason": {}}
    rejected = df[~df["is_valid"]]
    by_reason = (rejected["reject_reason"].value_counts().to_dict()
                if "reject_reason" in rejected.columns else {})
    return {
        "total": total,
        "accepted": int(df["is_valid"].sum()),
        "rejection_rate_pct": round(100 * len(rejected) / total, 2),
        "by_reason": by_reason,
    }
