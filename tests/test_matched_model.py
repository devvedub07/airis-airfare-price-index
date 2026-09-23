"""The index must not move because a source appeared or vanished."""

from datetime import date, timedelta

import pandas as pd

from backend.index_engine import compute_all, set_route_weights


def _frame(days=80, drop_b_after=45):
    """Two portals with a constant level gap (5000 vs 6000) and NO price change."""
    start = date(2026, 1, 1)
    rows = []
    for i in range(days):
        d = start + timedelta(days=i)
        for src, level in (("A", 5000.0), ("B", 6000.0)):
            if src == "B" and i >= drop_b_after:
                continue
            for _ in range(3):
                rows.append({"collection_date": d, "route_code": "DEL-BOM",
                             "booking_window": "W30", "source_code": src,
                             "fare": level, "is_valid": True})
    return pd.DataFrame(rows)


def test_matched_index_ignores_a_source_dropping_out():
    set_route_weights({"DEL-BOM": 1.0})
    nat = compute_all(_frame(), method="matched")["national"]
    assert nat["index_value"].sub(100).abs().max() < 1e-6


def test_pooled_index_shows_the_spurious_move():
    """The legacy design mistakes the composition change for inflation."""
    set_route_weights({"DEL-BOM": 1.0})
    nat = compute_all(_frame(), method="pooled")["national"].set_index("collection_date")
    after = nat.loc[date(2026, 3, 1):, "index_value"].mean()
    assert after < 95          # ~ -9%: sqrt(5000/ (5000*6000)**.5) = 0.913


def test_matched_index_still_tracks_a_real_price_change():
    set_route_weights({"DEL-BOM": 1.0})
    df = _frame(drop_b_after=999)
    bump = pd.to_datetime(df["collection_date"]).dt.date >= date(2026, 2, 15)
    df.loc[bump, "fare"] *= 1.10
    nat = compute_all(df, method="matched")["national"].set_index("collection_date")
    assert abs(nat.loc[date(2026, 3, 1):, "index_value"].mean() - 110.0) < 0.01


def test_price_basis_base_fare_uses_only_rows_with_it():
    set_route_weights({"DEL-BOM": 1.0})
    df = _frame(drop_b_after=999)
    df["base_fare"] = df["fare"] * 0.8
    df.loc[df["source_code"] == "B", "base_fare"] = float("nan")
    res = compute_all(df, price_col="base_fare")
    assert res["price_basis"] == "base_fare"
    assert res["national"]["index_value"].sub(100).abs().max() < 1e-6


def test_standard_error_is_reported_and_positive():
    set_route_weights({"DEL-BOM": 1.0})
    df = _frame(drop_b_after=999)
    df["fare"] = df["fare"] * (1 + 0.01 * (df.index % 3))      # some dispersion
    nat = compute_all(df)["national"]
    assert (nat["std_error"].dropna() > 0).all()
