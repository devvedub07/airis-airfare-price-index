"""Policy-aware Akasa Air adapter. Public homepage widget; detect walls, never bypass."""

from __future__ import annotations

import logging
import re
from datetime import date, timedelta
from typing import List
from urllib.parse import urlparse

from ..config import MAX_VALID_FARE, MIN_VALID_FARE, STAT_USER_AGENT
from ..scrapers.base import FareSource, RateLimiter
from .browser import persist_and_close, open_page
from .classifier import classify_response
from .live_indigo import amounts_from_payload, city_name
from .verify import date_in_text
from .types import CollectionResult, RawQuote

log = logging.getLogger("airis.live")
_RUPEE = re.compile(r"(?:₹|INR|Rs\.?)\s*[\d,]+", re.I)
_FARE_SHEET_HREF = re.compile(
    r"https://assets\.akasaair\.com/[^\s\"']+fare-sheet[^\s\"']+\.pdf",
    re.I,
)
_INT = re.compile(r"[\d,]+")


def _akasa_host(url: str) -> bool:
    host = urlparse(url).netloc.lower()
    return host == "akasaair.com" or host.endswith(".akasaair.com")


def fare_sheet_url_from_html(html: str) -> str | None:
    match = _FARE_SHEET_HREF.search(html or "")
    return match.group(0) if match else None


def _city_token(city: str) -> str:
    if city.lower() == "delhi":
        return r"(?:New )?Delhi"
    return re.escape(city)


def parse_fare_sheet_pair(text: str, origin_city: str, dest_city: str) -> List[float]:
    """Level-1 minimum and maximum published bands for one city pair."""
    origin = _city_token(origin_city)
    dest = _city_token(dest_city)
    row = re.compile(
        rf"{origin}\s*[-–]\s*{dest}\s+(Minimum|Maximum)\s+([0-9,.\s]+)",
        re.I,
    )
    min_l1 = max_l1 = None
    for match in row.finditer(text or ""):
        nums = [float(n.replace(",", "")) for n in _INT.findall(match.group(2))]
        if len(nums) < 3:
            continue
        levels = [n for n in nums[2:] if MIN_VALID_FARE <= n <= MAX_VALID_FARE]
        if not levels:
            continue
        if match.group(1).lower() == "minimum":
            min_l1 = levels[0]
        else:
            max_l1 = levels[0]
    out: List[float] = []
    for fare in (min_l1, max_l1):
        if fare is not None and fare not in out:
            out.append(fare)
    return out


