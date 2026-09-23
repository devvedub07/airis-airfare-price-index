"""Build the SIH 2026 idea deck for airis on the official template.

    python docs/build_deck.py path/to/SIH2026.pptx docs/Alter_Tides_SIH26056_airis.pptx

Six slides (the template's limit, title included). Diagrams are native,
editable shapes. The two screenshots are docs/deck_assets/*.png, captured from
the running dashboard. Every number on a slide comes from the seeded prototype
run and is labelled simulated where it is.
"""

from __future__ import annotations

import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ASSETS = Path(__file__).resolve().parent / "deck_assets"

NAVY = RGBColor(0x1F, 0x3A, 0x6E)
BLUE = RGBColor(0x2F, 0x6F, 0xB5)
LBLUE = RGBColor(0xD9, 0xEA, 0xFB)
GREEN = RGBColor(0x2E, 0x8B, 0x57)
LGREEN = RGBColor(0xDF, 0xF2, 0xE6)
ORANGE = RGBColor(0xD9, 0x8A, 0x2B)
LORANGE = RGBColor(0xFB, 0xEB, 0xD2)
INK = RGBColor(0x1A, 0x1A, 0x1A)
GREY = RGBColor(0x5A, 0x64, 0x70)
LGREY = RGBColor(0xF1, 0xF3, 0xF5)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Arial"

TEAM = "Alter Tides"
TEAM_ID = "131899"
MEMBERS = [
    ("Dushyant Singh", "Team Leader"),
    ("Sanchari Dutta", ""),
    ("Rohan Prakash Shetty", ""),
    ("Sasmit Lalitkumar Bansod", ""),
    ("Tanay Makrand Deshpande", ""),
    ("Harsh Pradip Patil", ""),
]
GITHUB = "https://github.com/devvedub07/airis-airfare-price-index"
CPI_MANUAL = ("https://www.ilo.org/sites/default/files/wcmsp5/groups/public/@dgreports/"
              "@stat/documents/presentation/wcms_331153.pdf")
BPP = "https://www.aeaweb.org/articles?id=10.1257/jep.30.2.151"


# ---------------------------------------------------------------- helpers
def remove(shape):
    shape._element.getparent().remove(shape._element)


def by_name(slide, name):
    return next(s for s in slide.shapes if s.name == name)


def runs(p, parts, size, color=INK):
    """parts: str | (text, bold) | (text, bold, color) | (text, bold, color, url)"""
    for part in parts:
        if isinstance(part, str):
            part = (part, False)
        text, bold, *rest = part
        r = p.add_run()
        r.text = text
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.name = FONT
        r.font.color.rgb = rest[0] if rest else color
        if len(rest) > 1:
            r.hyperlink.address = rest[1]
            r.font.underline = True


def clear_tf(tf):
    for p in list(tf._txBody.findall("{http://schemas.openxmlformats.org/drawingml/2006/main}p")):
        tf._txBody.remove(p)


def text(slide, x, y, w, h, paras, size=11, color=INK, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, space=4, margin=0.05):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(margin)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    for i, parts in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space)
        runs(p, parts if isinstance(parts, list) else [parts], size, color)
    return tb


def box(slide, x, y, w, h, paras, fill, line=None, size=10, color=INK, shape=MSO_SHAPE.ROUNDED_RECTANGLE,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, radius=0.12, lw=1.0):
    sh = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = radius
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line
        sh.line.width = Pt(lw)
    sh.shadow.inherit = False
    tf = sh.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.08)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    for i, parts in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(1)
        runs(p, parts if isinstance(parts, list) else [parts], size, color)
    return sh


def arrow_down(slide, cx, y, w=0.26, h=0.14, color=GREY):
    a = slide.shapes.add_shape(MSO_SHAPE.DOWN_ARROW, Inches(cx - w / 2), Inches(y), Inches(w), Inches(h))
    a.fill.solid()
    a.fill.fore_color.rgb = color
    a.line.fill.background()
    return a


