import subprocess
import sys

import backend.seed as seed
from backend.cleaning import clean
from backend.config import ROUTES
from backend.index_engine import set_route_weights
from backend.validation.recovery import recovery_report


def test_engine_recovers_the_structural_truth():
    routes = ROUTES[:4]
    set_route_weights({r[0]: r[5] for r in routes})
    df = clean(seed.generate_history(history_days=110, routes=routes))
    rep = recovery_report(df, min(df["collection_date"]), 110, routes)
    m = rep["matched"]
    assert m["n_days"] >= 100
    assert m["rmse"] < 1.5            # index points, on a base of 100
    assert m["correlation"] > 0.9
    assert abs(m["bias"]) < 0.5
    assert m["mean_std_error"] > 0
    stress = rep["outage_stress"]
    assert stress is not None
    # A source vanishing must hurt the matched design no more than the pooled one.
    assert (abs(stress["matched"]["mean_error_after_outage"])
            <= abs(stress["pooled"]["mean_error_after_outage"]) + 0.05)


def test_simulator_is_reproducible_across_processes():
    """hash() is randomised per process; a 'seeded' run must not depend on it."""
    code = (
        "from datetime import date;"
        "from backend.scrapers.synthetic import SyntheticSource as S;"
        "s=S('MMT','OTA',date(2026,1,1));"
        "q=s.fetch('DEL-BOM','DEL','BOM',date(2026,3,1),date(2026,3,8),'W07',7);"
        "print(sum(x.fare for x in q if x.fare))"
    )
    outs = {subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                           env={"PYTHONHASHSEED": str(h), "PATH": "", "AIRIS_STATE_DIR":
                                __import__("tempfile").mkdtemp()},
                           cwd=".").stdout.strip()
            for h in (1, 2, 3)}
    assert len(outs) == 1 and "" not in outs


def test_simulated_components_add_up():
    from datetime import date
    from backend.scrapers.synthetic import SyntheticSource
    src = SyntheticSource("MMT", "OTA", date(2026, 1, 1))
    for q in src.fetch("DEL-BOM", "DEL", "BOM", date(2026, 3, 1), date(2026, 3, 8), "W07", 7):
        if q.fare and q.base_fare is not None:
            total = q.base_fare + q.taxes + q.udf_fee + q.convenience_fee
            assert abs(total - q.fare) < 0.05
            assert q.convenience_fee > 0            # OTA
    direct = SyntheticSource("INDIGO", "AIRLINE", date(2026, 1, 1))
    for q in direct.fetch("DEL-BOM", "DEL", "BOM", date(2026, 3, 1), date(2026, 3, 8), "W07", 7):
        if q.fare and q.base_fare is not None:
            assert q.convenience_fee == 0.0
