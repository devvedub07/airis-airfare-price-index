"""The demo data must exercise every cleaning rule and show real sector differences."""

from datetime import date

import pandas as pd

from backend.cleaning import clean
from backend.config import ROUTES
from backend.index_engine import lead_time_surface, set_route_weights
from backend.scrapers.synthetic import SyntheticSource


def test_no_price_is_split_into_three_honest_reasons():
    base = {"source_code": "X", "route_code": "DEL-BOM", "collection_date": "2026-06-16",
            "departure_date": "2026-06-23", "booking_window": "W07"}
    df = pd.DataFrame([
        {**base, "fare": None, "availability": "SOLD_OUT"},
        {**base, "fare": None, "availability": "CANCELLED"},
        {**base, "fare": None, "availability": "AVAILABLE"},
    ])
    out = clean(df)
    assert list(out["reject_reason"]) == ["sold_out", "cancelled", "missing_price"]
    assert not out["is_valid"].any()


def _history(days=40, routes=ROUTES[:6]):
    from backend import seed
    return seed.generate_history(history_days=days, routes=routes, anchor=date(2026, 6, 1))


def test_every_injected_defect_is_caught_by_a_named_rule():
    out = clean(_history(days=60, routes=ROUTES))
    reasons = set(out["reject_reason"].dropna())
    for r in ("sold_out", "cancelled", "missing_price", "out_of_band",
              "component_mismatch", "duplicate", "mad_outlier"):
        assert r in reasons, r
    # nothing is dropped: rejected rows are kept alongside accepted ones
    assert len(out) == len(_history(days=60, routes=ROUTES))
    assert 0.01 < (~out["is_valid"]).mean() < 0.08


def test_simulated_fare_classes_are_recorded():
    q = SyntheticSource("MMT", "OTA", date(2026, 1, 1)).fetch(
        "DEL-BOM", "DEL", "BOM", date(2026, 3, 1), date(2026, 3, 8), "W07", 7)
    assert {x.fare_type for x in q if x.fare} <= {"SAVER", "FLEXI"}


def test_sectors_differ_business_routes_punish_late_booking_more():
    routes = [r for r in ROUTES if r[0] in ("DEL-BOM", "DEL-GOI", "DEL-SXR", "BOM-BLR")]
    set_route_weights({r[0]: r[5] for r in routes})
    df = clean(_history(days=45, routes=routes))
    surf = lead_time_surface(df)
    t1 = {code: v["W01"] for code, v in surf["by_route"].items()}
    assert t1["DEL-BOM"] > t1["DEL-GOI"] + 0.25
    assert t1["BOM-BLR"] > t1["DEL-SXR"] + 0.25
