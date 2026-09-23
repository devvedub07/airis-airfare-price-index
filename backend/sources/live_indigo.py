"""Policy-aware IndiGo adapter. Public homepage widget; detect walls, never bypass."""

from __future__ import annotations

import logging
import re
from datetime import date, timedelta
from typing import Any, List
from urllib.parse import urlparse

from ..config import MAX_VALID_FARE, MIN_VALID_FARE, ROUTES, STAT_USER_AGENT
from ..scrapers.base import FareSource, RateLimiter
from .money import parse_money
from .verify import date_in_text
from .classifier import classify_response
from .fare_parts import extract_split_rows
from .browser import host_of, persist_and_close, open_page
from .types import CollectionResult, RawQuote

log = logging.getLogger("airis.live")
_RUPEE = re.compile(r"(?:₹|INR|Rs\.?)\s*[\d,]+", re.I)
_FARE_KEY = re.compile(
    r"(fare|amount|price|total|inr|adult|charge|tariff)", re.I
)
# A key that names a component or a reduction is not a fare, however much its
# value looks like one (taxes alone are routinely above the plausibility floor).
_NOT_FARE_KEY = re.compile(
    r"(tax|fee|charge|surcharge|discount|cashback|udf|gst|convenience|base|"
    r"count|infant|child|seat)", re.I)
_COOKIE_BTN = re.compile(
    r"Accept Essential|Accept All|Accept|Agree|Close|Got it", re.I
)


def city_name(iata: str) -> str:
    code = (iata or "").upper()
    for row in ROUTES:
        if row[1] == code:
            return row[3]
        if row[2] == code:
            return row[4]
    return code


def amounts_from_payload(obj: Any, found: List[float] | None = None) -> List[float]:
    """Pull fare-like numbers from booking JSON. Ignores counts and years."""
    if found is None:
        found = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            if _NOT_FARE_KEY.search(str(key)) and not isinstance(value, (dict, list)):
                continue
            if isinstance(value, (int, float)) and _FARE_KEY.search(str(key)):
                fare = float(value)
                if MIN_VALID_FARE <= fare <= MAX_VALID_FARE:
                    found.append(fare)
            elif isinstance(value, str) and _FARE_KEY.search(str(key)):
                fare = parse_money(value)
                if fare is not None and MIN_VALID_FARE <= fare <= MAX_VALID_FARE:
                    found.append(fare)
            else:
                amounts_from_payload(value, found)
    elif isinstance(obj, list):
        for item in obj:
            amounts_from_payload(item, found)
    return found


def _same_indigo_host(url: str) -> bool:
    host = urlparse(url).netloc.lower()
    return host == "goindigo.in" or host.endswith(".goindigo.in")


def is_edge_block_page(html: str, text: str = "") -> bool:
    """Akamai failover / generic error shell — not a fare listing."""
    blob = f"{html} {text}".lower()
    if "akamfailoverpage" in blob:
        return True
    return (
        "something went wrong" in blob
        and "customer support" in blob
        and len(html or "") < 8000
    )


