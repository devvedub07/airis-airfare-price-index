from datetime import date, timedelta

import pandas as pd

from backend.index_engine import compute_all, geometric_mean, set_route_weights


def test_geometric_mean_balances_double_and_half():
    s = pd.Series([100.0, 400.0])
    # geo mean of 100 and 400 is 200, not 250
    assert abs(geometric_mean(s) - 200.0) < 1e-6


def test_compute_all_base_near_100():
    start = date(2026, 1, 1)
    rows = []
    set_route_weights({"DEL-BOM": 1.0})
    for i in range(40):
        d = start + timedelta(days=i)
        rows.append({
            "collection_date": d, "route_code": "DEL-BOM",
            "booking_window": "W30", "fare": 5000.0,
            "is_valid": True, "source_code": "INDIGO", "n": 1,
        })
    df = pd.DataFrame(rows)
    res = compute_all(df)
    base_mean = res["national"]["index_value"].head(30).mean()
    assert 95 < base_mean < 105
    assert "weekly" in res and "monthly" in res
    assert "windows" in res
