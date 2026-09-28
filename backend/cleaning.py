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
  3a. No price         -> sold out, cancelled, or a price the collector failed
                          to read (`sold_out` / `cancelled` / `missing_price`).
                          Missing, never zero.
  4. Duplicates        -> the same itinerary listed twice by one OTA in the same
                          collection cell. The key is the full itinerary identity
                          (source, route, collection date, departure, window,
                          airline, flight number, departure hour, fare). Two
                          different flights that happen to share a fare bucket are
                          NOT duplicates, and without any itinerary identity
                          (no flight number and no departure hour) we do not
                          de-duplicate at all - we cannot tell them apart.
  5. Unverified windows-> a quote whose departure date the collector could not
                          confirm on the page. Rejected as `window_unverified`
                          rather than filed under a booking window it may not
                          belong to.
  6. Reference bands   -> published tariff min/max bands (source_type TARIFF).
                          They are regulatory envelopes, not transaction prices.
                          Kept for audit as `reference_band`, never indexed.
  7. Broken splits     -> base + taxes + UDF + convenience that does not add up
                          to the total. Rejected as `component_mismatch`.

We flag rather than delete. `is_valid=False` rows stay in the database so that
the rejection rate itself becomes a published quality indicator.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import (COMPONENT_TOLERANCE, MAD_THRESHOLD, MAX_VALID_FARE,
                     MIN_VALID_FARE)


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


_ITINERARY_KEY = ["source_code", "route_code", "collection_date", "departure_date",
                  "booking_window", "airline", "flight_number", "depart_hour", "fare"]


def _component_mismatch(df: pd.DataFrame) -> pd.Series:
    """True where source-published components exist but do not sum to the total.

    Only rows with both a base fare and taxes are checked; a row that carries
    a total alone is never touched (components are never invented).
    """
    if not {"base_fare", "taxes"} <= set(df.columns):
        return pd.Series(False, index=df.index)
    parts = df["base_fare"].notna() & df["taxes"].notna() & df["fare"].notna()
    total = df["base_fare"].fillna(0) + df["taxes"].fillna(0)
    for extra in ("udf_fee", "convenience_fee", "other_fees"):
        if extra in df.columns:
            total = total + df[extra].fillna(0)
    return parts & ((total - df["fare"]).abs() > COMPONENT_TOLERANCE)


def _duplicates(df: pd.DataFrame) -> pd.Series:
    """Repeat listings of the same itinerary within a collection cell."""
    out = pd.Series(False, index=df.index)
    live = df["is_valid"] & df["fare"].notna()
    if "observation_id" in df.columns:
        oid = df["observation_id"].notna()
        out |= df.duplicated(subset=["observation_id"], keep="first") & oid & live
    for col in _ITINERARY_KEY:
        if col not in df.columns:
            df[col] = None
    has_identity = df["flight_number"].notna() | df["depart_hour"].notna()
    key = df.loc[live & has_identity, _ITINERARY_KEY]
    dup = key.fillna("").astype(str).duplicated(keep="first")
    out.loc[dup[dup].index] = True
    return out & live


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Adds `is_valid` and `reject_reason` columns. Never drops rows."""
    if df.empty:
        return df

    df = df.copy()
    df["is_valid"] = True
    df["reject_reason"] = None
    if "availability" not in df.columns:
        df["availability"] = "AVAILABLE"

    # No price is never a price of zero. Three different reasons, kept apart
    # because they mean different things to a statistician: sold out (demand),
    # cancelled (supply), and a price we failed to read (our collector).
    cancelled = df["availability"].eq("CANCELLED")
    sold = df["availability"].isin(["SOLD_OUT", "UNAVAILABLE"])
    missing = ~cancelled & ~sold & df["fare"].isna()
    df.loc[sold, ["is_valid", "reject_reason"]] = [False, "sold_out"]
    df.loc[cancelled, ["is_valid", "reject_reason"]] = [False, "cancelled"]
    df.loc[missing, ["is_valid", "reject_reason"]] = [False, "missing_price"]
    zero_sold = df["availability"].eq("SOLD_OUT") & df["fare"].notna() & (df["fare"] == 0)
    df.loc[zero_sold, "is_valid"] = False
    df.loc[zero_sold, "reject_reason"] = "sold_out"
    df.loc[zero_sold, "fare"] = np.nan

    def _reject(mask, reason):
        mask = mask & df["is_valid"]
        df.loc[mask, ["is_valid", "reject_reason"]] = [False, reason]

    # Reference bands and unverified windows are policy rejections: they are
    # decided before any statistics touch the row.
    if "source_type" in df.columns:
        _reject(df["source_type"].eq("TARIFF"), "reference_band")
    if "date_verified" in df.columns:
        _reject(df["date_verified"].eq(False), "window_unverified")

    priced = df["is_valid"] & df["fare"].notna()
    band = priced & ((df["fare"] < MIN_VALID_FARE) | (df["fare"] > MAX_VALID_FARE))
    _reject(band, "out_of_band")

    _reject(_component_mismatch(df), "component_mismatch")
    _reject(_duplicates(df), "duplicate")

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
