from backend.config import DGCA_TRAFFIC_CSV
from backend.sources.dgca import build_basket, load_traffic

import pandas as pd


def test_basket_averages_months():
    df = pd.DataFrame([
        {"year": 2026, "month": 6, "city_1": "Delhi", "city_2": "Mumbai",
         "category": "Passengers from City 1 to City 2", "value": 100},
        {"year": 2026, "month": 7, "city_1": "Delhi", "city_2": "Mumbai",
         "category": "Passengers from City 1 to City 2", "value": 300},
        {"year": 2026, "month": 6, "city_1": "Delhi", "city_2": "Bengaluru",
         "category": "Passengers from City 1 to City 2", "value": 100},
        {"year": 2026, "month": 7, "city_1": "Delhi", "city_2": "Bengaluru",
         "category": "Passengers from City 1 to City 2", "value": 100},
    ])
    basket = build_basket(df)
    by = {r["code"]: r for r in basket}
    assert by["DEL-BOM"]["passengers"] == 200
    assert by["DEL-BLR"]["passengers"] == 100
    assert abs(by["DEL-BOM"]["weight"] - 2 / 3) < 1e-9


def test_reference_file_covers_two_years_of_months():
    df = load_traffic(DGCA_TRAFFIC_CSV)
    months = {(int(y), int(m)) for y, m in zip(df["year"], df["month"])}
    assert len(months) >= 24
    assert (2024, 8) in months and (2026, 7) in months
    basket = build_basket(df)
    assert all(r["n_months"] >= 12 for r in basket)


def test_dgca_weights_sum_to_one():
    df = load_traffic(DGCA_TRAFFIC_CSV)
    basket = build_basket(df)
    assert basket
    w = sum(r["weight"] for r in basket)
    assert abs(w - 1.0) < 1e-9
    del_bom = next(r for r in basket if r["code"] == "DEL-BOM")
    assert "passenger" in del_bom["inclusion_reason"].lower()
