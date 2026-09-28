import pytest
from fastapi.testclient import TestClient

from backend import main


@pytest.fixture()
def client():
    return TestClient(main.app)


def test_no_key_configured_leaves_the_local_demo_open(client, monkeypatch):
    monkeypatch.delenv("AIRIS_API_KEY", raising=False)
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/meta").status_code == 200


def test_key_protects_v1_and_the_dashboard_alias_alike(client, monkeypatch):
    monkeypatch.setenv("AIRIS_API_KEY", "s3cret")
    for path in ("/api/v1/meta", "/api/meta", "/api/v1/basket", "/api/basket",
                 "/api/validation", "/api/v1/index/national"):
        assert client.get(path).status_code == 401, path


def test_health_stays_open_for_probes(client, monkeypatch):
    monkeypatch.setenv("AIRIS_API_KEY", "s3cret")
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/v1/health").status_code == 200


def test_correct_key_is_accepted_and_wrong_key_is_not(client, monkeypatch):
    monkeypatch.setenv("AIRIS_API_KEY", "s3cret")
    assert client.get("/api/meta", headers={"X-API-Key": "s3cret"}).status_code == 200
    assert client.get("/api/meta", headers={"X-API-Key": "nope"}).status_code == 401


def test_v1_and_dashboard_routes_are_the_same_router(client):
    a = client.get("/api/basket").json()
    b = client.get("/api/v1/basket").json()
    assert a == b


def test_live_collection_is_off_by_default(client, monkeypatch):
    monkeypatch.delenv("AIRIS_ENABLE_LIVE_COLLECT", raising=False)
    r = client.post("/api/collect/live")
    assert r.status_code == 403
    assert "disabled" in r.json()["detail"]


def test_live_collection_needs_a_key_or_loopback(client, monkeypatch):
    monkeypatch.setenv("AIRIS_ENABLE_LIVE_COLLECT", "1")
    monkeypatch.delenv("AIRIS_API_KEY", raising=False)
    monkeypatch.setattr(main, "_is_loopback", lambda request: False)
    assert client.post("/api/collect/live").status_code == 403


def test_live_collection_runs_one_at_a_time(client, monkeypatch):
    monkeypatch.setenv("AIRIS_ENABLE_LIVE_COLLECT", "1")
    monkeypatch.setattr(main, "_is_loopback", lambda request: True)
    main._COLLECT_LOCK.acquire()
    try:
        assert client.post("/api/collect/live").status_code == 409
    finally:
        main._COLLECT_LOCK.release()


def test_cors_does_not_allow_arbitrary_origins(client):
    r = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in {k.lower() for k in r.headers}


def test_export_csv_carries_mode_and_basis_in_the_filename(client, monkeypatch):
    """A saved simulated series must never be mistaken for a real one."""
    from datetime import date, timedelta
    from backend.db import IndexValue, SessionLocal, init_db
    init_db()
    s = SessionLocal()
    s.query(IndexValue).delete()
    for i in range(3):
        s.add(IndexValue(period=date(2026, 6, 1) + timedelta(days=i), level="NATIONAL",
                         key="ALL", index_value=100 + i, std_error=0.5, n_quotes=10,
                         coverage_pct=100.0, data_mode="CONTROLLED"))
    s.commit()
    s.close()
    r = client.get("/api/index/national/export?format=csv")
    assert r.status_code == 200
    assert "airis_national_controlled_fare.csv" in r.headers["content-disposition"]
    lines = r.text.strip().splitlines()
    assert lines[0].startswith("date,index_value,index_7d,std_error,ci_low,ci_high")
    assert len(lines) == 4
    j = client.get("/api/v1/index/national/export?format=json").json()
    assert j["data_mode"] == "CONTROLLED" and len(j["series"]) == 3
    assert client.get("/api/index/national/export?format=xml").status_code == 422


def test_quality_reports_funnel_components_and_sources_list_safeguards(client):
    q = client.get("/api/quality").json()
    assert {"funnel", "components", "fare_class"} <= set(q)
    s = client.get("/api/sources").json()
    needs = {x["need"] for x in s["safeguards"]}
    for n in ("JavaScript-rendered pages", "Dynamic CAPTCHAs and anti-bot", "IP rotation",
              "Session management", "Rate limiting", "robots.txt and terms of service"):
        assert n in needs


def test_weekly_and_monthly_follow_the_daily_series_for_both_bases(client):
    from datetime import date, timedelta
    from backend.db import IndexValue, SessionLocal, init_db
    init_db()
    s = SessionLocal()
    s.query(IndexValue).delete()
    for key in ("ALL", "BASE_FARE"):
        for i in range(70):
            s.add(IndexValue(period=date(2026, 6, 1) + timedelta(days=i), level="NATIONAL",
                             key=key, index_value=100 + (i // 30) * 10, n_quotes=10,
                             coverage_pct=100.0, data_mode="CONTROLLED"))
    s.commit()
    s.close()
    for basis in ("fare", "base_fare"):
        m = client.get(f"/api/v1/index/monthly?basis={basis}").json()["series"]
        assert [round(x["index_value"]) for x in m] == [100, 110, 120]   # June, July, Aug (partial)
        july = (30 * 110 + 120) / 31          # 1-30 July at 110, 31 July at 120
        assert abs(m[1]["change_pct"] - (july / 100 - 1) * 100) < 1e-9
        w = client.get(f"/api/index/weekly?basis={basis}").json()["series"]
        assert all(date.fromisoformat(x["date"]).weekday() == 0 for x in w)   # weeks start Monday
