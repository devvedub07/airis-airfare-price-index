"""Fetch and interpret robots.txt. Honour Disallow. Snapshot only if live unread."""

from __future__ import annotations

import urllib.robotparser
from pathlib import Path
from urllib.parse import urlparse

from ..config import ROBOTS_SNAPSHOT_DIR, STAT_USER_AGENT


def parse_robots(body: str, base_url: str) -> urllib.robotparser.RobotFileParser:
    parsed = urlparse(base_url)
    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(f"{parsed.scheme}://{parsed.netloc}/robots.txt")
    rp.parse(body.splitlines())
    return rp


def path_allowed(body: str, url: str, user_agent: str = STAT_USER_AGENT) -> bool:
    rp = parse_robots(body, url)
    return bool(rp.can_fetch(user_agent, url))


def snapshot_file(netloc: str) -> Path:
    return ROBOTS_SNAPSHOT_DIR / f"{netloc}.txt"


def apply_snapshot(url: str, user_agent: str, live_detail: str) -> dict:
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    path = snapshot_file(parsed.netloc)
    if not path.exists():
        return {
            "allowed": False,
            "unread": True,
            "snapshot": False,
            "http_status": None,
            "robots_url": robots_url,
            "detail": live_detail,
        }
    body = path.read_text(encoding="utf-8")
    allowed = path_allowed(body, url, user_agent)
    if allowed:
        return {
            "allowed": True,
            "unread": False,
            "snapshot": True,
            "http_status": None,
            "robots_url": robots_url,
            "detail": (
                f"Live {robots_url} unread. Using vendored snapshot {path.name}. "
                f"Published policy allows {parsed.path}."
            ),
        }
    return {
        "allowed": False,
        "unread": False,
        "snapshot": True,
        "http_status": None,
        "robots_url": robots_url,
        "detail": (
            f"Vendored snapshot {path.name} Disallow matches {parsed.path}. "
            "Collection skipped; not bypassed."
        ),
    }


def check_robots(url: str, user_agent: str = STAT_USER_AGENT,
                 timeout: float = 12.0) -> dict:
    """Live robots.txt first; snapshot only if the live file cannot be read."""
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    try:
        import httpx
        r = httpx.get(
            robots_url,
            headers={"User-Agent": user_agent, "Accept": "text/plain,*/*"},
            timeout=timeout,
            follow_redirects=True,
        )
    except Exception as exc:
        return apply_snapshot(
            url, user_agent,
            f"Could not fetch {robots_url} ({exc}).",
        )

    if r.status_code in (401, 403) or r.status_code >= 500:
        return apply_snapshot(
            url, user_agent,
            f"{robots_url} returned HTTP {r.status_code}.",
        )
    if 400 <= r.status_code < 500:
        return {
            "allowed": True,
            "unread": False,
            "snapshot": False,
            "http_status": r.status_code,
            "robots_url": robots_url,
            "detail": f"{robots_url} HTTP {r.status_code}; treating as no crawl policy.",
        }

    allowed = path_allowed(r.text, url, user_agent)
    if allowed:
        return {
            "allowed": True,
            "unread": False,
            "snapshot": False,
            "http_status": r.status_code,
            "robots_url": robots_url,
            "detail": f"{robots_url} allows {parsed.path} for this collector.",
        }
    return {
        "allowed": False,
        "unread": False,
        "snapshot": False,
        "http_status": r.status_code,
        "robots_url": robots_url,
        "detail": (
            f"{robots_url} Disallow matches {parsed.path}. "
            "Collection skipped; not bypassed."
        ),
    }