def arrow_right(slide, x, cy, w=0.24, h=0.22, color=GREY):
    a = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(cy - h / 2), Inches(w), Inches(h))
    a.fill.solid()
    a.fill.fore_color.rgb = color
    a.line.fill.background()
    return a


def header(slide, x, y, w, label, h=0.36):
    return box(slide, x, y, w, h, [[(label, True, NAVY)]], fill=RGBColor(0xFD, 0xF8, 0xEE),
               line=INK, size=13, radius=0.08, lw=1.5)


def set_title(slide, s):
    ph = by_name(slide, "Title 1")
    tf = ph.text_frame
    clear_tf(tf)
    p = tf.add_paragraph()
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = s
    r.font.size = Pt(28)
    r.font.bold = True
    r.font.name = "Times New Roman"
    r.font.color.rgb = INK


def brand(slide):
    """Team name in the oval, footer text as the winners' decks have it."""
    for sh in slide.shapes:
        if sh.name.startswith("Oval") and sh.has_text_frame:
            clear_tf(sh.text_frame)
            p = sh.text_frame.add_paragraph()
            p.alignment = PP_ALIGN.CENTER
            runs(p, [(TEAM, True, INK)], 10)
        if sh.name.startswith("Footer Placeholder") and sh.has_text_frame:
            clear_tf(sh.text_frame)
            p = sh.text_frame.add_paragraph()
            p.alignment = PP_ALIGN.CENTER
            r = p.add_run()
            r.text = "@SIH Idea submission"
            r.font.size = Pt(10)
            r.font.color.rgb = WHITE


def table(slide, x, y, w, col_w, rows, header_row, size=10, row_h=0.5, head_fill=BLUE):
    shape = slide.shapes.add_table(len(rows) + 1, len(col_w), Inches(x), Inches(y), Inches(w),
                                   Inches(row_h * (len(rows) + 1)))
    tbl = shape.table
    for i, cw in enumerate(col_w):
        tbl.columns[i].width = Inches(cw)
    tbl.rows[0].height = Inches(0.36)
    for r in range(1, len(rows) + 1):
        tbl.rows[r].height = Inches(row_h)

    def fill_cell(cell, parts, fill, bold=False, color=INK, sz=size, align=PP_ALIGN.LEFT):
        cell.fill.solid()
        cell.fill.fore_color.rgb = fill
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = cell.margin_right = Inches(0.07)
        cell.margin_top = cell.margin_bottom = Inches(0.03)
        tf = cell.text_frame
        tf.word_wrap = True
        clear_tf(tf)
        p = tf.add_paragraph()
        p.alignment = align
        runs(p, parts if isinstance(parts, list) else [(parts, bold, color)], sz, color)

    for c, label in enumerate(header_row):
        fill_cell(tbl.cell(0, c), [(label, True, WHITE)], head_fill, sz=size + 1, align=PP_ALIGN.CENTER)
    for r, row in enumerate(rows, start=1):
        for c, val in enumerate(row):
            fill_cell(tbl.cell(r, c), val, LGREY if r % 2 else WHITE)
    return shape


def picture(slide, path, x, y, w):
    pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w))
    pic.line.color.rgb = RGBColor(0xBF, 0xC5, 0xCC)
    pic.line.width = Pt(1)
    return pic, pic.height / 914400


def b(t, color=INK):
    return (t, True, color)