class PolicyAwareAkasaSource(FareSource):
    code = "AKASA"
    name = "Akasa Air"
    kind = "AIRLINE"
    base_url = "https://www.akasaair.com/"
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
                booking_window, days_ahead, url, engine,
                source_type="WEB", data_mode="REAL_LIVE") -> List[RawQuote]:
        out = []
        seen = set()
        labels = ("TARIFF_MIN_L1", "TARIFF_MAX_L1")
        for i, fare in enumerate(fares):
            if fare in seen:
                continue
            seen.add(fare)
            out.append(RawQuote(
                route_code=route_code,
                collection_date=collection_date,
                departure_date=departure_date,
                booking_window=booking_window,
                days_ahead=days_ahead,
                source_code=self.code,
                source_kind=self.kind,
                airline="Akasa Air",
                fare=fare,
                fare_type=labels[i] if source_type == "TARIFF" and i < 2 else None,
                data_mode=data_mode,
                source_type=source_type,
                availability="AVAILABLE",
                collection_status="OK",
                meta={"url": url, "engine": engine},
            ))
            if len(out) >= 6:
                break
        return out

    def _fares_from_text(self, text: str) -> List[float]:
        from .money import parse_money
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

    def _collect_tariff(
        self, origin: str, destination: str, departure_date: date,
        route_code: str, collection_date: date, booking_window: str,
        days_ahead: int,
    ) -> CollectionResult | None:
        """Public fare-sheet PDF linked from the allowed homepage. Not a PNR quote."""
        try:
            import httpx
            from pypdf import PdfReader
        except ImportError:
            return CollectionResult(
                health="SOURCE_ERROR",
                collection_status="SOURCE_ERROR",
                detail="Install httpx and pypdf to read Akasa's public fare sheet.",
                quotes=[],
            )
        try:
            home = httpx.get(
                self.base_url, headers=self.headers(),
                timeout=25, follow_redirects=True,
            )
        except Exception as exc:
            return CollectionResult(**classify_response(error=str(exc)), quotes=[])
        pdf_url = fare_sheet_url_from_html(home.text)
        if not pdf_url:
            return None
        blocked = self._policy_or_block(pdf_url)
        if blocked:
            return blocked
        self.limiter.wait()
        try:
            pdf = httpx.get(
                pdf_url, headers=self.headers(),
                timeout=40, follow_redirects=True,
            )
        except Exception as exc:
            return CollectionResult(**classify_response(error=str(exc)), quotes=[])
        if pdf.status_code != 200 or not pdf.content.startswith(b"%PDF"):
            return CollectionResult(
                health="SOURCE_ERROR",
                collection_status="SOURCE_ERROR",
                http_status=pdf.status_code,
                detail=f"Fare sheet HTTP {pdf.status_code} or not a PDF.",
                quotes=[],
            )
        try:
            from io import BytesIO
            reader = PdfReader(BytesIO(pdf.content))
            text = "\n".join((page.extract_text() or "") for page in reader.pages)
        except Exception as exc:
            return CollectionResult(
                health="PARSING_ERROR",
                collection_status="PARSING_ERROR",
                detail=f"Could not read fare-sheet PDF text: {exc}",
                quotes=[],
            )
        fares = parse_fare_sheet_pair(text, city_name(origin), city_name(destination))
        if not fares:
            return CollectionResult(
                health="PARSING_ERROR",
                collection_status="PARSING_ERROR",
                http_status=200,
                detail=(
                    f"Fare sheet downloaded but no published band for "
                    f"{origin}-{destination}."
                ),
                quotes=[],
            )
        quotes = self._quotes(
            fares, route_code, collection_date, departure_date,
            booking_window, days_ahead, pdf_url, "fare-sheet-pdf",
            source_type="TARIFF", data_mode="REAL_LIVE",
        )
        return CollectionResult(
            health="AVAILABLE",
            collection_status="OK",
            http_status=200,
            detail=(
                f"Public Akasa fare sheet {pdf_url} Level-1 min/max for "
                f"{origin}-{destination}. Published tariff bands, not a "
                f"booking-engine T+7 inventory quote."
            ),
            quotes=quotes,
        )

    def _collect_widget(self, origin: str, destination: str,
                        departure_date: date) -> tuple[str, str, List[float], dict]:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            return self.base_url, "", [], {
                "health": "JS_REQUIRED",
                "collection_status": "JS_REQUIRED",
                "detail": "Akasa fares are JS-rendered. Install Playwright: "
                          "pip install playwright && playwright install chromium",
            }

        origin_city = city_name(origin)
        dest_city = city_name(destination)
        json_fares: List[float] = []
        body = ""
        text = ""
        final_url = self.base_url
        title = ""

        def on_response(response) -> None:
            try:
                if not _akasa_host(response.url) or response.status != 200:
                    return
                ctype = (response.headers.get("content-type") or "").lower()
                if "json" not in ctype:
                    return
                amounts_from_payload(response.json(), json_fares)
            except Exception:
                return

        try:
            with sync_playwright() as p:
                browser, context, page, host = open_page(p, self.base_url)
                page.on("response", on_response)
                page.goto(self.base_url, wait_until="domcontentloaded", timeout=45_000)
                page.wait_for_timeout(1500)
                try:
                    page.get_by_role(
                        "button", name=re.compile(r"Accept cookies", re.I)
                    ).click(timeout=8000, force=True)
                    page.wait_for_timeout(2000)
                except Exception:
                    pass
                from_box = page.get_by_role("textbox", name=re.compile(r"From", re.I)).first
                try:
                    from_box.wait_for(state="visible", timeout=10_000)
                except Exception:
                    snippet = ""
                    url = self.base_url
                    try:
                        snippet = re.sub(r"\s+", " ", page.inner_text("body")[:400])
                        url = page.url
                    except Exception:
                        pass
                    persist_and_close(browser, context, host)
                    return url, "", [], {
                        "health": "PARSING_ERROR",
                        "collection_status": "PARSING_ERROR",
                        "http_status": 200,
                        "detail": (
                            "Akasa cookie banner dismissed (or absent) but the public "
                            "From/To widget did not become visible. "
                            f"snippet={snippet!r}"
                        ),
                    }
                to_box = page.get_by_role("textbox", name=re.compile(r"^To", re.I)).first
                from_box.click()
                from_box.fill(origin_city)
                page.wait_for_timeout(700)
                opt = page.get_by_text(re.compile(origin, re.I)).first
                try:
                    opt.click(timeout=3000)
                except Exception:
                    page.keyboard.press("Enter")
                to_box.click()
                to_box.fill(dest_city)
                page.wait_for_timeout(700)
                opt = page.get_by_text(re.compile(destination, re.I)).first
                try:
                    opt.click(timeout=3000)
                except Exception:
                    page.keyboard.press("Enter")
                search = page.get_by_role("button", name=re.compile(r"Search Flights", re.I))
                try:
                    search.click(timeout=5000)
                    page.get_by_text(re.compile(r"₹")).first.wait_for(timeout=15_000)
                except Exception:
                    page.wait_for_timeout(4000)
                final_url = page.url
                body = page.content()
                text = page.inner_text("body")
                title = page.title()
                persist_and_close(browser, context, host)
        except Exception as exc:
            log.exception("Akasa widget collect failed")
            msg = str(exc)
            if "Timeout" in type(exc).__name__ or "Timeout" in msg:
                return self.base_url, "", [], {
                    "health": "PARSING_ERROR",
                    "collection_status": "PARSING_ERROR",
                    "detail": f"Akasa widget timed out waiting for a public control. {exc}",
                }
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
                    "detail": f"Playwright widget failed: {exc}",
                }
            return self.base_url, "", [], cls

        snippet = re.sub(r"\s+", " ", (text or "")[:400])
        visible = self._fares_from_text(text)
        fares = json_fares or visible
        cls = classify_response(http_status=200, body=body[:12000], robots_allowed=True)
        if not fares and cls["health"] in (
            "CAPTCHA_DETECTED", "BLOCKED", "AUTH_REQUIRED"
        ):
            cls["detail"] = (
                f"{cls['detail']} url={final_url} title={title!r}. Detected, not bypassed."
            )
            return final_url, body, [], cls
        if not fares:
            return final_url, body, [], {
                "health": "PARSING_ERROR",
                "collection_status": "PARSING_ERROR",
                "http_status": 200,
                "detail": (
                    "Akasa homepage widget ran but no public fare amounts were visible. "
                    f"url={final_url} title={title!r} snippet={snippet!r}"
                ),
            }
        engine = "playwright-json" if json_fares else "playwright-dom"
        return final_url, body, fares, {
            "health": "AVAILABLE",
            "collection_status": "OK",
            "http_status": 200,
            "detail": f"Collected via {engine} from {final_url}",
            "engine": engine,
        }

    def collect(self, origin: str, destination: str, departure_date: date,
                route_code: str, collection_date: date, booking_window: str,
                days_ahead: int) -> CollectionResult:
        blocked = self._policy_or_block(self.base_url)
        if blocked:
            return blocked
        self.limiter.wait()
        tariff = self._collect_tariff(
            origin, destination, departure_date, route_code,
            collection_date, booking_window, days_ahead,
        )
        if tariff and tariff.quotes:
            return tariff
        if tariff and tariff.health in ("ROBOTS_DISALLOWED", "ROBOTS_UNREADABLE"):
            return tariff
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
        )
        verified = date_in_text(body, url, departure_date)
        for q in quotes:
            q.meta["date_verified"] = verified
        detail = cls.get("detail") or (tariff.detail if tariff else "")
        if quotes:
            detail = (
                f"{detail} Collected {len(quotes)} visible total fares. "
                "Components left null (source did not split them)."
            ).strip()
            cls = {
                "health": "AVAILABLE",
                "collection_status": "OK",
                "http_status": cls.get("http_status", 200),
                "detail": detail,
            }
        elif tariff:
            return tariff
        return CollectionResult(
            health=cls["health"],
            collection_status=cls["collection_status"],
            http_status=cls.get("http_status"),
            detail=cls.get("detail", detail),
            quotes=quotes,
        )


def collect_sample_cell() -> CollectionResult:
    src = PolicyAwareAkasaSource()
    today = date.today()
    return src.collect(
        "DEL", "BOM", today + timedelta(days=7),
        "DEL-BOM", today, "W07", 7,
    )
