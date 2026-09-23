"""HTTP/HTML access-constraint classifier. Detects; never bypasses."""

from __future__ import annotations

import re
from typing import Optional

CAPTCHA_MARKERS = (
    "captcha", "recaptcha", "hcaptcha", "cf-challenge", "challenge-platform",
    "verify you are human", "are you a robot",
)
AUTH_MARKERS = (
    "sign in", "log in", "login required", "please login", "create an account",
    "otp", "one time password",
)
BLOCK_MARKERS = (
    "access denied", "forbidden", "bot detected", "unusual traffic",
    "temporarily blocked", "request blocked",
)
JS_MARKERS = (
    "enable javascript", "noscript", "you need to enable javascript",
)


def classify_response(
    http_status: Optional[int] = None,
    body: str = "",
    content_type: str = "",
    robots_allowed: Optional[bool] = None,
    robots_unread: bool = False,
    terms_restricted: bool = False,
    error: Optional[str] = None,
) -> dict:
    """Return source_health + collection_status. CAPTCHA_DETECTED ≠ bypassed."""
    text = (body or "").lower()
    err = (error or "").lower()

    if terms_restricted:
        return _out("TERMS_RESTRICTED", "POLICY_BLOCKED", http_status,
                    "Source terms restrict automated collection")
    if robots_unread:
        return _out("ROBOTS_UNREADABLE", "POLICY_BLOCKED", http_status,
                    error or "robots.txt could not be read; fail closed")
    if robots_allowed is False:
        return _out("ROBOTS_DISALLOWED", "POLICY_BLOCKED", http_status,
                    error or "robots.txt disallows this URL")
    if error and any(k in err for k in ("timeout", "timed out", "connection", "dns")):
        return _out("NETWORK_ERROR", "NETWORK_ERROR", http_status, error)

    if http_status == 401:
        return _out("AUTH_REQUIRED", "AUTH_REQUIRED", http_status, "HTTP 401")
    if http_status == 403:
        if any(m in text for m in CAPTCHA_MARKERS):
            return _out("CAPTCHA_DETECTED", "CAPTCHA_DETECTED", http_status,
                        "403 body looks like a CAPTCHA challenge")
        return _out("BLOCKED", "BLOCKED", http_status, "HTTP 403")
    if http_status == 429:
        return _out("RATE_LIMITED", "RATE_LIMITED", http_status, "HTTP 429")
    if http_status is not None and http_status >= 500:
        return _out("SOURCE_ERROR", "SOURCE_ERROR", http_status, f"HTTP {http_status}")

    if any(m in text for m in CAPTCHA_MARKERS):
        return _out("CAPTCHA_DETECTED", "CAPTCHA_DETECTED", http_status,
                    "CAPTCHA markers in body")
    auth_hits = sum(1 for m in AUTH_MARKERS if m in text)
    if auth_hits >= 2 or ("password" in text and "login" in text):
        return _out("AUTH_REQUIRED", "AUTH_REQUIRED", http_status,
                    "Authentication wall detected")
    if any(m in text for m in BLOCK_MARKERS):
        return _out("BLOCKED", "BLOCKED", http_status, "Block page markers")
    if any(m in text for m in JS_MARKERS) and "flight" not in text:
        return _out("JS_REQUIRED", "JS_REQUIRED", http_status,
                    "Page requires a JavaScript browser adapter")

    if http_status in (200, 204) or http_status is None:
        return _out("AVAILABLE", "OK", http_status, "Response accepted for parse")

    return _out("SOURCE_ERROR", "SOURCE_ERROR", http_status,
                f"Unclassified HTTP {http_status}")


def _out(health, collection_status, http_status, detail):
    return {
        "health": health,
        "collection_status": collection_status,
        "http_status": http_status,
        "detail": detail,
    }


def looks_like_fare_html(body: str) -> bool:
    if not body:
        return False
    return bool(re.search(r"₹|inr|rs\.?\s*\d", body, re.I))