# ---------------------------------------------------------------- slides
def slide1(s):
    t = by_name(s, "Title 7")
    t.left, t.top, t.width, t.height = Inches(0.3), Inches(0.15), Inches(10.2), Inches(0.9)
    clear_tf(t.text_frame)
    p0 = t.text_frame.add_paragraph()
    p0.alignment = PP_ALIGN.CENTER
    r0 = p0.add_run()
    r0.text = "SMART INDIA HACKATHON 2026"
    r0.font.size = Pt(34)
    r0.font.bold = True
    r0.font.name = "Times New Roman"
    r0.font.color.rgb = NAVY
    sub = by_name(s, "Subtitle 3")
    sub.left, sub.top, sub.width, sub.height = Inches(0.4), Inches(1.0), Inches(9.6), Inches(0.6)
    clear_tf(sub.text_frame)
    p = sub.text_frame.add_paragraph()
    p.alignment = PP_ALIGN.LEFT
    runs(p, [("airis", True, ORANGE), ("  ·  Real-time Airfare Price Index for India", True, NAVY)], 22)

    tb = by_name(s, "TextBox 9")
    tb.left, tb.top, tb.width, tb.height = Inches(0.4), Inches(1.75), Inches(6.6), Inches(3.0)
    tf = tb.text_frame
    tf.word_wrap = True
    clear_tf(tf)
    items = [
        ("Problem Statement ID – ", "SIH26056"),
        ("Problem Statement Title – ",
         "Development of a Real-time Airfare Price Index for India through Automated Web "
         "Scraping of Airline and OTA Portals for Augmentation of CPI"),
        ("Theme – ", "Travel & Tourism"),
        ("PS Category – ", "Software"),
        ("Team ID – ", TEAM_ID),
        ("Team Name – ", TEAM),
    ]
    for label, val in items:
        p = tf.add_paragraph()
        p.space_after = Pt(5)
        runs(p, [(label, True), (val, False)], 13)

    rows = [[[(MEMBERS[i][0], MEMBERS[i][1] != "", INK)] + ([(" (Team Leader)", False, GREY)] if MEMBERS[i][1] else []),
             [(MEMBERS[i + 1][0], False, INK)]] for i in (0, 2, 4)]
    tbl = table(s, 0.4, 4.8, 6.6, [3.3, 3.3], rows, ["Team Members", ""], size=12, row_h=0.5,
                head_fill=NAVY)
    tbl.table.cell(0, 0).merge(tbl.table.cell(0, 1))
    # right-hand rows carry the second column
    for r, i in enumerate((1, 3, 5), start=1):
        pass
    # correct the second column: members 2,4,6 (index 1,3,5)
    for r, i in enumerate((1, 3, 5), start=1):
        cell = tbl.table.cell(r, 1)
        clear_tf(cell.text_frame)
        p = cell.text_frame.add_paragraph()
        runs(p, [(MEMBERS[i][0], False, INK)], 12)


