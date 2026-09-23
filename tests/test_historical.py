from backend.sources.historical import generate_panel, historical_span, load_quotes


def test_historical_panel_covers_30_days():
    start, end = historical_span()
    assert (end - start).days + 1 >= 30
    df = generate_panel()
    days = df["collection_date"].nunique()
    assert days >= 30
    quotes = load_quotes()
    assert quotes
    assert all(q.data_mode == "REAL_HISTORICAL" for q in quotes)
    fares = [q.fare for q in quotes if q.fare]
    assert max(fares) / min(fares) > 1.05