class PolicyAwareLiveSource(FareSource):
    code = "INDIGO"
    name = "IndiGo"
    kind = "AIRLINE"
    base_url = "https://www.goindigo.in/"
    requests_per_second = 0.4

    def __init__(self):
        super().__init__()
        self.limiter = RateLimiter(self.requests_per_second)

    def headers(self) -> dict:
        return {
            "User-Agent": STAT_USER_AGENT,
            "Accept": "text/html,application/json",
            "Accept-Language": "en-IN,en;q=0.9",
        }

    def _quotes(self, fares, route_code, collection_date, departure_date,
                booking_window, days_ahead, url, engine, parts=None) -> List[RawQuote]:
        parts = parts or {}
        out = []
        seen = set()
        for fare in fares:
            if fare in seen:
                continue
            seen.add(fare)
            extra = parts.get(fare) or {}
            out.append(RawQuote(
                route_code=route_code,
                collection_date=collection_date,
                departure_date=departure_date,
                booking_window=booking_window,
                days_ahead=days_ahead,
                source_code=self.code,
                source_kind=self.kind,
                fare=fare,
                base_fare=extra.get("base_fare"),
                taxes=extra.get("taxes"),
                udf_fee=extra.get("udf_fee"),
                convenience_fee=extra.get("convenience_fee"),
                data_mode="REAL_LIVE",
                source_type="WEB",
                availability="AVAILABLE",
                collection_status="OK",
                meta={"url": url, "engine": engine},
            ))
            if len(out) >= 6:
                break
        return out

    def _fares_from_text(self, text: str) -> List[float]:
        found = []
        for token in _RUPEE.findall(text or ""):
            fare = parse_money(token)
            if fare is None:
                continue
            if MIN_VALID_FARE <= fare <= MAX_VALID_FARE:
                found.append(fare)
        return found

    def _policy_or_block(self, url: str) -> CollectionResult | None:
        policy = self.robots_check(url)
        if policy.get("unread"):
            cls = classify_response(
                robots_unread=True,
                http_status=policy.get("http_status"),
                error=policy.get("detail"),
            )
            return CollectionResult(**cls, quotes=[])
        if not policy.get("allowed"):
            cls = classify_response(
                robots_allowed=False,
                http_status=policy.get("http_status"),
                error=policy.get("detail"),
            )
            return CollectionResult(**cls, quotes=[])
        return None

    def _dismiss_overlays(self, page) -> None:
        for pattern in (_COOKIE_BTN, re.compile(r"No thanks|Not now", re.I)):
            loc = page.get_by_role("button", name=pattern)
            try:
                if loc.count() and loc.first.is_visible():
                    loc.first.click(timeout=2500)
                    page.wait_for_timeout(400)
            except Exception:
                continue

    def _click_first(self, page, *locators) -> bool:
        for loc in locators:
            try:
                if loc.count() and loc.first.is_enabled():
                    loc.first.click(timeout=4000)
                    return True
            except Exception:
                continue
        return False

    def _fill_station(self, page, field: str, city: str, iata: str) -> None:
        """Open From/To, type city, pick the matching airport suggestion."""
        label = re.compile(rf"{field}|{city}|{iata}", re.I)
        opened = self._click_first(
            page,
            page.get_by_role("button", name=label),
            page.get_by_role("combobox", name=label),
            page.get_by_role("textbox", name=label),
            page.get_by_placeholder(label),
        )
        box = page.locator("input:visible").last
        try:
            box.fill("")
            box.type(city, delay=60)
        except Exception:
            page.keyboard.type(city, delay=60)
        page.wait_for_timeout(900)
        picked = self._click_first(
            page,
            page.get_by_role("option", name=re.compile(rf"{city}|{iata}", re.I)),
            page.get_by_text(re.compile(rf"{iata}"), exact=False),
            page.locator("[role='option'], li, button").filter(
                has_text=re.compile(iata, re.I)
            ),
        )
        if not picked:
            page.keyboard.press("Enter")
        page.wait_for_timeout(400)

    def _collect_widget(self, origin: str, destination: str,
                        departure_date: date) -> tuple[str, str, List[float], dict]:
        """Drive the public homepage booking widget. Detect CAPTCHA; never solve it."""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            return self.base_url, "", [], {
                "health": "JS_REQUIRED",
                "collection_status": "JS_REQUIRED",
                "detail": "IndiGo fares are JS-rendered. Install Playwright: "
                          "pip install playwright && playwright install chromium",
            }

        origin_city = city_name(origin)
        dest_city = city_name(destination)
        json_fares: List[float] = []
        json_parts: dict = {}
        body = ""
        text = ""
        final_url = self.base_url
        title = ""

        def on_response(response) -> None:
            try:
                url = response.url
                if not _same_indigo_host(url):
                    return
                if response.status != 200:
                    return
                ctype = (response.headers.get("content-type") or "").lower()
                if "json" not in ctype:
                    return
                payload = response.json()
                amounts_from_payload(payload, json_fares)
                for row in extract_split_rows(payload):
                    json_fares.append(row["fare"])
                    if any(row.get(k) for k in (
                        "base_fare", "taxes", "udf_fee", "convenience_fee"
                    )):
                        json_parts[row["fare"]] = row
            except Exception:
                return

        try:
            with sync_playwright() as p:
                browser, context, page, host = open_page(p, self.base_url)
                page.on("response", on_response)
                page.goto(self.base_url, wait_until="domcontentloaded", timeout=45_000)
                page.wait_for_timeout(1500)
                body = page.content()
                text = page.inner_text("body")
                if is_edge_block_page(body, text):
                    final_url = page.url
                    persist_and_close(browser, context, host)
                    return final_url, body, [], {
                        "health": "BLOCKED",
                        "collection_status": "BLOCKED",
                        "http_status": 200,
                        "detail": (
                            "IndiGo returned an Akamai failover/error page to this "
                            "automated browser. Detected, not bypassed. Public fare "
                            "amounts were not collected."
                        ),
                    }
                self._dismiss_overlays(page)
                if origin.upper() != "DEL":
                    self._fill_station(page, "Going from|From", origin_city, origin)
                self._fill_station(page, "Going to", dest_city, destination)
                searched = self._click_first(
                    page,
                    page.get_by_role("button", name=re.compile(r"^Search$", re.I)),
                    page.get_by_role("button", name=re.compile(r"Search flights", re.I)),
                    page.locator("button").filter(has_text=re.compile(r"^Search$", re.I)),
                )
                if searched:
                    try:
                        page.get_by_text(re.compile(r"₹")).first.wait_for(timeout=15_000)
                    except Exception:
                        page.wait_for_timeout(5000)
                final_url = page.url
                body = page.content()
                text = page.inner_text("body")
                title = page.title()
                persist_and_close(browser, context, host_of(final_url) if final_url else host)
        except Exception as exc:
            log.exception("IndiGo widget collect failed")
            msg = str(exc)
            if "Executable doesn't exist" in msg or "playwright install" in msg.lower():
                return self.base_url, "", [], {
                    "health": "JS_REQUIRED",
                    "collection_status": "JS_REQUIRED",
                    "detail": "Playwright Chromium is not installed. "
                              "Run: py -3 -m playwright install chromium",
                }
            cls = classify_response(error=msg)
            if cls["health"] == "AVAILABLE":
                cls = {
                    "health": "SOURCE_ERROR",
                    "collection_status": "SOURCE_ERROR",
                    "http_status": None,
                    "detail": f"Playwright widget failed: {exc}",
                }
            return self.base_url, "", [], cls

        snippet = re.sub(r"\s+", " ", (text or "")[:400])
        if is_edge_block_page(body, text):
            return final_url, body, [], {
                "health": "BLOCKED",
                "collection_status": "BLOCKED",
                "http_status": 200,
                "detail": (
                    "IndiGo returned an Akamai failover/error page to this "
                    "automated browser. Detected, not bypassed."
                ),
            }
        visible = self._fares_from_text(text)
        fares = json_fares or visible
        cls = classify_response(
            http_status=200, body=body[:12000], robots_allowed=True
        )
        # Header "Sign in" is marketing chrome, not a fare wall if amounts exist.
        if not fares and cls["health"] in (
            "CAPTCHA_DETECTED", "BLOCKED", "AUTH_REQUIRED"
        ):
            cls["detail"] = (
                f"{cls['detail']} url={final_url} title={title!r}. Detected, not bypassed."
            )
            return final_url, body, [], cls
        if not fares:
            cls = {
                "health": "PARSING_ERROR",
                "collection_status": "PARSING_ERROR",
                "http_status": 200,
                "detail": (
                    f"Homepage widget ran but no public fare amounts were visible "
                    f"(login wall, empty results, or selector drift). "
                    f"url={final_url} title={title!r} snippet={snippet!r}"
                ),
            }
            return final_url, body, [], cls
        engine = "playwright-json" if json_fares else "playwright-dom"
        cls = {
            "health": "AVAILABLE",
            "collection_status": "OK",
            "http_status": 200,
            "detail": f"Collected via {engine} from {final_url}",
            "engine": engine,
            "parts": json_parts,
        }
        return final_url, body, fares, cls

    def collect(self, origin: str, destination: str, departure_date: date,
                route_code: str, collection_date: date, booking_window: str,
                days_ahead: int) -> CollectionResult:
        blocked = self._policy_or_block(self.base_url)
        if blocked:
            return blocked

        self.limiter.wait()
        url, body, fares, cls = self._collect_widget(
            origin, destination, departure_date
        )
        if urlparse(url).netloc and urlparse(url).netloc != urlparse(self.base_url).netloc:
            blocked = self._policy_or_block(url)
            if blocked:
                return blocked

        quotes = self._quotes(
            fares, route_code, collection_date, departure_date,
            booking_window, days_ahead, url, cls.get("engine", "playwright"),
            parts=cls.get("parts") or {},
        )
        verified = date_in_text(body, url, departure_date)
        for q in quotes:
            q.meta["date_verified"] = verified
        detail = cls.get("detail") or ""
        if quotes:
            split_n = sum(
                1 for q in quotes
                if q.base_fare is not None or q.taxes is not None
            )
            if split_n:
                split_note = f"{split_n} quotes include source-split components."
            else:
                split_note = "Components left null (source did not split them)."
            detail = (
                f"{detail} Collected {len(quotes)} visible total fares. {split_note}"
            ).strip()
            cls = {
                "health": "AVAILABLE",
                "collection_status": "OK",
                "http_status": cls.get("http_status", 200),
                "detail": detail,
            }
        return CollectionResult(
            health=cls["health"],
            collection_status=cls["collection_status"],
            http_status=cls.get("http_status"),
            detail=cls.get("detail", detail),
            quotes=quotes,
        )


def collect_sample_cell() -> CollectionResult:
    src = PolicyAwareLiveSource()
    today = date.today()
    return src.collect(
        "DEL", "BOM", today + timedelta(days=7),
        "DEL-BOM", today, "W07", 7,
    )