def slide2(s):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "airis — Real-time Airfare Price Index")
    header(s, 0.45, 1.25, 2.3, "WORKFLOW")
    steps = [
        (LBLUE, BLUE, "Sources", "Airline pages · partner feeds · DGCA + MoSPI reference"),
        (LGREEN, GREEN, "Policy-aware collectors", "robots.txt · rate limits · block detection"),
        (LGREEN, GREEN, "Clean & flag", "price band · dedupe · MAD outliers · reasons kept"),
        (LGREEN, GREEN, "Tier 1 — Jevons", "route × window × source, each vs its own base"),
        (LGREEN, GREEN, "Tier 2 — Laspeyres", "route weights from DGCA — or the PSD basket file"),
        (LGREEN, GREEN, "Index + 95% band + nowcast", "daily · weekly · monthly · CPI contribution"),
        (LBLUE, BLUE, "API (/api/v1) + dashboard", "for NSO · RBI · analysts · CSV/JSON export"),
    ]
    y, bh, gap = 1.78, 0.53, 0.15
    for i, (fill, line, title, sub) in enumerate(steps):
        box(s, 0.6, y, 5.3, bh, [[b(title, NAVY)], [(sub, False, GREY)]], fill=fill, line=line, size=10.5)
        if i < len(steps) - 1:
            arrow_down(s, 3.25, y + bh + 0.005, h=gap - 0.01)
        y += bh + gap
    box(s, 0.6, 6.5, 0.22, 0.2, [], fill=LGREEN, line=GREEN, radius=0.2)
    text(s, 0.9, 6.46, 4.5, 0.3, [["automated step   (blue = input / output)"]], size=9, color=GREY)

    header(s, 6.35, 1.25, 3.2, "PROPOSED SOLUTION")
    sol = [
        [b("1  Price surface, not a price: "), "16 DGCA-weighted routes × 5 booking windows (T+1 … T+45)"],
        [b("2  Clean & flag: "), "sold-out ≠ ₹0; every rejected fare keeps its reason"],
        [b("3  CPI-style two-tier index: "), "Jevons per item, Laspeyres across routes"],
        [b("4  Uncertainty on every point: "), "95% sampling band on the daily series"],
        [b("5  Fail-closed collection: "), "robots.txt honoured; blocks detected, never bypassed"],
        [b("6  Open API & dashboard: "), "/api/v1 for NSO / RBI, with CSV / JSON export"],
    ]
    text(s, 6.35, 1.75, 6.6, 2.75, sol, size=12.5, space=9)

    inn = slide_box = box(s, 6.35, 4.45, 6.6, 2.3, [], fill=RGBColor(0xC9, 0xE1, 0xFA), line=INK,
                          radius=0.07, lw=1.5, anchor=MSO_ANCHOR.TOP)
    text(s, 6.45, 4.5, 6.4, 0.3, [[b("Innovativeness", NAVY)]], size=14, align=PP_ALIGN.CENTER)
    pts = [
        [b("Matched design: "), "a source dropping out barely moves the index (−0.05 pts, vs −0.71 for a plain average)"],
        [b("Validated against a known truth: "), "RMSE 0.54 pts on a base of 100 (simulated data)"],
        [b("Lead-time premium curve: "), "T+1 fares ≈ 2× T+30 (simulated) — a surface, not one price"],
        [b("Honest data labels: "), "simulated, real, live and official series are never mixed"],
    ]
    text(s, 6.5, 4.88, 6.35, 1.85, [[("•  ", True)] + p for p in pts], size=11.5, space=5)


