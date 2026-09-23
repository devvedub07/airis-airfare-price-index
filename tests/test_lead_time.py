from datetime import date, timedelta

import numpy as np
import pandas as pd

from backend.config import BOOKING_WINDOWS
from backend.index_engine import lead_time_surface, set_route_weights


def _frame(days=45):
    set_route_weights({"DEL-BOM": 0.6, "DEL-BLR": 0.4})
    rows = []
    for i in range(days):
        d = date(2026, 3, 1) + timedelta(days=i)
        for route, base in (("DEL-BOM", 5000.0), ("DEL-BLR", 6000.0)):
            for label, _, _, surcharge in BOOKING_WINDOWS:
                for src, bias in (("A", 1.0), ("B", 1.08)):
                    rows.append({"collection_date": d, "route_code": route,
                                 "booking_window": label, "source_code": src,
                                 "fare": base * surcharge * bias, "is_valid": True})
    return pd.DataFrame(rows)


def test_premiums_recover_the_booking_curve():
    s = lead_time_surface(_frame())
    got = {w["window"]: w["premium_vs_ref"] for w in s["windows"]}
    for label, _, _, surcharge in BOOKING_WINDOWS:
        assert abs(got[label] - surcharge) < 1e-3       # relative to W30 (=1.00)


def test_t1_is_dearer_than_t45_and_the_ratio_is_not_near_one():
    s = lead_time_surface(_frame())
    got = {w["window"]: w["premium_vs_ref"] for w in s["windows"]}
    assert got["W01"] / got["W45"] > 1.9      # the old window-index ratio sat near 1


def test_elasticity_is_negative_and_fits_the_curve():
    s = lead_time_surface(_frame())
    assert s["elasticity"] < -0.1
    assert s["elasticity_r2"] > 0.9


def test_portal_level_gap_cancels():
    """Source B is 8% dearer everywhere; the premium must not see it."""
    s = lead_time_surface(_frame())
    assert abs(s["by_route"]["DEL-BOM"]["W07"] - 1.38) < 1e-3
