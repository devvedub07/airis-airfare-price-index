import json
from datetime import date, timedelta

import pandas as pd
import pytest

from backend.db import FareQuote, IndexValue, SessionLocal, init_db
from backend.ingest import IngestError, ingest_frame, load_provenance

PROV = {"source": "test partner", "license": "test", "collected_by": "tests",
        "method": "unit test", "period": "2026-06-01/2026-07-15", "synthetic": False}


def _obs(days=14, route="DEL-BOM", source="INDIGO", extra=None):
    rows = []
    for i in range(days):
        coll = date(2026, 6, 1) + timedelta(days=i)
        for ahead in (1, 7, 15, 30, 45):
            rows.append({"collection_date": coll, "departure_date": coll + timedelta(days=ahead),
                         "route_code": route, "source_code": source, "airline": "IndiGo",
                         "flight_number": f"6E{100 + i}", "depart_hour": 9,
                         "fare": 5000.0 + 10 * i + ahead, "availability": "AVAILABLE"})
    df = pd.DataFrame(rows)
    return pd.concat([df, extra], ignore_index=True) if extra is not None else df


@pytest.fixture(autouse=True)
def _db():
    init_db()
    yield
    s = SessionLocal()
    s.query(FareQuote).delete()
    s.query(IndexValue).delete()
    s.commit()
    s.close()


def _write(tmp_path, prov):
    p = tmp_path / "prov.json"
    p.write_text(json.dumps(prov))
    return p


def test_refuses_provenance_without_the_synthetic_attestation(tmp_path):
    with pytest.raises(IngestError, match="synthetic"):
        load_provenance(_write(tmp_path, {k: v for k, v in PROV.items() if k != "synthetic"}))
    with pytest.raises(IngestError, match="synthetic"):
        load_provenance(_write(tmp_path, {**PROV, "synthetic": True}))


def test_refuses_provenance_missing_fields(tmp_path):
    with pytest.raises(IngestError, match="license"):
        load_provenance(_write(tmp_path, {**PROV, "license": ""}))


def test_refuses_a_mode_that_is_not_a_real_mode():
    with pytest.raises(IngestError):
        ingest_frame(_obs(), "CONTROLLED", PROV)


def test_loads_stores_and_indexes_real_observations():
    res = ingest_frame(_obs(days=14), "REAL_HISTORICAL", PROV)
    assert res["accepted"] == 14 * 5
    assert res["index_computed"] and res["index_rows"] > 0
    s = SessionLocal()
    try:
        assert s.query(FareQuote).filter(FareQuote.data_mode == "REAL_HISTORICAL").count() == 70
        assert s.query(IndexValue).filter(IndexValue.data_mode == "REAL_HISTORICAL",
                                          IndexValue.level == "NATIONAL").count() > 0
    finally:
        s.close()


def test_short_series_stores_quotes_but_publishes_no_index():
    res = ingest_frame(_obs(days=4), "REAL_LIVE", PROV)
    assert not res["index_computed"]
    assert "at least" in res["note"]


def test_reingesting_the_same_file_does_not_double_count():
    ingest_frame(_obs(days=12), "REAL_HISTORICAL", PROV)
    ingest_frame(_obs(days=12), "REAL_HISTORICAL", PROV)
    s = SessionLocal()
    try:
        assert s.query(FareQuote).filter(FareQuote.data_mode == "REAL_HISTORICAL").count() == 60
    finally:
        s.close()


def test_off_grid_windows_and_foreign_routes_are_flagged_not_dropped():
    extra = pd.DataFrame([
        {"collection_date": date(2026, 6, 1), "departure_date": date(2026, 6, 12),   # T+11
         "route_code": "DEL-BOM", "source_code": "INDIGO", "fare": 5100.0},
        {"collection_date": date(2026, 6, 1), "departure_date": date(2026, 6, 8),
         "route_code": "XXX-YYY", "source_code": "INDIGO", "fare": 5100.0},
    ])
    res = ingest_frame(_obs(days=12, extra=extra), "REAL_HISTORICAL", PROV)
    assert res["rejected_by_reason"].get("window_off_grid") == 1
    assert res["rejected_by_reason"].get("route_not_in_basket") == 1


def test_sold_out_rows_are_kept_as_missing_not_zero():
    extra = pd.DataFrame([{"collection_date": date(2026, 6, 1),
                           "departure_date": date(2026, 6, 8), "route_code": "DEL-BOM",
                           "source_code": "INDIGO", "fare": None, "availability": "SOLD_OUT"}])
    res = ingest_frame(_obs(days=12, extra=extra), "REAL_HISTORICAL", PROV)
    assert res["rejected_by_reason"].get("sold_out") == 1


def test_missing_required_column_is_a_hard_error():
    with pytest.raises(IngestError, match="required"):
        ingest_frame(_obs().drop(columns=["fare"]), "REAL_HISTORICAL", PROV)


def test_validation_endpoint_shows_a_real_panel_only_after_a_real_ingest():
    from fastapi.testclient import TestClient
    from backend.main import app
    client = TestClient(app)

    before = client.get("/api/validation").json()["real_data"]
    assert not before["has_real_backtest"]
    assert all(p["status"] == "no_index" for p in before["panels"])

    ingest_frame(_obs(days=14), "REAL_HISTORICAL", PROV)
    after = client.get("/api/validation").json()["real_data"]
    hist = next(p for p in after["panels"] if p["mode"] == "REAL_HISTORICAL")
    assert after["has_real_backtest"] and hist["status"] == "available"
    assert hist["n_days"] == 14
    assert client.get("/api/index/national?data_mode=REAL_HISTORICAL").status_code == 200