def slide3(s):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "TECHNICAL APPROACH")
    header(s, 0.45, 1.25, 3.3, "TECHNOLOGY USED")
    stack = [
        ("Collection", "Python · Playwright · httpx"),
        ("Processing", "pandas · NumPy — geometric means, Jevons, Laspeyres"),
        ("Backend", "FastAPI · SQLAlchemy · SQLite (Postgres for production)"),
        ("Frontend", "React 18 · Vite · Recharts"),
        ("Ops & quality", "GitHub Actions (daily collection, CI) · pytest · vitest"),
    ]
    y = 1.75
    for label, val in stack:
        box(s, 0.45, y, 1.35, 0.5, [[b(label, WHITE)]], fill=BLUE, size=10, radius=0.15)
        box(s, 1.85, y, 3.55, 0.5, [[(val, False, INK)]], fill=LGREY, size=10, radius=0.1, align=PP_ALIGN.LEFT)
        y += 0.58
    header(s, 0.45, 4.75, 3.6, "IMPLEMENTATION APPROACH")
    steps = [
        [b("1  Sample: "), "80 route × window cells a day, rotating panel"],
        [b("2  Collect: "), "policy-aware adapters; every observation logged"],
        [b("3  Compute: "), "clean → index → publish with uncertainty"],
        [b("4  Prove: "), "recover a known truth; real data via provenance-checked import"],
    ]
    text(s, 0.45, 5.2, 5.2, 1.6, steps, size=11, space=5)

    header(s, 5.95, 1.25, 4.0, "PROGRAM ARCHITECTURE")
    # inputs
    ins = [("Airline pages", LBLUE), ("Partner feeds (planned)", LBLUE), ("PSD basket", LBLUE), ("DGCA · MoSPI", LBLUE)]
    x0, wI = 5.95, 1.63
    for i, (lab, fill) in enumerate(ins):
        box(s, x0 + i * (wI + 0.1), 1.8, wI, 0.5, [[b(lab, NAVY)]], fill=fill, line=BLUE, size=10)
        arrow_down(s, x0 + i * (wI + 0.1) + wI / 2, 2.33, h=0.16)
    text(s, 5.95, 2.5, 7.0, 0.25, [[("Partner feeds: licensed data-sharing under the Collection of Statistics Act, 2008",
                                      False, GREY)]], size=8.5)
    # pipeline
    pipe = ["Collectors", "Cleaning", "Index engine", "SQLite"]
    sub = ["daily job · robots · block detection", "band · dedupe · MAD", "Jevons → Laspeyres + SE", "quotes · index · audit"]
    wP, gP = 1.5, 0.33
    for i, (lab, sb) in enumerate(zip(pipe, sub)):
        x = 5.95 + i * (wP + gP)
        box(s, x, 2.85, wP, 0.95, [[b(lab, NAVY)], [(sb, False, GREY)]], fill=LGREEN, line=GREEN, size=10)
        if i < 3:
            arrow_right(s, x + wP + 0.04, 3.33, w=gP - 0.08)
    # things that feed / grade the pipeline sit below it and point UP into it
    def arrow_up(cx, y, h=0.2, color=ORANGE):
        a_ = s_.shapes.add_shape(MSO_SHAPE.UP_ARROW, Inches(cx - 0.13), Inches(y), Inches(0.26), Inches(h))
        a_.fill.solid(); a_.fill.fore_color.rgb = color; a_.line.fill.background()
    s_ = s
    box(s, 5.95, 4.05, 3.3, 0.62, [[b("Real data enters only via ingest", NAVY)], [("provenance required · synthetic: false", False, GREY)]],
        fill=LORANGE, line=ORANGE, size=9.5)
    arrow_up(7.6, 3.83)
    box(s, 5.95 + 2 * (wP + gP), 4.05, wP, 0.62, [[b("Validation harness", NAVY)], [("truth vs recovered", False, GREY)]],
        fill=LORANGE, line=ORANGE, size=9.5)
    arrow_up(5.95 + 2 * (wP + gP) + wP / 2, 3.83)
    # outputs: SQLite feeds a bus that serves three consumers
    sx = 5.95 + 3 * (wP + gP) + wP / 2
    bus = lambda x, y, w, h: box(s, x, y, w, h, [], fill=GREY, shape=MSO_SHAPE.RECTANGLE)
    bus(sx - 0.01, 3.83, 0.02, 1.1)
    outs = [("REST API  /api/v1", "API-key auth"), ("Dashboard", "8 pages · 95% band"),
            ("CSV / JSON export", "for NSO analysts")]
    wO = 2.2
    centers = []
    for i, (lab, sb) in enumerate(outs):
        x = 5.95 + i * (wO + 0.2)
        centers.append(x + wO / 2)
        box(s, x, 5.25, wO, 0.7, [[b(lab, NAVY)], [(sb, False, GREY)]], fill=LBLUE, line=BLUE, size=10)
    bus(centers[0], 4.92, sx - centers[0], 0.02)
    for cx in centers:
        arrow_down(s, cx, 4.94, h=0.28)
    text(s, 5.95, 6.2, 7.0, 0.5, [[b("Tested: "), "96 backend + 4 frontend automated tests, run on every push"]],
         size=10, color=GREY)


