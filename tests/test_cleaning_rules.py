import pandas as pd

from backend.cleaning import clean

BASE = {"source_code": "MMT", "route_code": "DEL-BOM", "collection_date": "2026-06-16",
        "departure_date": "2026-06-23", "booking_window": "W07",
        "availability": "AVAILABLE"}


def _df(*rows):
    return pd.DataFrame([{**BASE, **r} for r in rows])


def test_two_flights_sharing_a_fare_are_not_duplicates():
    out = clean(_df({"fare": 4999.0, "flight_number": "6E101", "depart_hour": 6},
                    {"fare": 4999.0, "flight_number": "6E202", "depart_hour": 18}))
    assert out["is_valid"].all()


def test_same_itinerary_listed_twice_is_a_duplicate():
    out = clean(_df({"fare": 4999.0, "flight_number": "6E101", "depart_hour": 6},
                    {"fare": 4999.0, "flight_number": "6E101", "depart_hour": 6}))
    assert list(out["reject_reason"].fillna("")) == ["", "duplicate"]


def test_no_itinerary_identity_means_no_dedupe():
    out = clean(_df({"fare": 4999.0}, {"fare": 4999.0}))
    assert out["is_valid"].all()


def test_same_fare_on_different_collection_days_is_not_a_duplicate():
    out = clean(_df({"fare": 4999.0, "flight_number": "6E101", "depart_hour": 6},
                    {"fare": 4999.0, "flight_number": "6E101", "depart_hour": 6,
                     "collection_date": "2026-06-17", "booking_window": "W07"}))
    assert out["is_valid"].all()


def test_unverified_window_is_rejected_not_indexed():
    out = clean(_df({"fare": 5200.0, "date_verified": False},
                    {"fare": 5300.0, "date_verified": True}))
    assert list(out["reject_reason"].fillna("")) == ["window_unverified", ""]


def test_published_tariff_band_is_reference_only():
    out = clean(_df({"fare": 1991.0 + 2000, "source_type": "TARIFF"}))
    assert out.iloc[0]["reject_reason"] == "reference_band"
    assert not bool(out.iloc[0]["is_valid"])


def test_components_that_do_not_add_up_are_rejected():
    ok = {"fare": 6000.0, "base_fare": 5000.0, "taxes": 700.0, "udf_fee": 200.0,
          "convenience_fee": 100.0}
    bad = {**ok, "taxes": 100.0}
    out = clean(_df(ok, bad))
    assert list(out["reject_reason"].fillna("")) == ["", "component_mismatch"]


def test_total_only_rows_are_never_component_checked():
    out = clean(_df({"fare": 6000.0}))
    assert bool(out.iloc[0]["is_valid"])
