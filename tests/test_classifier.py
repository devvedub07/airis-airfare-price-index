from backend.sources.classifier import classify_response


def test_captcha_is_detected_not_ok():
    r = classify_response(http_status=403, body="Please complete the CAPTCHA to continue")
    assert r["health"] == "CAPTCHA_DETECTED"
    assert r["collection_status"] == "CAPTCHA_DETECTED"


def test_429_rate_limited():
    r = classify_response(http_status=429, body="Too many requests")
    assert r["health"] == "RATE_LIMITED"


def test_robots_unread_is_not_disallow():
    r = classify_response(robots_unread=True, error="Could not fetch robots.txt (timeout)")
    assert r["health"] == "ROBOTS_UNREADABLE"
    assert "timeout" in r["detail"]


def test_terms_restricted():
    r = classify_response(terms_restricted=True)
    assert r["health"] == "TERMS_RESTRICTED"


def test_200_available():
    r = classify_response(http_status=200, body="<div class='fare'>₹ 4,999</div>")
    assert r["health"] == "AVAILABLE"
