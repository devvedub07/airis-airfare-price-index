"""Shared Playwright context: persist sessions, optional owned proxy."""

from __future__ import annotations

from urllib.parse import urlparse

from .ip_policy import next_playwright_proxy
from .session_store import load_storage, save_storage


def host_of(url: str) -> str:
    return urlparse(url).netloc.lower() or "unknown"


def open_page(playwright, start_url: str):
    host = host_of(start_url)
    launch = {"headless": True}
    proxy = next_playwright_proxy()
    if proxy:
        launch["proxy"] = proxy
    browser = playwright.chromium.launch(**launch)
    ctx_kw = {
        "locale": "en-IN",
        "timezone_id": "Asia/Kolkata",
        "viewport": {"width": 1400, "height": 900},
    }
    state = load_storage(host)
    if state:
        ctx_kw["storage_state"] = state
    context = browser.new_context(**ctx_kw)
    page = context.new_page()
    return browser, context, page, host


def persist_and_close(browser, context, host: str) -> None:
    try:
        save_storage(context, host)
    except Exception:
        pass
    try:
        browser.close()
    except Exception:
        pass
