from backend.config import MOSPI_CSV
from backend.db import OfficialReferenceSeries, SessionLocal, init_db
from backend.sources.mospi import import_csv


def test_mospi_never_needs_fare_quotes_table():
    init_db()
    n = import_csv(MOSPI_CSV)
    assert n >= 10
    session = SessionLocal()
    try:
        rows = session.query(OfficialReferenceSeries).filter(
            OfficialReferenceSeries.source == "MoSPI"
        ).all()
        assert rows
        assert all(r.official_code == "07.3.3.1.2.01" for r in rows)
        assert all(r.item == "Airfare" for r in rows)
    finally:
        session.close()