def slide4(s):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "FEASIBILITY AND VIABILITY")
    rows = [
        [[b("Portal / page change")], "One adapter per source; failure logged, the index still publishes"],
        [[b("WAF · CAPTCHA · terms")], "Fail closed — detected, never bypassed. Production route: data-sharing under the Collection of Statistics Act, 2008"],
        [[b("A source drops out")], "Matched design + weights renormalised; coverage % published (−0.05 pts in stress test)"],
        [[b("Spoof / last-seat fares")], "Plausibility band + MAD outlier filter; sold-out kept as missing, never ₹0"],
        [[b("Simulated mistaken for real")], "Four labelled data modes; real data only via provenance-checked import"],
    ]
    table(s, 0.45, 1.25, 6.9, [1.9, 5.0], rows, ["Potential risks", "Strategies"], size=10.5, row_h=0.62)
    feas = box(s, 0.45, 4.85, 3.45, 1.95, [], fill=LBLUE, line=None, radius=0.06, anchor=MSO_ANCHOR.TOP)
    text(s, 0.5, 4.88, 3.35, 0.3, [[b("Feasibility", NAVY)]], size=12, align=PP_ALIGN.CENTER)
    text(s, 0.5, 5.2, 3.35, 1.6, [
        [("•  ", True), "Working prototype, 100 automated tests passing"],
        [("•  ", True), "Standard CPI method (ILO manual): Jevons + Laspeyres"],
        [("•  ", True), "No personal data — public prices and published tables only"],
    ], size=10.5, space=4)
    box(s, 4.0, 4.85, 3.45, 1.95, [], fill=LBLUE, line=None, radius=0.06, anchor=MSO_ANCHOR.TOP)
    text(s, 4.05, 4.88, 3.35, 0.3, [[b("Viability", NAVY)]], size=12, align=PP_ALIGN.CENTER)
    text(s, 4.05, 5.2, 3.35, 1.6, [
        [("•  ", True), "Daily job on GitHub Actions; SQLite → Postgres to scale"],
        [("•  ", True), "A new airline or OTA is one adapter class"],
        [("•  ", True), "Licensed feeds plug into the ingest path already built"],
    ], size=10.5, space=4)
    pic, ph = picture(s, ASSETS / "validation_composite.png", 7.55, 1.3, 5.45)
    text(s, 7.55, 1.3 + ph + 0.05, 5.45, 0.5,
         [[b("Engine validation: "), "recovers a known truth (RMSE 0.54 pts) and survives a source outage. Simulated data."]],
         size=9.5, color=GREY)


def slide5(s):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "IMPACT AND BENEFITS")
    tiles = [("~30×", "more frequent than a monthly series"),
             ("80", "price cells sampled every day\n(16 routes × 5 windows)"),
             ("± 0.9 pts", "95% band on the latest reading (simulated)")]
    for i, (big, small) in enumerate(tiles):
        x = 0.45 + i * 2.6
        box(s, x, 1.3, 2.45, 1.2, [[(big, True, NAVY)]] + [[(ln, False, GREY)] for ln in small.split("\n")],
            fill=LBLUE, line=None, size=10, radius=0.08)
        # enlarge the big number
        for r in s.shapes[-1].text_frame.paragraphs[0].runs:
            r.font.size = Pt(26)
    rows = [
        [[b("MoSPI / NSO")], "A daily companion to the monthly CPI airfare item, with its contribution to headline CPI"],
        [[b("RBI & economists")], "Earlier read on a volatile transport cost: nowcast and surge alerts"],
        [[b("DGCA & analysts")], "Route-level fare surface and the price of booking early vs late"],
        [[b("The public")], "A transparent statistic: every rejected fare keeps its reason"],
    ]
    table(s, 0.45, 2.75, 7.7, [1.9, 5.8], rows, ["Who benefits", "How"], size=11, row_h=0.52)
    box(s, 0.45, 5.4, 3.75, 1.3, [], fill=LGREEN, line=None, radius=0.07, anchor=MSO_ANCHOR.TOP)
    text(s, 0.5, 5.43, 3.65, 0.3, [[b("Social", GREEN)]], size=12, align=PP_ALIGN.CENTER)
    text(s, 0.5, 5.78, 3.65, 0.9, [[("•  ", True), "Public, explainable inflation evidence"],
                                   [("•  ", True), "Fewer surprises for travellers and policymakers"]], size=11, space=3)
    box(s, 4.4, 5.4, 3.75, 1.3, [], fill=LORANGE, line=None, radius=0.07, anchor=MSO_ANCHOR.TOP)
    text(s, 4.45, 5.43, 3.65, 0.3, [[b("Economic", ORANGE)]], size=12, align=PP_ALIGN.CENTER)
    text(s, 4.45, 5.78, 3.65, 0.9, [[("•  ", True), "Early warning of fare shocks"],
                                    [("•  ", True), "Automation for one volatile CPI item"]], size=11, space=3)
    pic, ph = picture(s, ASSETS / "overview_hero.png", 8.5, 1.3, 4.5)
    text(s, 8.5, 1.3 + ph + 0.05, 4.5, 0.45,
         [[b("Prototype: "), "national index with 95% band, 7-day average and export. Simulated data."]],
         size=9.5, color=GREY)


