from backend.sources.fare_parts import extract_split_rows
from backend.sources.ip_policy import collector_proxies, public_policy
from backend.sources.session_store import load_storage, session_path


def test_split_rows_keep_source_components():
    payload = {
        "itinerary": {
            "totalFare": 5400,
            "baseFare": 4100,
            "taxes": 1300,
            "udf": 50,
        }
    }
    rows = extract_split_rows(payload)
    assert any(r["fare"] == 5400 and r["base_fare"] == 4100 and r["taxes"] == 1300 for r in rows)


def test_no_invented_split_from_total_only():
    rows = extract_split_rows({"totalFare": 5400})
    match = [r for r in rows if r["fare"] == 5400]
    assert match
    assert match[0]["base_fare"] is None
    assert match[0]["taxes"] is None


def test_ip_policy_empty_by_default(monkeypatch):
    monkeypatch.delenv("AIRIS_PROXY_LIST", raising=False)
    assert collector_proxies() == []
    assert public_policy()["egress"] == "single-host"


def test_session_path_is_host_local(tmp_path, monkeypatch):
    monkeypatch.setattr("backend.sources.session_store.SESSION_DIR", tmp_path)
    assert load_storage("www.akasaair.com") is None
    p = session_path("www.akasaair.com")
    p.write_text("{}", encoding="utf-8")
    assert load_storage("www.akasaair.com").endswith("www_akasaair_com.json")


def test_v1_health_open_when_no_key():
    from fastapi.testclient import TestClient
    from backend.main import app
    client = TestClient(app)
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
