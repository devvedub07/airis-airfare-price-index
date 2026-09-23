from datetime import date, timedelta

import pandas as pd

from backend.index_engine import compute_all, set_route_weights


def test_controlled_and_historical_are_separate_computations():
    set_route_weights({"DEL-BOM": 1.0})
    start = date(2026, 6, 1)

    def panel(level, n=35):
        rows = []
        for i in range(n):
            rows.append({
                "collection_date": start + timedelta(days=i),
                "route_code": "DEL-BOM", "booking_window": "W30",
                "fare": level, "is_valid": True, "source_code": "INDIGO",
            })
        return pd.DataFrame(rows)

    a = compute_all(panel(4000))["national"]["index_value"].mean()
    b = compute_all(panel(8000))["national"]["index_value"].mean()
    # Both rebase to ~100 in their own base; levels must not be mixed by the engine.
    assert 95 < a < 105
    assert 95 < b < 105
