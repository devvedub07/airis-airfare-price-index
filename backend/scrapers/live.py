"""
Live collection adapters.

Two strategies, because Indian travel portals split into two technical camps:

1. `StaticHtmlSource` - the portal renders fares server-side or exposes a
   JSON search endpoint. Cheap: httpx + BeautifulSoup, ~0.3 s per query.

2. `RenderedSource` - the portal is a JavaScript SPA that builds the results
   list in the browser after an XHR round trip. Needs a real browser engine
   (Playwright, headless Chromium), ~4-8 s per query.

The selectors live in a config dict, not in code, so when a portal ships a
redesign an analyst edits a YAML/JSON entry instead of waiting for a
developer. `SELECTOR_REGISTRY` below is where those live.

COMPLIANCE POSTURE (important for a government deployment):
  * robots.txt is checked and honoured before the first request to a host.
  * one request every 2 s per host, with jitter; no parallel hammering.
  * only publicly displayed, non-personal price data is retained.
  * every run is logged in `scrape_runs` with counts, for auditability.
  * the intended production path is a formal data-sharing arrangement with
    the airlines/OTAs under the Collection of Statistics Act, 2008, with
    scraping as the fallback and the bootstrap mechanism.
"""

from __future__ import annotations

import logging
import re
from datetime import date
from typing import List, Optional

from .base import FareSource, RawQuote

log = logging.getLogger("airis.scraper")

# Where the fare and airline sit in each portal's results markup.
# Values are illustrative placeholders - a deployment fills these in per site
# and updates them when a portal changes its DOM.
SELECTOR_REGISTRY = {
    "GENERIC_OTA": {
        "result_row": "div[data-testid='listing-card'], div.listingCard, li.result-row",
        "fare": "span.fare, p.blackText, span[data-testid='fare-amount']",
        "airline": "span.airline-name, p.airlineName, img[alt]",
        "stops": "span.stops, p.stopText",
        "depart_time": "span.dept-time, p.departTime",
    },
    "GENERIC_AIRLINE": {
        "result_row": "div.flight-option, tr.fare-row",
        "fare": "span.amount, span.price",
        "airline": "span.carrier",
        "stops": "span.segment-count",
        "depart_time": "span.std",
    },
}

_MONEY = re.compile(r"[\d,]+")


def parse_money(text: str) -> Optional[float]:
    """'₹ 5,499' -> 5499.0 . Returns None on anything unparseable, which the
    cleaning stage then records as a rejected observation."""
    if not text:
        return None
    m = _MONEY.search(text.replace("\u20b9", "").strip())
    if not m:
        return None
    try:
        return float(m.group().replace(",", ""))
    except ValueError:
        return None


class StaticHtmlSource(FareSource):
    """httpx + BeautifulSoup adapter for server-rendered results pages."""

    def __init__(self, code: str, name: str, kind: str, url_template: str,
                 selector_set: str = "GENERIC_OTA"):
        super().__init__()
        self.code, self.name, self.kind = code, name, kind
        self.url_template = url_template
        self.sel = SELECTOR_REGISTRY[selector_set]

    def build_url(self, origin, destination, departure_date) -> str:
        return self.url_template.format(
            origin=origin, destination=destination,
            date=departure_date.strftime("%d-%m-%Y"),
            date_iso=departure_date.isoformat(),
        )

    def fetch(self, route_code, origin, destination, collection_date,
              departure_date, booking_window, days_ahead) -> List[RawQuote]:
        try:
            import httpx
            from bs4 import BeautifulSoup
        except ImportError:
            log.warning("httpx/bs4 not installed - live mode unavailable")
            return []

        url = self.build_url(origin, destination, departure_date)
        if not self.robots_allows(url):
            log.info("robots.txt disallows %s - skipping", url)
            return []

        self.limiter.wait()
        try:
            r = httpx.get(url, headers=self.headers(), timeout=20,
                          follow_redirects=True)
            r.raise_for_status()
        except Exception as exc:                      # network, 403, 5xx
            log.warning("%s fetch failed: %s", self.code, exc)
            return []

        soup = BeautifulSoup(r.text, "lxml")
        out: List[RawQuote] = []
        for row in soup.select(self.sel["result_row"])[:6]:
            fare_el = row.select_one(self.sel["fare"])
            fare = parse_money(fare_el.get_text() if fare_el else "")
            if fare is None:
                continue
            air_el = row.select_one(self.sel["airline"])
            airline = (air_el.get("alt") or air_el.get_text(strip=True)
                       if air_el else None)
            stops_el = row.select_one(self.sel["stops"])
            stops_txt = stops_el.get_text(strip=True).lower() if stops_el else ""
            stops = 0 if "non" in stops_txt or not stops_txt else 1
            out.append(RawQuote(
                route_code=route_code, collection_date=collection_date,
                departure_date=departure_date, booking_window=booking_window,
                days_ahead=days_ahead, source_code=self.code,
                source_kind=self.kind, fare=fare, airline=airline, stops=stops,
                meta={"url": url},
            ))
        log.info("%s %s %s -> %d quotes", self.code, route_code,
                 departure_date, len(out))
        return out


class RenderedSource(StaticHtmlSource):
    """Playwright adapter for JavaScript single-page portals.

    Install with:  pip install playwright && playwright install chromium
    Falls back silently to zero quotes if Playwright is absent, so the demo
    never crashes on a machine without a browser engine."""

    def fetch(self, route_code, origin, destination, collection_date,
              departure_date, booking_window, days_ahead) -> List[RawQuote]:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            log.info("playwright not installed - %s skipped", self.code)
            return []

        url = self.build_url(origin, destination, departure_date)
        if not self.robots_allows(url):
            return []

        self.limiter.wait()
        out: List[RawQuote] = []
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_page(user_agent=self.headers()["User-Agent"],
                                        locale="en-IN")
                page.goto(url, wait_until="networkidle", timeout=45_000)
                page.wait_for_selector(self.sel["result_row"], timeout=25_000)
                for row in page.query_selector_all(self.sel["result_row"])[:6]:
                    fare_el = row.query_selector(self.sel["fare"])
                    fare = parse_money(fare_el.inner_text() if fare_el else "")
                    if fare is None:
                        continue
                    out.append(RawQuote(
                        route_code=route_code, collection_date=collection_date,
                        departure_date=departure_date,
                        booking_window=booking_window, days_ahead=days_ahead,
                        source_code=self.code, source_kind=self.kind,
                        fare=fare, meta={"url": url, "engine": "playwright"},
                    ))
                browser.close()
        except Exception as exc:
            log.warning("%s render failed: %s", self.code, exc)
        return out


# Registry used by the pipeline when mode="live". URL templates are
# placeholders; fill in the real search-URL grammar per portal.
LIVE_SOURCES = [
    RenderedSource("MMT", "MakeMyTrip", "OTA",
                   "https://www.makemytrip.com/flight/search"
                   "?itinerary={origin}-{destination}-{date}&tripType=O&paxType=A-1&cabinClass=E"),
    RenderedSource("YATRA", "Yatra", "OTA",
                   "https://flight.yatra.com/air-search-ui/dom2/trigger"
                   "?type=O&flexi=0&noOfSegments=1&origin={origin}&destination={destination}&flight_depart_date={date}"),
    StaticHtmlSource("INDIGO", "IndiGo", "AIRLINE",
                     "https://www.goindigo.in/booking/flight-select"
                     "?origin={origin}&destination={destination}&departure={date_iso}",
                     selector_set="GENERIC_AIRLINE"),
]
