"""Fill official SIH2026.pptx with airis / SIH26056 copy. Does not add/remove slides."""

from __future__ import annotations

import shutil
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.oxml import parse_xml
from pptx.util import Pt

NSMAP = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
A_NS = NSMAP["a"]

TEMPLATE = Path(r"c:\Users\dushy\OneDrive\Documents\SIH2026.pptx")
OUT = Path(__file__).resolve().parent / "SIH26056_airis_official.pptx"
DOWNLOADS = Path(r"c:\Users\dushy\Downloads\SIH26056_airis_official.pptx")

INK = RGBColor(0x1A, 0x1A, 0x1A)


def _set_spacing(p, before=0, after=40, line_pct=108000):
    pPr = p._p.get_or_add_pPr()
    for tag in ("lnSpc", "spcBef", "spcAft"):
        for child in list(pPr):
            if child.tag == f"{{{A_NS}}}{tag}":
                pPr.remove(child)
    pPr.append(parse_xml(
        f'<a:lnSpc xmlns:a="{A_NS}"><a:spcPct val="{line_pct}"/></a:lnSpc>'
    ))
    pPr.append(parse_xml(
        f'<a:spcBef xmlns:a="{A_NS}"><a:spcPts val="{before}"/></a:spcBef>'
    ))
    pPr.append(parse_xml(
        f'<a:spcAft xmlns:a="{A_NS}"><a:spcPts val="{after}"/></a:spcAft>'
    ))


def _clear(tf):
    el = tf._txBody
    for child in list(el):
        if child.tag == f"{{{A_NS}}}p":
            el.remove(child)


def _run(p, text, *, size, bold=False, color=INK, name="Arial"):
    r = p.add_run()
    r.text = text
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.name = name
    r.font.color.rgb = color
    return r


def _para(tf, *, size=13, bold=False):
    p = tf.add_paragraph()
    p.level = 0
    _set_spacing(p)
    pPr = p._p.get_or_add_pPr()
    # keep template bullet if present on first leftover? we cleared all
    return p


def fill_lines(shape, lines, *, size=13):
    """lines: str or (bold_label, rest) tuples."""
    tf = shape.text_frame
    tf.word_wrap = True
    _clear(tf)
    first = True
    for item in lines:
        p = tf.add_paragraph()
        p.level = 0
        _set_spacing(p, after=60 if size >= 14 else 40)
        if first:
            first = False
        if isinstance(item, tuple):
            label, rest = item
            _run(p, label, size=size, bold=True)
            _run(p, rest, size=size, bold=False)
        else:
            _run(p, item, size=size, bold=False)


def set_plain(shape, text, *, size=28, bold=True):
    tf = shape.text_frame
    tf.word_wrap = True
    _clear(tf)
    p = tf.add_paragraph()
    p.level = 0
    _set_spacing(p, after=0, line_pct=100000)
    _run(p, text, size=size, bold=bold, name="Times New Roman")


def shape_by_name(slide, name):
    for sh in slide.shapes:
        if sh.name == name:
            return sh
    raise KeyError(name)


