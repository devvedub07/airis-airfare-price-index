from backend.sources.robots import apply_snapshot, path_allowed

INDIGO_ROBOTS = """User-Agent: *
Disallow: /search.html
Disallow: /errors
Disallow: /content/dam/goindigo/
"""


def test_indigo_booking_path_is_allowed():
    url = "https://www.goindigo.in/booking/flight-select?origin=DEL&destination=BOM&departure=2026-09-23"
    assert path_allowed(INDIGO_ROBOTS, url) is True


def test_indigo_search_html_is_disallowed():
    url = "https://www.goindigo.in/search.html"
    assert path_allowed(INDIGO_ROBOTS, url) is False


def test_vendored_indigo_snapshot_allows_booking_when_live_unread():
    url = "https://www.goindigo.in/booking/flight-select?origin=DEL&destination=BOM"
    result = apply_snapshot(url, "AIRIS-APX/1.0", "live unread")
    assert result["snapshot"] is True
    assert result["allowed"] is True
    assert result["unread"] is False


def test_akasa_empty_disallow_allows_homepage():
    body = """User-Agent: *
Sitemap: https://www.akasaair.com/sitemap.xml
"""
    assert path_allowed(body, "https://www.akasaair.com/") is True


def test_vendored_akasa_snapshot_allows_homepage_when_live_unread():
    url = "https://www.akasaair.com/"
    result = apply_snapshot(url, "AIRIS-APX/1.0", "live unread")
    assert result["snapshot"] is True
    assert result["allowed"] is True
    assert result["unread"] is False


def test_vendored_assets_snapshot_allows_fare_sheet_when_robots_403():
    url = "https://assets.akasaair.com/f/159922/x/c1ce86c83e/fare-sheet-akasa-air.pdf"
    result = apply_snapshot(url, "AIRIS-APX/1.0", "HTTP 403")
    assert result["snapshot"] is True
    assert result["allowed"] is True
    assert result["unread"] is False
