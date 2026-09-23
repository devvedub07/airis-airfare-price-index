"""PSD-issued route basket.

The problem statement asks for "an index-construction module based on PSD
given routes and weights". MoSPI's Price Statistics Division decides the
basket; this module is where that decision enters the system.

Precedence at seed time: PSD file  >  DGCA-derived weights  >  fallback.

File: data/reference/psd_basket.csv  (template in data/templates/)

    route_code,weight[,origin_city,destination_city,version,note]

Weights are relative; they are normalised to sum to 1. A route that is not in
the built-in simulator table can still be weighted (it will be indexed from
real data); it simply cannot be simulated.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from ..config import PSD_BASKET_CSV, ROUTES
from ..timeutil import utcnow

_CODE = re.compile(r"^[A-Z]{3}-[A-Z]{3}$")
_KNOWN = {r[0]: r for r in ROUTES}


class BasketError(ValueError):
    pass


def load_psd_basket(path: Path | None = None) -> list[dict] | None:
    """Return a basket in the same shape `dgca.build_basket` produces, or
    None when no PSD file is present. A malformed file raises: silently
    falling back to other weights would hide a PSD instruction."""
    path = Path(path or PSD_BASKET_CSV)
    if not path.exists():
        return None
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    missing = {"route_code", "weight"} - set(df.columns)
    if missing:
        raise BasketError(f"{path.name}: missing column(s) {sorted(missing)}")
    if df.empty:
        raise BasketError(f"{path.name}: no rows")
    df["route_code"] = df["route_code"].astype(str).str.strip().str.upper()
    bad = [c for c in df["route_code"] if not _CODE.match(c)]
    if bad:
        raise BasketError(f"{path.name}: route codes must look like DEL-BOM, got {bad}")
    if df["route_code"].duplicated().any():
        dup = df.loc[df["route_code"].duplicated(), "route_code"].tolist()
        raise BasketError(f"{path.name}: duplicate routes {dup}")
    weights = pd.to_numeric(df["weight"], errors="coerce")
    if weights.isna().any() or (weights <= 0).any():
        raise BasketError(f"{path.name}: weights must be positive numbers")
    total = float(weights.sum())

    version = None
    if "version" in df.columns and df["version"].notna().any():
        version = str(df["version"].dropna().iloc[0])
    version = version or f"psd-{utcnow():%Y%m%d}"

    out = []
    for (_, r), w in zip(df.iterrows(), weights):
        code = r["route_code"]
        o, d = code.split("-")
        known = _KNOWN.get(code)
        out.append({
            "code": code, "origin": o, "destination": d,
            "origin_city": str(r.get("origin_city") or (known[3] if known else o)),
            "destination_city": str(r.get("destination_city") or (known[4] if known else d)),
            "weight": float(w) / total,
            "passengers": None,
            "inclusion_reason": str(r.get("note") or f"Issued by PSD ({version})."),
            "version": version,
        })
    return out
