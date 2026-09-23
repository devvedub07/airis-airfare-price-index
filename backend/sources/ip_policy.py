"""Ethical collector egress. Optional owned proxies — not a WAF/CAPTCHA bypass."""

from __future__ import annotations

import os

_cursor = 0


def collector_proxies() -> list[str]:
    raw = os.environ.get("AIRIS_PROXY_LIST", "").strip()
    if not raw:
        return []
    return [p.strip() for p in raw.split(",") if p.strip()]


def next_playwright_proxy() -> dict | None:
    """Round-robin over AIRIS_PROXY_LIST. Direct egress when unset."""
    global _cursor
    pool = collector_proxies()
    if not pool:
        return None
    url = pool[_cursor % len(pool)]
    _cursor += 1
    return {"server": url}


def public_policy() -> dict:
    pool = collector_proxies()
    return {
        "egress": "owned-proxy-pool" if pool else "single-host",
        "proxies_configured": len(pool),
        "session_store": "playwright storage_state per host",
        "note": (
            "Set AIRIS_PROXY_LIST to comma-separated collector-owned HTTP proxies "
            "for polite rotation across our IPs. Empty means one egress address. "
            "Proxies are not used to hide from or defeat anti-bot defences."
        ),
    }