def main():
    shutil.copyfile(TEMPLATE, OUT)
    prs = Presentation(OUT)

    s1 = prs.slides[0]
    fill_lines(shape_by_name(s1, "TextBox 9"), [
        ("Problem Statement ID – ", "SIH26056"),
        ("Problem Statement Title – ",
         "Development of a Real-time Airfare Price Index for India through "
         "Automated Web Scraping of Airline and OTA Portals for Augmentation of CPI"),
        ("Theme – ", "Travel & Tourism"),
        ("PS Category – ", "Software"),
        ("Team ID – ", "[fill from SIH portal]"),
        ("Team Name – ", "[fill as registered on portal]"),
        ("Product – ", "airis  |  measurement layer for CPI airfare, not a travel app"),
    ], size=14)

    s2 = prs.slides[1]
    set_plain(shape_by_name(s2, "Title 1"), "airis — Airfare Price Index", size=28)
    fill_lines(shape_by_name(s2, "TextBox 8"), [
        ("Proposed Solution", ""),
        ("1. ", "Fare surface collected daily across 16 DGCA-weighted city-pairs and "
         "5 advance-purchase windows (T+1, T+7, T+15, T+30, T+45)."),
        ("2. ", "Cleaning pipeline: plausibility bands, MAD outlier flags, "
         "sold-out ≠ ₹0; rejected quotes kept with a reason."),
        ("3. ", "Tier-1 Jevons: each (route × window × source) item is divided by its own "
         "base price, so a portal appearing or vanishing cannot move the index."),
        ("4. ", "Tier-2 Laspeyres: routes combined with DGCA passenger-share weights; "
         "missing cells renormalise instead of breaking the index."),
        ("5. ", "Four labelled data modes — CONTROLLED (simulator, validates the engine), "
         "REAL_HISTORICAL (only via a provenance-checked import), OFFICIAL (MoSPI/DGCA), "
         "REAL_LIVE — never mixed in one series."),
        ("6. ", "Working dashboard: national index with 95% sampling band, lead-time premium "
         "curve, source health, engine-recovery validation, quality report + REST API."),
        ("Innovativeness", ""),
        ("Bias-Immune, Transparent Pricing: ",
         "Index built on price relatives, not raw levels, so portal fees never "
         "move the number; every rejected fare is flagged, not deleted."),
        ("Statistical Rigor Over Naive Averaging: ",
         "Two-tier geometric-mean construction (Jevons + passenger-weighted "
         "Laspeyres) — the method statistical offices use, not a simple mean."),
        ("Self-Healing Coverage: ",
         "Route weights auto-renormalise over routes actually observed that day, "
         "so one failed scrape never distorts the national index."),
        ("Detect, Not Bypass: ",
         "robots.txt, CAPTCHA and WAF are classified and stopped; production path "
         "is a MoSPI MoU, not anti-bot evasion. Live overlay uses public tariff sheets."),
    ], size=12)

    s3 = prs.slides[2]
    fill_lines(shape_by_name(s3, "TextBox 8"), [
        ("Technology Used", ""),
        ("Data collection: ",
         "httpx + BeautifulSoup for static/public files; Playwright for JS pages; "
         "robots.txt honour + rate limits; access classifier (CAPTCHA/WAF detected, not solved)."),
        ("Statistical engine: ",
         "pandas + NumPy — Jevons relatives, Laspeyres aggregation, MAD cleaning, "
         "seasonal adjustment, rolling z-score surge flags."),
        ("Official references: ",
         "MoSPI eSankhyiki airfare CPI series; DGCA city-pair passenger tables as basket weights."),
        ("Frontend & backend: ",
         "React 18 + Vite + Recharts dashboard; FastAPI + SQLAlchemy + SQLite; "
         "NSO-style JSON + weekly/monthly index endpoints."),
        ("Workflow", ""),
        "Workflow: Sources → policy-aware adapters → clean/flag → index engine "
        "(Jevons → Laspeyres) → SQLite → FastAPI → dashboard.",
        ("Prototype demo (2 min): ",
         "Overview (daily index + band) → Lead-time premium curve → Sources (configured vs observed) "
         "→ Validation (engine recovers a known truth; real backtest vs MoSPI once real data is loaded)."),
    ], size=13)

    s4 = prs.slides[3]
    fill_lines(shape_by_name(s4, "TextBox 8"), [
        ("Feasibility", ""),
        ("Scalability: ",
         "Adapter pattern — new airline/OTA is one source class; index engine stays unchanged."),
        ("Accuracy: ",
         "Same two-tier CPI construction (Jevons elementary, Laspeyres upper level)."),
        ("Precedent: ",
         "US BLS and UK ONS already use scanner/web prices inside official CPI."),
        ("Data protection: ",
         "No PII — only publicly displayed fares and published official tables."),
        ("Viability: ",
         "SQLite prototype; Postgres + scheduled collectors in production. "
         "Automation replaces monthly field collection for this one volatile item."),
        ("Potential risks → strategies", ""),
        ("Portal / DOM change: ", "Selector + source registry; health event logged, index still publishes."),
        ("WAF / CAPTCHA / ToS: ",
         "Fail closed; classify BLOCKED/CAPTCHA_DETECTED; MoU under Collection of Statistics Act, 2008."),
        ("Incomplete day: ", "Weight renormalisation + coverage % published beside the index."),
        ("Last-seat / spoof listings: ", "MAD + plausibility bands; sold-out stored as missing, never ₹0."),
        ("Mixing synthetic with official: ",
         "Hard data_mode split (CONTROLLED / REAL_HISTORICAL / OFFICIAL / REAL_LIVE)."),
    ], size=12)

    s5 = prs.slides[4]
    fill_lines(shape_by_name(s5, "TextBox 8"), [
        ("Impact on MoSPI / NSO / RBI / DGCA", ""),
        ("Update frequency: ",
         "MoSPI CPI is a monthly series; airis computes daily, weekly and monthly APX."),
        ("Publication lag: ",
         "MoSPI CPI is typically released on the 12th of the following month; "
         "airis publishes the same day observations are accepted."),
        ("Role: ",
         "Augments the CPI transport/airfare item — does not replace the 358-item basket."),
        ("Benefits", ""),
        ("Consistent capture of a high-volatility item that monthly field collection smooths away."),
        ("Same-day surge flags for festival / ATF / capacity shocks (rolling z-score)."),
        ("Auditable quality: rejection reasons, coverage, source health — NSO-grade transparency."),
        ("Engine graded against a known truth; the real-data backtest against MoSPI monthly CPI runs as soon as real observations are loaded with provenance."),
        ("Published fare-sheet bands (e.g. Akasa Level-1 min/max) kept as reference data, never indexed as transaction prices."),
        ("Dashboard usable without training — index, lead-time, quality, methodology pages."),
    ], size=13)

    s6 = prs.slides[5]
    fill_lines(shape_by_name(s6, "TextBox 8"), [
        ("Research and references", ""),
        "MoSPI — CPI methodology and press-release calendar (monthly series; ~12th of next month).",
        "MoSPI eSankhyiki — airfare CPI reference series used as OFFICIAL layer in airis.",
        "DGCA — domestic city-pair passenger traffic for Laspeyres basket weights.",
        "ILO / CPI Manual — Jevons elementary aggregates; Laspeyres upper-level aggregation.",
        "US BLS / UK ONS — published use of scanner and web-collected prices in CPI.",
        "Collection of Statistics Act, 2008 — intended production data-sharing path with airlines/OTAs.",
        "Prototype video — [add link]    GitHub — [add repo URL]",
        "Note: CONTROLLED history is a methodology harness. REAL_LIVE is a separate overlay. "
        "Do not present synthetic quotes as MoSPI field prices.",
    ], size=13)

    for i in range(6):
        slide = prs.slides[i]
        oval = None
        for sh in slide.shapes:
            if sh.name.startswith("Oval") and sh.has_text_frame:
                oval = sh
                break
        if oval:
            fill_lines(oval, ["[Team Name]"], size=10)

    prs.save(OUT)
    shutil.copyfile(OUT, DOWNLOADS)
    print("wrote", OUT)
    print("copied", DOWNLOADS)


if __name__ == "__main__":
    main()
