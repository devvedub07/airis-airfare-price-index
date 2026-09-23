"""DGCA city-pair passenger traffic → route basket with provenance."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..config import DGCA_TRAFFIC_CSV, ROUTES
from ..db import Route, RouteBasketVersion, SessionLocal

CITY_IATA = {
    "delhi": "DEL", "mumbai": "BOM", "bengaluru": "BLR", "bangalore": "BLR",
    "kolkata": "CCU", "hyderabad": "HYD", "chennai": "MAA", "goa": "GOI",
    "pune": "PNQ", "ahmedabad": "AMD", "srinagar": "SXR", "chandigarh": "IXC",
}

CITY_NAME = {r[1]: r[3] for r in ROUTES}
CITY_NAME.update({r[2]: r[4] for r in ROUTES})


def _code(a: str, b: str) -> str:
    return f"{a}-{b}"


def load_traffic(path: Path | None = None) -> pd.DataFrame:
    path = Path(path or DGCA_TRAFFIC_CSV)
    return pd.read_csv(path)


def _monthly_means(df: pd.DataFrame) -> pd.DataFrame:
    """One row per direction. Multiple months are averaged, not summed."""
    d = df.copy()
    d["city_1"] = d["city_1"].str.strip()
    d["city_2"] = d["city_2"].str.strip()
    d["o"] = d["city_1"].str.lower().map(CITY_IATA)
    d["d"] = d["city_2"].str.lower().map(CITY_IATA)
    d = d.dropna(subset=["o", "d"])
    rows = []
    for _, r in d.iterrows():
        if "city 1 to city 2" in str(r["category"]).lower():
            origin, dest = r["o"], r["d"]
        else:
            origin, dest = r["d"], r["o"]
        year = int(r["year"]) if "year" in r and pd.notna(r["year"]) else 0
        month = int(r["month"]) if "month" in r and pd.notna(r["month"]) else 0
        rows.append({
            "origin": origin, "destination": dest,
            "year": year, "month": month, "passengers": int(r["value"]),
        })
    traffic = pd.DataFrame(rows)
    if traffic.empty:
        return traffic
    wanted = {(r[1], r[2]) for r in ROUTES}
    traffic = traffic[traffic.apply(
        lambda x: (x["origin"], x["destination"]) in wanted, axis=1
    )]
    if traffic.empty:
        return traffic
    monthly = traffic.groupby(
        ["origin", "destination", "year", "month"], as_index=False
    )["passengers"].sum()
    return monthly.groupby(["origin", "destination"], as_index=False).agg(
        passengers=("passengers", "mean"),
        n_months=("passengers", "size"),
    )


def traffic_coverage(df: pd.DataFrame) -> dict:
    d = df.copy()
    if d.empty or "year" not in d.columns:
        return {"n_months": 0, "n_rows": 0, "routes": []}
    months = sorted({(int(y), int(m)) for y, m in zip(d["year"], d["month"])})
    means = _monthly_means(d)
    routes = []
    for _, r in means.iterrows():
        routes.append({
            "code": _code(r["origin"], r["destination"]),
            "n_months": int(r["n_months"]),
            "mean_passengers": int(round(r["passengers"])),
        })
    order = {route[0]: i for i, route in enumerate(ROUTES)}
    routes.sort(key=lambda x: order.get(x["code"], 99))
    start = f"{months[0][0]:04d}-{months[0][1]:02d}" if months else None
    end = f"{months[-1][0]:04d}-{months[-1][1]:02d}" if months else None
    return {
        "n_months": len(months),
        "n_rows": int(len(d)),
        "start": start,
        "end": end,
        "n_routes": len(routes),
        "routes": routes,
        "source": (
            "DGCA monthly city-pair passengers, August 2024–July 2026. "
            "2026 Mumbai is the Mumbai airport figure, not Navi Mumbai. "
            "2026 Goa adds Dabolim and Mopa. Average fare is not in this file."
        ),
        "source_url": "https://github.com/Vonter/india-aviation-traffic",
    }


def build_basket(df: pd.DataFrame, version: str | None = None) -> list[dict]:
    monthly = _monthly_means(df)
    if monthly.empty:
        return []
    coverage = traffic_coverage(df)
    version = version or (
        f"dgca-mean-{coverage['start']}_{coverage['end']}"
        if coverage.get("start") else "dgca"
    )
    total = float(monthly["passengers"].sum()) or 1.0
    out = []
    for _, r in monthly.iterrows():
        share = float(r["passengers"] / total)
        code = _code(r["origin"], r["destination"])
        mean_pax = int(round(r["passengers"]))
        out.append({
            "code": code,
            "origin": r["origin"],
            "destination": r["destination"],
            "origin_city": CITY_NAME.get(r["origin"], r["origin"]),
            "destination_city": CITY_NAME.get(r["destination"], r["destination"]),
            "weight": share,
            "passengers": mean_pax,
            "n_months": int(r["n_months"]),
            "inclusion_reason": (
                f"Mean of {int(r['n_months'])} published DGCA months "
                f"({coverage.get('start')}–{coverage.get('end')}): "
                f"{mean_pax:,} passengers/month "
                f"({share * 100:.1f}% of the selected basket)."
            ),
            "version": version,
        })
    order = {route[0]: i for i, route in enumerate(ROUTES)}
    out.sort(key=lambda x: order.get(x["code"], 99))
    wsum = sum(x["weight"] for x in out) or 1.0
    for x in out:
        x["weight"] = x["weight"] / wsum
    return out


def apply_basket(basket: list[dict], source: str = "DGCA") -> None:
    session = SessionLocal()
    try:
        session.query(RouteBasketVersion).delete()
        session.query(Route).delete()
        for r in basket:
            session.add(Route(
                code=r["code"], origin=r["origin"], destination=r["destination"],
                origin_city=r["origin_city"], destination_city=r["destination_city"],
                weight=r["weight"], passengers=r.get("passengers"),
                inclusion_reason=r.get("inclusion_reason"),
                basket_version=r.get("version"),
            ))
            session.add(RouteBasketVersion(
                version=r.get("version", "unknown"),
                route_code=r["code"],
                traffic_period=r.get("version", "unknown"),
                passengers=r.get("passengers"),
                share=r["weight"],
                inclusion_reason=r.get("inclusion_reason"),
                source=source,
            ))
        session.commit()
    finally:
        session.close()


def fallback_basket() -> list[dict]:
    wsum = sum(r[5] for r in ROUTES)
    out = []
    for r in ROUTES:
        share = r[5] / wsum
        out.append({
            "code": r[0], "origin": r[1], "destination": r[2],
            "origin_city": r[3], "destination_city": r[4],
            "weight": share, "passengers": None,
            "inclusion_reason": "Fallback illustrative weight; DGCA file missing.",
            "version": "fallback-illustrative",
        })
    return out
