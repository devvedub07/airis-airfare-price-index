"""
Common contract for every fare source.

Design note for the demo: the index engine never talks to a website. It talks
to `FareSource.fetch()`, which returns a list of `RawQuote`. That means a new
portal is added by writing ~40 lines of adapter, and the statistical code
never changes. This is the Adapter pattern, and it is what makes the system
survivable when an OTA redesigns its DOM.
"""

from __future__ import annotations

import random
import time
import urllib.robotparser
from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional
from urllib.parse import urlparse

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.4 Safari/605.1.15",
]


@dataclass
class RawQuote:
    """Exactly what one row of a search-results page gives us."""
    route_code: str
    collection_date: date
    departure_date: date
    booking_window: str
    days_ahead: int
    source_code: str
    source_kind: str
    fare: float
    airline: Optional[str] = None
    base_fare: Optional[float] = None
    taxes: Optional[float] = None
    stops: int = 0
    depart_hour: Optional[int] = None
    meta: dict = field(default_factory=dict)


class RateLimiter:
    """Politeness gate: never more than `rps` requests per second per host,
    with jitter so the traffic pattern does not look like a bot."""

    def __init__(self, rps: float = 0.5):
        self.min_gap = 1.0 / rps
        self._last = 0.0

    def wait(self):
        gap = time.monotonic() - self._last
        if gap < self.min_gap:
            time.sleep(self.min_gap - gap + random.uniform(0, 0.4))
        self._last = time.monotonic()


class FareSource:
    """Base adapter. Subclasses implement `fetch`."""

    code = "BASE"
    name = "Base source"
    kind = "OTA"
    base_url = ""
    requests_per_second = 0.5

    def __init__(self):
        self.limiter = RateLimiter(self.requests_per_second)
        self._robots: Optional[urllib.robotparser.RobotFileParser] = None

    # -- compliance ------------------------------------------------------
    def robots_allows(self, url: str) -> bool:
        """Check robots.txt before every first request to a host.

        Public-interest statistical collection still respects the site's
        stated crawl policy; where robots.txt disallows, the production
        system falls back to a data-sharing MoU or a published API."""
        if self._robots is None:
            parsed = urlparse(url)
            rp = urllib.robotparser.RobotFileParser()
            rp.set_url(f"{parsed.scheme}://{parsed.netloc}/robots.txt")
            try:
                rp.read()
            except Exception:
                return False          # fail closed, never fail open
            self._robots = rp
        return self._robots.can_fetch(USER_AGENTS[0], url)

    def headers(self) -> dict:
        return {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept-Language": "en-IN,en;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/json",
        }

    # -- to be implemented ----------------------------------------------
    def fetch(self, route_code: str, origin: str, destination: str,
              collection_date: date, departure_date: date,
              booking_window: str, days_ahead: int) -> List[RawQuote]:
        raise NotImplementedError
