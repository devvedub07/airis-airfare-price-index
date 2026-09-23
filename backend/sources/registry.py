"""Named airline/OTA policy registry. Fail closed; no CAPTCHA bypass.

`health` here is a CONFIGURED state - a policy decision or "not yet observed".
It is never a made-up observation: a status such as CAPTCHA_DETECTED or
RATE_LIMITED is only ever written by a collector that actually saw it
(SourceHealthEvent, health_basis="observed"). The registry previously
hard-coded several of those, which read as live telemetry on the Sources page.
"""

from __future__ import annotations

SOURCE_POLICIES = [
    {
        "code": "MOSPI", "name": "MoSPI eSankhyiki airfare CPI",
        "kind": "OFFICIAL", "source_type": "CSV",
        "base_url": "https://esankhyiki.mospi.gov.in/",
        "policy_status": "PERMITTED",
        "policy_note": "Official statistical reference series. Not flight-level quotes.",
        "health": "AVAILABLE", "js_required": False, "enabled": True,
    },
    {
        "code": "DGCA", "name": "DGCA city-pair passenger traffic",
        "kind": "OFFICIAL", "source_type": "CSV",
        "base_url": "https://www.dgca.gov.in/",
        "policy_status": "PERMITTED",
        "policy_note": "Official traffic tables for route-basket weights. Not fares.",
        "health": "AVAILABLE", "js_required": False, "enabled": True,
    },
    {
        "code": "INDIGO", "name": "IndiGo", "kind": "AIRLINE",
        "source_type": "WEB", "base_url": "https://www.goindigo.in/",
        "robots_url": "https://www.goindigo.in/robots.txt",
        "policy_status": "REVIEW",
        "policy_note": "Live robots.txt is fetched first. If unread, a dated public snapshot is used — still honouring Disallow. /booking is allowed. Fares are JS-rendered (Playwright); CAPTCHA is detected, not solved. Quotes are indexed only when the collector confirms the departure date on the page.",
        "health": "UNVERIFIED", "js_required": True, "enabled": True,
    },
    {
        "code": "AIRINDIA", "name": "Air India", "kind": "AIRLINE",
        "source_type": "WEB", "base_url": "https://www.airindia.com/",
        "policy_status": "AUTH_LIKELY",
        "policy_note": "Search typically requires a session. Not collected until a permitted API or data-sharing route exists.",
        "health": "DISABLED", "js_required": True, "enabled": False,
    },
    {
        "code": "AIRINDIAEX", "name": "Air India Express", "kind": "AIRLINE",
        "source_type": "WEB", "base_url": "https://www.airindiaexpress.com/",
        "policy_status": "REVIEW",
        "policy_note": "Not collected until robots/ToS review is green.",
        "health": "DISABLED", "js_required": True, "enabled": False,
    },
    {
        "code": "AKASA", "name": "Akasa Air", "kind": "AIRLINE",
        "source_type": "WEB", "base_url": "https://www.akasaair.com/",
        "robots_url": "https://www.akasaair.com/robots.txt",
        "policy_status": "REVIEW",
        "policy_note": "Live robots.txt has no Disallow. Polite sample reads the public fare-sheet PDF linked from the homepage (published min/max bands, not a booking-engine quote). WAF/CAPTCHA is detected, not bypassed. Published bands are reference only; widget quotes are indexed only when the departure date is confirmed.",
        "health": "UNVERIFIED", "js_required": True, "enabled": True,
    },
    {
        "code": "SPICEJET", "name": "SpiceJet", "kind": "AIRLINE",
        "source_type": "WEB", "base_url": "https://www.spicejet.com/",
        "policy_status": "REVIEW",
        "policy_note": "Not collected: robots.txt and terms of service review pending.",
        "health": "DISABLED", "js_required": True, "enabled": False,
    },
    {
        "code": "MMT", "name": "MakeMyTrip", "kind": "OTA",
        "source_type": "WEB", "base_url": "https://www.makemytrip.com/",
        "policy_status": "RESTRICTED",
        "policy_note": "Not collected: terms of service have not been cleared for automated collection. Route through a data-sharing arrangement.",
        "health": "DISABLED", "js_required": True, "enabled": False,
    },
    {
        "code": "YATRA", "name": "Yatra", "kind": "OTA",
        "source_type": "WEB", "base_url": "https://www.yatra.com/",
        "policy_status": "RESTRICTED",
        "policy_note": "Not collected: robots.txt and terms of service review pending.",
        "health": "DISABLED", "js_required": True, "enabled": False,
    },
    {
        "code": "EASEMYTRIP", "name": "EaseMyTrip", "kind": "OTA",
        "source_type": "WEB", "base_url": "https://www.easemytrip.com/",
        "policy_status": "RESTRICTED",
        "policy_note": "Named in SIH26056. Not collected: terms of service have not been cleared for automated collection.",
        "health": "DISABLED", "js_required": True, "enabled": False,
    },
    {
        "code": "IXIGO", "name": "Ixigo", "kind": "OTA",
        "source_type": "WEB", "base_url": "https://www.ixigo.com/",
        "policy_status": "RESTRICTED",
        "policy_note": "Named in SIH26056; collection disabled.",
        "health": "DISABLED", "js_required": True, "enabled": False,
    },
    {
        "code": "GOIBIBO", "name": "Goibibo", "kind": "OTA",
        "source_type": "WEB", "base_url": "https://www.goibibo.com/",
        "policy_status": "RESTRICTED",
        "policy_note": "Collection disabled pending ToS.",
        "health": "DISABLED", "js_required": True, "enabled": False,
    },
    {
        "code": "CLEARTRIP", "name": "Cleartrip", "kind": "OTA",
        "source_type": "WEB", "base_url": "https://www.cleartrip.com/",
        "policy_status": "RESTRICTED",
        "policy_note": "Collection disabled pending ToS.",
        "health": "DISABLED", "js_required": True, "enabled": False,
    },
    {
        "code": "INGEST", "name": "Real panel / licensed partner feed importer",
        "kind": "FILE", "source_type": "CSV",
        "base_url": "",
        "policy_status": "PERMITTED",
        "policy_note": "The production path: airline or OTA data shared under the Collection of Statistics Act, 2008, or a dated real panel. `python -m backend.ingest` refuses any file without provenance. Empty until one is loaded.",
        "health": "READY", "js_required": False, "enabled": True,
    },
    {
        "code": "SYNTHETIC", "name": "CONTROLLED structural fare-surface simulator",
        "kind": "CONTROLLED", "source_type": "SIMULATOR",
        "policy_status": "PERMITTED",
        "policy_note": "Methodology test harness only. Never used as official validation.",
        "health": "AVAILABLE", "js_required": False, "enabled": True,
    },
]


def seed_registry(session):
    from ..db import SourceRegistry

    session.query(SourceRegistry).delete()
    for row in SOURCE_POLICIES:
        session.add(SourceRegistry(
            code=row["code"], name=row["name"], kind=row["kind"],
            source_type=row.get("source_type"),
            base_url=row.get("base_url"),
            robots_url=row.get("robots_url"),
            policy_status=row.get("policy_status"),
            policy_note=row.get("policy_note"),
            health=row.get("health", "DISABLED"),
            health_basis="configured",
            js_required=bool(row.get("js_required")),
            enabled=bool(row.get("enabled")),
        ))
    session.commit()
