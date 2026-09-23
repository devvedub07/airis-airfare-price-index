import pandas as pd

from backend.cleaning import clean


def test_sold_out_is_not_zero():
    df = pd.DataFrame([{
        "source_code": "INDIGO", "route_code": "DEL-BOM",
        "departure_date": "2026-07-01", "collection_date": "2026-06-16",
        "booking_window": "W07", "fare": None, "availability": "SOLD_OUT",
    }])
    out = clean(df)
    assert not bool(out.iloc[0]["is_valid"])
    assert out.iloc[0]["reject_reason"] == "sold_out"
    assert pd.isna(out.iloc[0]["fare"]) or out.iloc[0]["fare"] in (None,)


def test_zero_fare_sold_out_not_in_index():
    df = pd.DataFrame([{
        "source_code": "INDIGO", "route_code": "DEL-BOM",
        "departure_date": "2026-07-01", "collection_date": "2026-06-16",
        "booking_window": "W07", "fare": 0, "availability": "SOLD_OUT",
    }])
    out = clean(df)
    assert out.iloc[0]["reject_reason"] == "sold_out"
    assert not bool(out.iloc[0]["is_valid"])


def test_does_not_invent_components():
    df = pd.DataFrame([{
        "source_code": "INDIGO", "route_code": "DEL-BOM",
        "departure_date": "2026-07-01", "collection_date": "2026-06-16",
        "booking_window": "W07", "fare": 5000, "availability": "AVAILABLE",
        "base_fare": None, "taxes": None,
    }])
    out = clean(df)
    assert bool(out.iloc[0]["is_valid"])
    assert out.iloc[0]["base_fare"] is None or pd.isna(out.iloc[0]["base_fare"])