def slide6(s):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "RESEARCH AND REFERENCES")
    header(s, 0.45, 1.3, 3.6, "DATA & DOCUMENTATION")
    text(s, 0.45, 1.85, 5.9, 2.7, [
        [("•  ", True), "DGCA — monthly domestic city-pair passenger traffic (basket weights)"],
        [("•  ", True), "MoSPI eSankhyiki — CPI airfare series (item 07.3.3.1.2.01)"],
        [("•  ", True), "Collection of Statistics Act, 2008 — data-sharing route"],
        [("•  ", True), "robots.txt standard, RFC 9309 — collection etiquette"],
        [("•  ", True), "FastAPI · pandas · Playwright · Recharts documentation"],
    ], size=12.5, space=8)
    header(s, 6.75, 1.3, 3.2, "RESEARCH PAPERS")
    text(s, 6.75, 1.85, 6.2, 3.0, [
        [("•  ", True), b("ILO et al. (2004), "), "Consumer Price Index Manual: Theory and Practice — Jevons at the elementary level, Laspeyres-type above. ",
         ("Link", True, BLUE, CPI_MANUAL)],
        [("•  ", True), b("Cavallo & Rigobon (2016), "), "The Billion Prices Project, J. Economic Perspectives 30(2), 151–178 — daily indexes from online prices. ",
         ("Link", True, BLUE, BPP)],
        [("•  ", True), b("Holt (1957; repr. 2004), "), "Forecasting seasonals and trends by exponentially weighted moving averages, Int. J. Forecasting 20(1) — the nowcast."],
    ], size=11.5, space=8)
    btns = [("Prototype Video", RGBColor(0xE5, 0x3B, 0x3B), WHITE, None),
            ("GitHub", RGBColor(0x6B, 0x7B, 0x86), WHITE, GITHUB),
            ("Methodology — docs/methodology.md", RGBColor(0x2F, 0x6F, 0xB5), WHITE, GITHUB + "/blob/main/docs/methodology.md")]
    for i, (lab, fill, col, url) in enumerate(btns):
        sh = box(s, 3.0, 4.45 + i * 0.7, 7.3, 0.54, [[(lab, True, col)]],
                 fill=fill, line=INK, size=16, radius=0.5, lw=1.5)
        if url:
            sh.click_action.hyperlink.address = url


def main(template: str, out: str):
    prs = Presentation(template)
    slides = list(prs.slides)
    # slide 7 is the template's instruction page: it is not part of the submission
    sldIdLst = prs.slides._sldIdLst
    last = sldIdLst[6]
    prs.part.drop_rel(last.rId)
    sldIdLst.remove(last)
    for fn, sl in zip((slide1, slide2, slide3, slide4, slide5, slide6), slides[:6]):
        fn(sl)
        brand(sl)
    prs.save(out)
    print("wrote", out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
