"""
=======================================================================
THE INDEX ENGINE  -  this is the part that makes it a *statistic*
=======================================================================

Anyone can average some scraped prices. An official price index has to
survive four problems that a naive average fails:

  P1  An airfare is not a price, it is a price SURFACE over days-to-departure.
      Averaging a 1-day fare with a 60-day fare measures your sampling
      calendar, not inflation.
  P2  Fare distributions are right-skewed and heavy-tailed. An arithmetic
      mean tracks the tail, not the typical consumer.
  P3  Portals differ in level (convenience fees, cashback), so any measure
      based on price LEVELS moves when the source mix changes.
  P4  Coverage is never complete. Some scrapes fail. The index must not jump
      because one route went missing on a Tuesday.

The construction below is the standard national-statistical-office answer,
and it is the same two-tier design the CPI itself uses:

  TIER 1 (elementary, no weights available inside the cell)
      Geometric mean of fares within each
          (collection date x route x booking window) cell,
      then a JEVONS price relative against the base period.
      -> geometric mean fixes P2; the cell definition fixes P1;
         working in relatives rather than levels fixes P3.

  TIER 2 (aggregation, weights available)
      Booking windows are combined by a weighted GEOMETRIC mean using
      consumer booking-behaviour weights.
      Routes are then combined by a weighted ARITHMETIC mean (a fixed-weight
      LASPEYRES form) using DGCA passenger-share weights, renormalised over
      the routes actually observed that day.
      -> renormalisation fixes P4.

  POST-PROCESSING
      Classical multiplicative seasonal adjustment, month-on-month and
      year-on-year rates, the contribution to headline CPI, surge detection,
      and a Holt linear-trend nowcast.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from .config import (BOOKING_WINDOWS, CPI_AIRFARE_WEIGHT_PCT, INDEX_BASE,
                     ROUTES, SURGE_WINDOW, SURGE_ZSCORE)

WINDOW_WEIGHTS = {w[0]: w[2] for w in BOOKING_WINDOWS}
ROUTE_WEIGHTS = {r[0]: r[5] for r in ROUTES}


def set_route_weights(weights: dict) -> None:
    """Replace Laspeyres route weights after a DGCA basket load."""
    global ROUTE_WEIGHTS
    ROUTE_WEIGHTS = dict(weights)


# ---------------------------------------------------------------------
# TIER 1
# ---------------------------------------------------------------------
def geometric_mean(x: pd.Series) -> float:
    """exp(mean(log x)). Defined only for positive prices, which fares are.

    Why not the mean? A route where half the fares double and half halve has
    an unchanged geometric mean (correct: the typical traveller is no worse
    off) but a 25% higher arithmetic mean. Why not the median? The geometric
    mean uses every observation, so it is far less jumpy on the small samples
    a single route-day gives us."""
    v = pd.to_numeric(x, errors="coerce").to_numpy(dtype=float)
    v = v[np.isfinite(v) & (v > 0)]
    if v.size == 0:
        return np.nan
    return float(np.exp(np.mean(np.log(v))))


def elementary_cells(df: pd.DataFrame) -> pd.DataFrame:
    """Collapse individual quotes into one price per elementary cell."""
    valid = df[df["is_valid"]].copy() if "is_valid" in df.columns else df.copy()
    if "fare" in valid.columns:
        valid = valid[valid["fare"].notna()].copy()
    cells = (valid.groupby(["collection_date", "route_code", "booking_window"],
                           observed=True)
                  .agg(cell_price=("fare", geometric_mean),
                       n=("fare", "size"),
                       n_sources=("source_code", "nunique"))
                  .reset_index())
    return cells


def base_prices(cells: pd.DataFrame, base_start: date,
                base_end: date) -> pd.DataFrame:
    """Geometric mean of each cell's price across the base period.
    This is the denominator of every price relative from here on."""
    mask = ((cells["collection_date"] >= base_start)
            & (cells["collection_date"] <= base_end))
    base = (cells[mask].groupby(["route_code", "booking_window"], observed=True)
                       .agg(base_price=("cell_price", geometric_mean))
                       .reset_index())
    return base


def jevons_relatives(cells: pd.DataFrame, base: pd.DataFrame) -> pd.DataFrame:
    """Price relative = current cell price / base cell price."""
    merged = cells.merge(base, on=["route_code", "booking_window"], how="left")
    merged["relative"] = merged["cell_price"] / merged["base_price"]
    return merged.dropna(subset=["relative"])


# ---------------------------------------------------------------------
# TIER 2
# ---------------------------------------------------------------------
def route_index(rel: pd.DataFrame) -> pd.DataFrame:
    """Weighted geometric mean of window relatives -> one index per route-day.

    Geometric again, because the booking windows are the same product bought
    at different times; a multiplicative average keeps the index invariant to
    which window we treat as the reference."""
    rel = rel.copy()
    rel["w"] = rel["booking_window"].map(WINDOW_WEIGHTS).astype(float)
    rel["lnr"] = np.log(rel["relative"])

    g = rel.groupby(["collection_date", "route_code"], observed=True)
    out = g.apply(
        lambda d: pd.Series({
            # renormalise weights over the windows actually present
            "index_value": INDEX_BASE * np.exp(
                np.sum(d["w"] * d["lnr"]) / np.sum(d["w"])),
            "n_quotes": int(d["n"].sum()),
            "windows_covered": int(d["booking_window"].nunique()),
        }),
        include_groups=False,
    ).reset_index()
    out["coverage_pct"] = 100 * out["windows_covered"] / len(WINDOW_WEIGHTS)
    return out


def national_index(routes_df: pd.DataFrame) -> pd.DataFrame:
    """Passenger-weighted Laspeyres aggregation across the route basket.

    Arithmetic at this tier (not geometric) because the weights are
    expenditure-type shares: we want the index to answer 'what happened to
    the total airfare bill of the average traveller', which is an additive
    question."""
    d = routes_df.copy()
    d["w"] = d["route_code"].map(ROUTE_WEIGHTS).astype(float)

    def agg(g):
        wsum = g["w"].sum()
        return pd.Series({
            "index_value": float(np.sum(g["w"] * g["index_value"]) / wsum),
            "n_quotes": int(g["n_quotes"].sum()),
            "routes_covered": int(g["route_code"].nunique()),
            # what share of the *weighted* basket we actually observed
            "coverage_pct": round(100 * wsum / sum(ROUTE_WEIGHTS.values()), 2),
        })

    nat = (d.groupby("collection_date", observed=True)
             .apply(agg, include_groups=False)
             .reset_index()
             .sort_values("collection_date"))
    return nat


# ---------------------------------------------------------------------
# POST-PROCESSING
# ---------------------------------------------------------------------
def seasonal_adjust(nat: pd.DataFrame, col: str = "index_value") -> pd.DataFrame:
    """Classical multiplicative decomposition:  I = T x S x I_irregular.

    trend      = 31-day centred moving average (kills weekly + monthly noise)
    seasonal   = average of (index / trend) by calendar month, normalised to 1
    adjusted   = index / seasonal factor

    With a longer series MoSPI would use X-13ARIMA-SEATS; this is the same
    idea in 15 lines and is honest about being indicative."""
    d = nat.copy().sort_values("collection_date").reset_index(drop=True)
    d["date"] = pd.to_datetime(d["collection_date"])
    if len(d) < 60:
        d["index_sa"] = d[col]
        return d

    trend = d[col].rolling(31, center=True, min_periods=15).mean()
    detrended = d[col] / trend
    d["_month"] = d["date"].dt.month
    factors = detrended.groupby(d["_month"]).mean()
    factors = factors / factors.mean()          # normalise so SA is unbiased
    d["_sf"] = d["_month"].map(factors).fillna(1.0)
    d["index_sa"] = d[col] / d["_sf"]
    return d.drop(columns=["_month"])


def add_growth_rates(nat: pd.DataFrame) -> pd.DataFrame:
    """MoM and YoY on the monthly average of the daily index - a daily YoY is
    noise, and CPI is published monthly, so the monthly mean is the honest
    comparison."""
    d = nat.copy()
    d["date"] = pd.to_datetime(d["collection_date"])
    d["month"] = d["date"].dt.to_period("M")
    monthly = d.groupby("month")["index_value"].mean()

    mom = monthly.pct_change() * 100
    yoy = monthly.pct_change(12) * 100
    d["mom_pct"] = d["month"].map(mom)
    d["yoy_pct"] = d["month"].map(yoy)
    return d.drop(columns=["month"])


def cpi_contribution(nat: pd.DataFrame,
                     weight_pct: float = CPI_AIRFARE_WEIGHT_PCT) -> dict:
    """How much does airfare inflation move the headline CPI?

        contribution (pp) = (airfare weight in basket) x (airfare inflation %)

    With a ~0.15% basket weight, a 20% airfare surge adds ~0.03 percentage
    points to headline CPI. Small - but currently that 0.03 pp is estimated
    from a lagged, sparsely collected sample, and this system replaces it with
    a daily census-scale measurement. That is the real argument."""
    d = nat.dropna(subset=["yoy_pct"])
    if d.empty:
        return {"weight_pct": weight_pct, "yoy_pct": None,
                "contribution_pp": None, "mom_contribution_pp": None}
    latest = d.iloc[-1]
    mom = latest.get("mom_pct")
    return {
        "weight_pct": weight_pct,
        "yoy_pct": round(float(latest["yoy_pct"]), 2),
        "contribution_pp": round(weight_pct / 100 * float(latest["yoy_pct"]), 4),
        "mom_contribution_pp": (round(weight_pct / 100 * float(mom), 4)
                                if pd.notna(mom) else None),
    }


def detect_surges(routes_df: pd.DataFrame) -> List[dict]:
    """Flag route-days where the log change is more than SURGE_ZSCORE robust
    standard deviations from that route's own recent behaviour.

    This is the operational payoff: the same pipeline that measures inflation
    also gives the regulator a same-day tariff-spike alert, which is exactly
    what gets asked for in Parliament after every festival season."""
    alerts = []
    for code, g in routes_df.groupby("route_code", observed=True):
        g = g.sort_values("collection_date")
        lr = np.log(g["index_value"]).diff()
        mu = lr.rolling(SURGE_WINDOW, min_periods=7).mean()
        sd = lr.rolling(SURGE_WINDOW, min_periods=7).std()
        z = (lr - mu) / sd
        hits = g[(z.abs() > SURGE_ZSCORE) & sd.notna()]
        for _, row in hits.iterrows():
            zi = float(z.loc[row.name])
            alerts.append({
                "route_code": code,
                "date": str(row["collection_date"]),
                "index_value": round(float(row["index_value"]), 2),
                "zscore": round(zi, 2),
                "direction": "spike" if zi > 0 else "drop",
            })
    alerts.sort(key=lambda a: a["date"], reverse=True)
    return alerts


def holt_forecast(series: pd.Series, horizon: int = 30,
                  alpha: float = 0.25, beta: float = 0.08) -> List[float]:
    """Holt's linear (double) exponential smoothing.

        level_t = a*y_t + (1-a)*(level_{t-1} + trend_{t-1})
        trend_t = b*(level_t - level_{t-1}) + (1-b)*trend_{t-1}
        forecast(h) = level_t + h*trend_t

    Deliberately simple: a nowcast a statistician can audit line by line beats
    a black box for an official statistic. Published as indicative only."""
    y = series.dropna().to_numpy(dtype=float)
    if len(y) < 10:
        return []
    level, trend = y[0], y[1] - y[0]
    for t in range(1, len(y)):
        prev = level
        level = alpha * y[t] + (1 - alpha) * (level + trend)
        trend = beta * (level - prev) + (1 - beta) * trend
    return [round(float(level + h * trend), 2) for h in range(1, horizon + 1)]


def window_index(rel: pd.DataFrame) -> pd.DataFrame:
    """Unweighted geometric mean of relatives within a booking window per day."""
    rel = rel.copy()
    g = rel.groupby(["collection_date", "booking_window"], observed=True)
    out = g.apply(
        lambda d: pd.Series({
            "index_value": INDEX_BASE * geometric_mean(d["relative"]),
            "n_quotes": int(d["n"].sum()),
            "coverage_pct": 100.0 * d["route_code"].nunique() / max(len(ROUTE_WEIGHTS), 1),
        }),
        include_groups=False,
    ).reset_index()
    return out


def day_contributions(routes_df: pd.DataFrame) -> pd.DataFrame:
    """Weighted contribution of each route to the national day-on-day move."""
    d = routes_df.copy().sort_values(["route_code", "collection_date"])
    d["w"] = d["route_code"].map(ROUTE_WEIGHTS).astype(float)
    d["prev"] = d.groupby("route_code")["index_value"].shift(1)
    d["delta"] = d["index_value"] - d["prev"]
    rows = []
    for dt, g in d.dropna(subset=["prev"]).groupby("collection_date"):
        wsum = g["w"].sum() or 1.0
        nat_delta = float(np.sum(g["w"] * g["delta"]) / wsum)
        for _, r in g.iterrows():
            rows.append({
                "collection_date": dt,
                "route_code": r["route_code"],
                "contribution": float(r["w"] / wsum * r["delta"]),
                "national_delta": nat_delta,
                "weight": float(r["w"]),
            })
    return pd.DataFrame(rows)


def weekly_index(nat: pd.DataFrame) -> pd.DataFrame:
    d = nat.copy()
    d["collection_date"] = pd.to_datetime(d["collection_date"])
    d["week"] = d["collection_date"].dt.to_period("W-MON").dt.start_time
    out = d.groupby("week", as_index=False).agg(
        index_value=("index_value", "mean"),
        n_quotes=("n_quotes", "sum"),
        coverage_pct=("coverage_pct", "mean"),
    )
    out = out.rename(columns={"week": "collection_date"})
    out["collection_date"] = out["collection_date"].dt.date
    return out


def monthly_index(nat: pd.DataFrame) -> pd.DataFrame:
    d = nat.copy()
    d["collection_date"] = pd.to_datetime(d["collection_date"])
    d["month"] = d["collection_date"].dt.to_period("M").dt.to_timestamp()
    out = d.groupby("month", as_index=False).agg(
        index_value=("index_value", "mean"),
        n_quotes=("n_quotes", "sum"),
        coverage_pct=("coverage_pct", "mean"),
        mom_pct=("mom_pct", "last"),
        yoy_pct=("yoy_pct", "last"),
    )
    out = out.rename(columns={"month": "collection_date"})
    out["collection_date"] = out["collection_date"].dt.date
    return out


# ---------------------------------------------------------------------
# ORCHESTRATOR
# ---------------------------------------------------------------------
def compute_all(quotes: pd.DataFrame,
                base_period_days: int = 30) -> Dict[str, pd.DataFrame]:
    """Full pipeline: quotes -> cells -> relatives -> route -> national."""
    if quotes.empty:
        return {}

    quotes = quotes.copy()
    quotes["collection_date"] = pd.to_datetime(quotes["collection_date"]).dt.date

    cells = elementary_cells(quotes)
    start = cells["collection_date"].min()
    base_end = start + timedelta(days=base_period_days - 1)
    base = base_prices(cells, start, base_end)

    rel = jevons_relatives(cells, base)
    routes_df = route_index(rel)
    nat = national_index(routes_df)
    nat = seasonal_adjust(nat)
    nat = add_growth_rates(nat)
    windows_df = window_index(rel)
    contrib = day_contributions(routes_df)

    return {
        "cells": cells,
        "relatives": rel,
        "routes": routes_df,
        "national": nat,
        "windows": windows_df,
        "weekly": weekly_index(nat),
        "monthly": monthly_index(nat),
        "contributions": contrib,
        "base_period": (start, base_end),
    }
