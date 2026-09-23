"""
Common contract for every fare source.

The index engine never talks to a website. It talks to FareSource.fetch() /
collect(), which return RawQuote lists.
"""

from __future__ import annotations

import random
import time
from datetime import date
from typing import List, Optional
from urllib.parse import urlparse

from ..config import STAT_USER_AGENT
from ..sources.robots import check_robots
from ..sources.types import RawQuote

__all__ = ["RawQuote", "RateLimiter", "FareSource"]


class RateLimiter:
    def __init__(self, rps: float = 0.5):
        self.min_gap = 1.0 / rps
        self._last = 0.0

    def wait(self):
        gap = time.monotonic() - self._last
        if gap < self.min_gap:
            time.sleep(self.min_gap - gap + random.uniform(0, 0.4))
        self._last = time.monotonic()


class FareSource:
    code = "BASE"
    name = "Base source"
    kind = "OTA"
    base_url = ""
    requests_per_second = 0.5

    def __init__(self):
        self.limiter = RateLimiter(self.requests_per_second)
        self._robots_cache: dict = {}

    def robots_check(self, url: str) -> dict:
        parsed = urlparse(url)
        key = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
        if key not in self._robots_cache:
            self._robots_cache[key] = check_robots(url, STAT_USER_AGENT)
        return self._robots_cache[key]

    def robots_allows(self, url: str) -> bool:
        return bool(self.robots_check(url).get("allowed"))

    def headers(self) -> dict:
        return {
            "User-Agent": STAT_USER_AGENT,
            "Accept-Language": "en-IN,en;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/json",
        }

    def fetch(self, route_code: str, origin: str, destination: str,
              collection_date: date, departure_date: date,
              booking_window: str, days_ahead: int) -> List[RawQuote]:
        raise NotImplementedError
