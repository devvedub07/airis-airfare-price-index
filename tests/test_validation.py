from datetime import date

import pandas as pd

from backend.validation.metrics import aligned_metrics, monthly_mean, official_step_line


def test_step_line_holds_monthly_value():
    official = pd.DataFrame({
        "period_date": [date(2026, 6, 1), date(2026, 7, 1)],
        "index_value": [134.56, 134.43],
    })
    days = ["2026-06-16", "2026-07-02"]
    step = official_step_line(official, days)
    assert step[0]["official_monthly_held"] == 134.56
    assert step[1]["official_monthly_held"] == 134.43


def test_dgca_fare_statement_is_not_a_route_panel():
    from backend.validation.dgca_backtest import dgca_backtest_payload

    payload = dgca_backtest_payload()
    fare = payload["average_fare"]
    assert fare["route_month_series_published"] is False
    statement = fare["statements"][0]
    assert statement["routes_disclosed"] is False
    assert statement["change_pct"] == 20.5
    mospi = statement["mospi_same_span"]
    assert mospi["start"] == "2025-03"
    assert mospi["end"] == "2026-06"
    assert mospi["change_pct"] > 0
    assert payload["traffic"]["n_months"] >= 24


def test_aligned_metrics_need_two_months():
    apx = pd.DataFrame({"period_date": [date(2026, 6, 1)], "apx": [100.0]})
    off = pd.DataFrame({"period_date": [date(2026, 6, 1)], "index_value": [134.0]})
    m = aligned_metrics(apx, off)
    assert m["n_months"] == 1
    assert m["mae"] is None
