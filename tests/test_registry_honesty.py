from backend.db import SourceHealthEvent, SourceRegistry, SessionLocal, init_db
from backend.sources.registry import seed_registry

# Statuses only a collector can honestly report after trying.
OBSERVED_ONLY = {"CAPTCHA_DETECTED", "RATE_LIMITED", "ROBOTS_DISALLOWED", "BLOCKED",
                 "SOURCE_ERROR", "PARSING_ERROR", "AUTH_REQUIRED", "TERMS_RESTRICTED"}


def test_registry_never_claims_an_observation_it_did_not_make():
    init_db()
    s = SessionLocal()
    try:
        s.query(SourceHealthEvent).delete()
        seed_registry(s)
        rows = s.query(SourceRegistry).all()
        assert rows
        assert not {r.health for r in rows} & OBSERVED_ONLY
        assert {r.health_basis for r in rows} == {"configured"}
        assert s.query(SourceHealthEvent).count() == 0     # no invented telemetry
    finally:
        s.close()
