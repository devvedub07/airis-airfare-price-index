"""Build the SIH 2026 idea deck for AIRIS on the official template.

    python docs/build_deck.py path/to/SIH2026.pptx docs/Alter_Tides_SIH26056_AIRIS.pptx

Rules this deck follows (template + reviewer notes):
  * 6 slides including the title; the template's instruction slide is removed.
  * Each slide keeps the template's pointers as its section headings.
  * Proposed solution tells the story; technical detail lives on slide 3.
  * Viability says plainly how AIRIS replaces today's manual collection.
  * Impact separates what the prototype MEASURED from what the national system TARGETS.
  * No em or en dashes anywhere (checked at the end of the build).
Every number is sourced: the MoSPI press calendar, the SIH26056 problem
statement, DGCA / MoSPI data in data/reference, or data/validation/recovery.json
from the seeded prototype run (labelled simulated).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "deck_assets"

NAVY = RGBColor(0x1F, 0x3A, 0x6E)
BLUE = RGBColor(0x2F, 0x6F, 0xB5)
INK = RGBColor(0x1A, 0x1A, 0x1A)
GREY = RGBColor(0x55, 0x5F, 0x6B)
LINE = RGBColor(0x33, 0x33, 0x33)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
EDGE = RGBColor(0xB8, 0xC6, 0xD8)
F_IO = RGBColor(0xD6, 0xE6, 0xFA)      # input / output
F_PROC = RGBColor(0xD8, 0xF0, 0xDF)    # process
F_DEC = RGBColor(0xFC, 0xE6, 0xB0)     # decision
F_REJ = RGBColor(0xFA, 0xD4, 0xE2)     # rejected path
F_STORE = RGBColor(0xE2, 0xE2, 0xE2)   # storage
F_NOTE = RGBColor(0xFF, 0xF1, 0x9C)    # annotation
F_SOFT = RGBColor(0xF3, 0xF6, 0xFA)
NOTE_EDGE = RGBColor(0x9A, 0x86, 0x10)
GREEN = RGBColor(0x2E, 0x7D, 0x4F)
ORANGE = RGBColor(0xC7, 0x6E, 0x12)
RED = RGBColor(0xB4, 0x3A, 0x2E)
FONT = "Arial"

TEAM, TEAM_ID = "Alter Tides", "131899"
MEMBERS = ["Dushyant Singh", "Sanchari Dutta", "Rohan Prakash Shetty",
           "Sasmit Lalitkumar Bansod", "Tanay Makrand Deshpande", "Harsh Pradip Patil"]
PS_TITLE = ("Development of a Real-time Airfare Price Index for India through Automated Web "
            "Scraping of Airline and Online Travel Aggregator Portals for Augmentation of the "
            "Consumer Price Index (CPI)")
GITHUB = "https://github.com/devvedub07/airis-airfare-price-index"
CPI_MANUAL = ("https://www.ilo.org/sites/default/files/wcmsp5/groups/public/@dgreports/"
              "@stat/documents/presentation/wcms_331153.pdf")
BPP = "https://www.aeaweb.org/articles?id=10.1257/jep.30.2.151"
MOSPI_PR = "https://www.mospi.gov.in/uploads/PressRelease/CPI%20Press%20Release%20of%20April%202026.pdf"
DGCA_205 = ("https://www.businesstoday.in/india/story/why-airlines-have-increased-fares-by-20-5-in-june-"
            "545476-2026-07-27")


def num(x):
    """0.001 -> '0.00'; -0.647 -> '−0.65' (true minus sign, not a dash)."""
    if abs(x) < 0.005:
        return "0.00"
    return f"{'+' if x > 0 else '\u2212'}{abs(x):.2f}"


def measured():
    """Numbers measured on the seeded prototype (simulated data, known truth)."""
    r = json.loads((ROOT.parent / "data" / "validation" / "recovery.json").read_text())
    m, st = r["matched"], r["outage_stress"]
    return {"rmse": m["rmse"], "corr": m["correlation"], "days": m["n_days"],
            "cover": m["ci95_coverage_pct"],
            "shift_airis": st["matched"]["outage_shift"], "shift_plain": st["pooled"]["outage_shift"]}


# ------------------------------------------------------------------ primitives
def by_name(slide, name):
    return next(s for s in slide.shapes if s.name == name)


def remove(shape):
    shape._element.getparent().remove(shape._element)


def clear_tf(tf):
    for p in list(tf._txBody.findall(qn("a:p"))):
        tf._txBody.remove(p)


def runs(p, parts, size, color=INK):
    """parts: str | (text, bold) | (text, bold, color) | (text, bold, color, url)"""
    for part in parts:
        if isinstance(part, str):
            part = (part, False)
        t, bold, *rest = part
        r = p.add_run()
        r.text = t
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.name = FONT
        r.font.color.rgb = rest[0] if rest and rest[0] is not None else color
        if len(rest) > 1 and rest[1]:
            r.hyperlink.address = rest[1]


def text(slide, x, y, w, h, paras, size=11, color=INK, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, space=3, bullet=False):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.04)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    for i, parts in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space)
        parts = parts if isinstance(parts, list) else [parts]
        if bullet:
            parts = [("•  ", True, NAVY)] + parts
        runs(p, parts, size, color)
    return tb


def shape(slide, kind, x, y, w, h, fill, line=LINE, lw=1.0, radius=None, dash=False):
    sh = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    if radius is not None and kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = radius
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line
        sh.line.width = Pt(lw)
        if dash:
            sh.line.dash_style = 4
    sh.shadow.inherit = False
    return sh


def label(sh, paras, size=10, color=INK, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margin=0.05):
    tf = sh.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(margin)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    clear_tf(tf)
    for parts in paras:
        p = tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(0)
        runs(p, parts if isinstance(parts, list) else [parts], size, color)
    return sh


def box(slide, x, y, w, h, paras, fill, size=10, line=LINE, kind=MSO_SHAPE.ROUNDED_RECTANGLE,
        radius=0.12, lw=1.0, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, color=INK, dash=False, margin=0.05):
    sh = shape(slide, kind, x, y, w, h, fill, line, lw, radius, dash)
    return label(sh, paras, size, color, align, anchor, margin)


def arrow(slide, x1, y1, x2, y2, color=LINE, w=1.5, head=True, dash=False):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(w)
    if dash:
        c.line.dash_style = 4
    if head:
        ln = c.line._get_or_add_ln()
        ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))
    return c


def heading(slide, x, y, w, t, h=0.34, size=12):
    """The template's pointer, as a section heading."""
    return box(slide, x, y, w, h, [[(t, True, NAVY)]], fill=RGBColor(0xFD, 0xF8, 0xEE),
               size=size, radius=0.18, lw=1.25)


def table(slide, x, y, col_w, rows, header, size=9.5, row_h=0.3, head_fill=NAVY, first_bold=True):
    n_r, n_c = len(rows) + 1, len(col_w)
    gt = slide.shapes.add_table(n_r, n_c, Inches(x), Inches(y), Inches(sum(col_w)), Inches(row_h * n_r))
    t = gt.table
    for i, cw in enumerate(col_w):
        t.columns[i].width = Inches(cw)
    for r in range(n_r):
        t.rows[r].height = Inches(row_h)

    def cell(c, parts, fill, sz, color=INK, align=PP_ALIGN.LEFT):
        c.fill.solid()
        c.fill.fore_color.rgb = fill
        c.vertical_anchor = MSO_ANCHOR.MIDDLE
        c.margin_left = c.margin_right = Inches(0.06)
        c.margin_top = c.margin_bottom = Inches(0.02)
        clear_tf(c.text_frame)
        p = c.text_frame.add_paragraph()
        p.alignment = align
        runs(p, parts, sz, color)

    for ci, hname in enumerate(header):
        cell(t.cell(0, ci), [(hname, True, WHITE)], head_fill, size + 0.5)
    for ri, row in enumerate(rows, start=1):
        for ci, val in enumerate(row):
            if isinstance(val, str):
                val = [(val, first_bold and ci == 0, None)]
            cell(t.cell(ri, ci), val, F_SOFT if ri % 2 else WHITE, size)
    return gt


def set_title(slide, t, size=28):
    ph = by_name(slide, "Title 1")
    clear_tf(ph.text_frame)
    p = ph.text_frame.add_paragraph()
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = t
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.name = "Times New Roman"
    r.font.color.rgb = INK


def brand(slide):
    for sh in slide.shapes:
        # only the template's team-name oval (top-left), not ovals in our diagrams
        if (sh.name.startswith("Oval") and sh.has_text_frame
                and sh.top < Inches(0.6) and sh.left < Inches(1.0)):
            label(sh, [[(TEAM, True, INK)]], size=10)
        if sh.name.startswith("Footer Placeholder") and sh.has_text_frame:
            label(sh, [[("@SIH Idea submission", False, WHITE)]], size=10)


def big_first_run(sh, size):
    sh.text_frame.paragraphs[0].runs[0].font.size = Pt(size)


# ------------------------------------------------------------------ slide 1
def slide1(s):
    t = by_name(s, "Title 7")
    t.left, t.top, t.width, t.height = Inches(0.3), Inches(0.15), Inches(10.2), Inches(0.85)
    label(t, [[("SMART INDIA HACKATHON 2026", True, NAVY)]], size=34)
    t.text_frame.paragraphs[0].runs[0].font.name = "Times New Roman"
    sub = by_name(s, "Subtitle 3")
    sub.left, sub.top, sub.width, sub.height = Inches(0.4), Inches(1.0), Inches(9.8), Inches(0.62)
    label(sub, [[("AIRIS", True, ORANGE), (": India's daily Airfare Price Index (APIx)", True, NAVY)]],
          size=22, align=PP_ALIGN.LEFT)

    tb = by_name(s, "TextBox 9")
    tb.left, tb.top, tb.width, tb.height = Inches(0.4), Inches(1.72), Inches(6.9), Inches(3.0)
    tf = tb.text_frame
    tf.word_wrap = True
    clear_tf(tf)
    for lab, val in [("Problem Statement ID - ", "SIH26056"),
                     ("Problem Statement Title - ", PS_TITLE),
                     ("Theme - ", "Smart Automation"),
                     ("PS Category - ", "Software"),
                     ("Team ID - ", TEAM_ID),
                     ("Team Name - ", TEAM)]:
        p = tf.add_paragraph()
        p.space_after = Pt(5)
        runs(p, [(lab, True), (val, False)], 12.5)

    rows = [[[(MEMBERS[0], True, None), (" (Team Leader)", False, GREY)], [(MEMBERS[1], False, None)]],
            [MEMBERS[2], MEMBERS[3]], [MEMBERS[4], MEMBERS[5]]]
    gt = table(s, 0.4, 4.95, [3.45, 3.45], rows, ["Team Members", ""], size=11.5, row_h=0.42, first_bold=False)
    gt.table.cell(0, 0).merge(gt.table.cell(0, 1))
    c = gt.table.cell(0, 0)
    clear_tf(c.text_frame)
    p = c.text_frame.add_paragraph()
    p.alignment = PP_ALIGN.CENTER
    runs(p, [("Team Members", True, WHITE)], 12.5)


# ------------------------------------------------------------------ slide 2
def workflow(s, x0, y0):
    """The team's 'How AIRIS turns a fare into an index' flow, in plain words.
    Three rows, snaking: left to right, right to left, left to right."""
    W, H, G = 1.78, 0.62, 0.36
    col = [x0 + i * (W + G) for i in range(6)]
    r1, r2, r3 = y0, y0 + 1.18, y0 + 2.36

    def node(c, y, title, sub, fill, kind=MSO_SHAPE.ROUNDED_RECTANGLE, w=W, h=H):
        return box(s, col[c] + (W - w) / 2, y, w, h, [[(title, True)], [(sub, False, GREY)]],
                   fill, size=9.5, kind=kind, radius=0.15)

    def mid(c):
        return col[c] + W / 2

    # row 1, left to right
    node(0, r1, "Every morning", "scheduled daily run", F_IO, MSO_SHAPE.OVAL)
    node(1, r1, "Fare sources", "airline sites · DGCA · MoSPI", F_IO, MSO_SHAPE.PARALLELOGRAM)
    box(s, col[2] - 0.05, r1 - 0.13, W + 0.1, H + 0.26, [[("Allowed?", True)], [("robots.txt, terms", False, GREY)]],
        F_DEC, size=8.5, kind=MSO_SHAPE.DIAMOND)
    node(3, r1, "Collect politely", "16 routes × 5 booking horizons", F_PROC)
    arrow(s, col[0] + W, r1 + H / 2, col[1] + 0.08, r1 + H / 2)
    arrow(s, col[1] + W - 0.08, r1 + H / 2, col[2] - 0.05, r1 + H / 2)
    arrow(s, col[2] + W + 0.05, r1 + H / 2, col[3], r1 + H / 2)
    text(s, col[2] + W + 0.08, r1 + 0.02, 0.4, 0.2, [[("yes", True, GREEN)]], size=8.5)
    box(s, col[2] + 0.24, r1 + H + 0.22, W - 0.48, 0.3, [[("Skip site, log it", True)]], F_REJ, size=8.5, radius=0.2)
    arrow(s, mid(2), r1 + H + 0.13, mid(2), r1 + H + 0.22, color=RED)
    text(s, mid(2) + 0.1, r1 + H + 0.06, 0.3, 0.2, [[("no", True, RED)]], size=8.5)

    # row 2, right to left
    arrow(s, mid(3), r1 + H, mid(3), r2)
    node(3, r2, "Clean & check", "glitches · sold-out · duplicates", F_PROC)
    box(s, col[2] - 0.05, r2 - 0.13, W + 0.1, H + 0.26, [[("Usable?", True)], [("7 checks", False, GREY)]],
        F_DEC, size=8.5, kind=MSO_SHAPE.DIAMOND)
    node(1, r2, "Group like with like", "same route · horizon · day", F_PROC)
    node(0, r2, "Compare with own past", "each fare vs its base price", F_PROC)
    arrow(s, col[3], r2 + H / 2, col[2] + W + 0.05, r2 + H / 2)
    arrow(s, col[2] - 0.05, r2 + H / 2, col[1] + W, r2 + H / 2)
    arrow(s, col[1], r2 + H / 2, col[0] + W, r2 + H / 2)
    text(s, col[1] + W + 0.02, r2 + 0.03, 0.4, 0.2, [[("yes", True, GREEN)]], size=8.5)
    box(s, col[2] + 0.2, r2 + H + 0.22, W - 0.4, 0.34, [[("Kept, with the reason", True)]], F_REJ, size=8.5,
        kind=MSO_SHAPE.FLOWCHART_MAGNETIC_DISK)
    arrow(s, mid(2), r2 + H + 0.13, mid(2), r2 + H + 0.22, color=RED)
    text(s, mid(2) + 0.1, r2 + H + 0.06, 0.3, 0.2, [[("no", True, RED)]], size=8.5)

    # row 3, left to right
    arrow(s, mid(0), r2 + H, mid(0), r3)
    node(0, r3, "Combine horizons", "T+1 to T+45, per route", F_PROC)
    node(1, r3, "Weight by travellers", "DGCA or PSD route weights", F_PROC)
    node(2, r3, "Trend, alerts, margin", "MoM · YoY · 95% band", F_PROC)
    node(3, r3, "Index history", "national · route · horizon", F_STORE, MSO_SHAPE.FLOWCHART_MAGNETIC_DISK)
    node(4, r3, "Dashboard & API", "daily · weekly · monthly", F_IO)
    node(5, r3, "MoSPI · RBI · DGCA", "and analysts", F_IO, MSO_SHAPE.OVAL)
    for c in range(5):
        arrow(s, col[c] + W, r3 + H / 2, col[c + 1], r3 + H / 2)

    # the team's yellow notes, and the legend
    nw = W * 2 + G - 0.1
    box(s, col[4] + 0.05, r2 - 0.04, nw, 0.46,
        [[("Nothing is deleted. ", True), ("Every rejected fare keeps its reason and feeds the Data quality page.", False)]],
        F_NOTE, size=8.5, radius=0.1, line=NOTE_EDGE, align=PP_ALIGN.LEFT, margin=0.08)
    box(s, col[4] + 0.05, r2 + 0.52, nw, 0.46,
        [[("A missing route is skipped, ", True), ("not counted as zero: weights re-share over the routes seen that day.", False)]],
        F_NOTE, size=8.5, radius=0.1, line=NOTE_EDGE, align=PP_ALIGN.LEFT, margin=0.08)
    lx, ly = col[4] + 0.05, r1 - 0.02
    shape(s, MSO_SHAPE.RECTANGLE, lx, ly, nw, 0.66, None, GREY, 0.75, dash=True)
    items = [(F_IO, "input / output"), (F_PROC, "automated process"), (F_DEC, "decision"),
             (F_REJ, "rejected path"), (F_STORE, "storage"), (F_NOTE, "note")]
    for i, (f, lab) in enumerate(items):
        cx, cy = lx + 0.1 + (i % 3) * 1.3, ly + 0.12 + (i // 3) * 0.28
        shape(s, MSO_SHAPE.RECTANGLE, cx, cy, 0.16, 0.14, f, LINE, 0.5)
        text(s, cx + 0.19, cy - 0.05, 1.1, 0.22, [[(lab, False, GREY)]], size=8)


def slide2(s):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "AIRIS: India's daily Airfare Price Index", size=27)
    heading(s, 0.35, 1.17, 3.7, "How AIRIS turns a fare into an index", size=11.5)
    workflow(s, 0.35, 1.64)

    y, h = 4.74, 2.08
    cols = [
        ("Proposed solution", [
            [("AIRIS reads the fares Indians actually pay online, ", True), "every day, on 16 of the busiest routes and at 5 booking horizons (1 to 45 days ahead)."],
            ["It turns them into one official-grade number, the ", ("Airfare Price Index (APIx)", True), ", published daily, weekly and monthly."],
            ["It follows the CPI's own method, so APIx can feed the CPI airfare item directly."],
        ]),
        ("How it addresses the problem", [
            [("Monthly, by hand  →  ", True), "automatic and daily"],
            [("Ticket counters  →  ", True), "the online channel, where over 90% of tickets are sold*"],
            [("Fares swing 200 to 400% in a day*  →  ", True), "fixed booking horizons compare like with like"],
            [("One mixed price  →  ", True), "base fare split from taxes, UDF and convenience fee"],
        ]),
        ("Innovation and uniqueness", [
            [("A price surface, not one price: ", True), "shows what booking late costs, route by route"],
            [("Unmoved by a website outage: ", True), "each site is compared only with itself"],
            [("Every number has a margin of error, ", True), "every rejected fare a reason"],
            [("Collected lawfully: ", True), "follows site rules, never bypasses a CAPTCHA"],
        ]),
    ]
    w = 4.13
    for i, (head, paras) in enumerate(cols):
        x = 0.35 + i * (w + 0.12)
        shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, F_SOFT, EDGE, 1.0, 0.05)
        box(s, x, y, w, 0.34, [[(head, True, WHITE)]], NAVY, size=11.5, radius=0.2, line=None)
        text(s, x + 0.08, y + 0.41, w - 0.16, h - 0.45, paras, size=10, bullet=True, space=4)
    text(s, 9.3, 6.83, 3.7, 0.14, [[("* as stated in problem statement SIH26056", False, GREY)]],
         size=7.5, align=PP_ALIGN.RIGHT)


# ------------------------------------------------------------------ slide 3
def slide3(s):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "TECHNICAL APPROACH")

    heading(s, 0.35, 1.17, 3.3, "Technologies to be used")
    groups = [
        ("Collect", ["Python", "Playwright", "httpx", "robots.txt"]),
        ("Compute", ["pandas", "NumPy", "Jevons + Laspeyres"]),
        ("Store & serve", ["FastAPI", "SQLAlchemy", "SQLite / Postgres"]),
        ("Dashboard", ["React 18", "Vite", "Recharts"]),
        ("Automate & test", ["GitHub Actions", "pytest", "vitest"]),
    ]
    y = 1.62
    for g, chips in groups:
        box(s, 0.35, y, 1.0, 0.34, [[(g, True, WHITE)]], BLUE, size=8, radius=0.25, line=None, margin=0.02)
        cx = 1.41
        for c in chips:
            cw = 0.2 + 0.064 * len(c)
            box(s, cx, y + 0.03, cw, 0.28, [[(c, False)]], WHITE, size=8, radius=0.4, line=EDGE, lw=0.75, margin=0.02)
            cx += cw + 0.05
        assert cx < 4.55, (g, cx)       # must stay left of the methodology lanes
        y += 0.43

    heading(s, 0.35, 3.9, 3.3, "Beyond what the PS asks")
    text(s, 0.35, 4.32, 4.15, 2.55, [
        [("95% margin of error ", True), "on every daily value"],
        [("Outage-proof design: ", True), "a lost website does not move the index"],
        [("Tested against a known truth ", True), "over 395 days of simulated fares"],
        [("Audit trail: ", True), "every rejected fare kept with its reason"],
        [("Surge alerts, 30-day projection, ", True), "contribution to headline CPI"],
        [("CSV / JSON export ", True), "and a key-protected API"],
    ], size=10, bullet=True, space=4)

    heading(s, 4.7, 1.17, 4.4, "Methodology and process for implementation")
    ax, ay = 4.7, 1.62
    lanes = [("1  COLLECT (daily)", F_IO, ["Airline websites", "Licensed OTA feeds", "DGCA · PSD · MoSPI"]),
             ("2  COMPUTE", F_PROC, ["7 cleaning checks", "Tier 1: Jevons", "Tier 2: Laspeyres"]),
             ("3  SERVE", F_IO, ["REST API /api/v1", "Dashboard", "CSV / JSON export"])]
    lw_, gap = 2.62, 0.22
    for i, (name, fill, items) in enumerate(lanes):
        x = ax + i * (lw_ + gap)
        shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, ay, lw_, 1.72, F_SOFT, EDGE, 1.0, 0.06)
        text(s, x + 0.08, ay + 0.04, lw_ - 0.16, 0.24, [[(name, True, NAVY)]], size=10)
        for j, it in enumerate(items):
            box(s, x + 0.12, ay + 0.34 + j * 0.45, lw_ - 0.24, 0.37, [[(it, True)]], fill, size=9.5, radius=0.2)
        if i < 2:
            arrow(s, x + lw_ + 0.02, ay + 0.86, x + lw_ + gap - 0.02, ay + 0.86, w=2)
    text(s, ax, ay + 1.76, 8.3, 0.42, [
        [("A daily GitHub Actions job runs collect → index → publish. ", True),
         ("Real fares enter only with a provenance record; simulated fares test the engine and are never mixed in.", False)]],
        size=8.5, color=GREY)

    heading(s, 4.7, 3.9, 3.9, "Everything the PS asks, and where it lives")
    def where(t):
        return [(t, True, GREEN)]
    rows = [
        ["Daily scraping: JS pages, CAPTCHA, IP rotation, sessions", where("Collectors + daily job")],
        ["robots.txt, terms of service, rate limits", where("Policy layer")],
        ["Cleaning: outliers, missing, sold-out, cancelled", where("7-check cleaner")],
        ["Base fare split from taxes, UDF, convenience fee", where("Fare split, base-fare APIx")],
        ["DGCA basket, T+1 to T+45, PSD routes and weights", where("Route basket module")],
        ["Daily / weekly / monthly APIx, heatmaps, API", where("Dashboard + /api/v1")],
        ["Documentation and automated tests", where("Docs, 108 tests")],
        ["Back-testing against DGCA monthly data", where("Backtest module")],
    ]
    table(s, 4.7, 4.32, [2.62, 1.26], rows, ["Requirement in SIH26056", "Built in AIRIS as"], size=8, row_h=0.27, first_bold=False)

    pic = s.shapes.add_picture(str(ASSETS / "overview_hero.png"), Inches(8.72), Inches(4.0), width=Inches(4.26))
    pic.line.color.rgb = EDGE
    pic.line.width = Pt(1)
    ph = Emu(pic.height).inches
    text(s, 8.72, 4.0 + ph + 0.03, 4.26, 0.3,
         [[("Working prototype: ", True), ("the APIx dashboard (simulated demo data)", False, GREY)]], size=8.5)


# ------------------------------------------------------------------ slide 4
def slide4(s, M):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "FEASIBILITY AND VIABILITY")

    heading(s, 0.35, 1.17, 3.9, "Analysis of the feasibility of the idea")
    tiles = [("Working today", "prototype runs end to end: collect, clean, index, publish"),
             (f"{M['rmse']:.2f} pts", f"typical error vs a known truth, {M['days']} days*"),
             (f"{num(M['shift_airis'])} vs {num(M['shift_plain'])}", "index shift when a website drops out: AIRIS vs plain average*"),
             ("CPI standard", "Jevons + Laspeyres, per the ILO CPI Manual")]
    for i, (big, small) in enumerate(tiles):
        sh = box(s, 0.35 + i * 1.55, 1.6, 1.47, 1.0, [[(big, True, NAVY)], [(small, False, GREY)]], F_SOFT,
                 size=8.5, radius=0.08, line=EDGE)
        big_first_run(sh, 15 if len(big) <= 11 else 12.5)
    text(s, 0.35, 2.63, 6.2, 0.2, [[("* measured on the prototype with simulated fares, where the true answer is known", False, GREY)]], size=7.5)

    heading(s, 0.35, 2.92, 4.6, "Potential challenges and risks, and our strategies")
    rows = [
        ["A site blocks bots or shows a CAPTCHA", "Detect, log and pause for the day; never bypass. OTAs join through a data-sharing agreement"],
        ["A website changes its page", "One small adapter per source; failures are logged and the index still publishes"],
        ["A source goes offline", "Each site is compared only with itself: tested shift of about zero; coverage % published daily"],
        ["Fake or glitch prices (₹99 banners)", "Plausibility band and a robust outlier filter; sold-out kept as missing, never ₹0"],
        ["Keeping test data out of official numbers", "Separate data modes; real fares admitted only with a provenance record"],
        ["Legal and terms of service", "robots.txt checked per host; Collection of Statistics Act, 2008 for shared data"],
    ]
    table(s, 0.35, 3.35, [2.1, 4.1], rows, ["Challenge", "Strategy"], size=8.5, row_h=0.46)

    heading(s, 6.85, 1.17, 4.7, "Viability: how AIRIS replaces today's method")
    rows = [
        ["How often", "Monthly", [("Every day", True, GREEN)]],
        ["Where prices come from", "Outlets and ticket offices, by hand*", [("The online channel: 90%+ of sales*", True, GREEN)]],
        ["Booking time captured", "Not controlled", [("5 fixed horizons, T+1 to T+45", True, GREEN)]],
        ["Delay to official figure", "12 to 42 days (CPI out on the 12th)", [("The next morning", True, GREEN)]],
        ["Fare breakdown", "Total only", [("Base, taxes, UDF, fee", True, GREEN)]],
        ["Checking a number", "Not traceable", [("Every fare and rejection kept", True, GREEN)]],
    ]
    table(s, 6.85, 1.6, [1.72, 2.13, 2.28], rows, ["", "Today (CPI airfare)", "With AIRIS"], size=8.5, row_h=0.37)
    text(s, 6.85, 4.2, 6.13, 0.2, [[("* SIH26056 problem statement. Release date: MoSPI CPI press calendar.", False, GREY)]], size=7.5)

    heading(s, 6.85, 4.47, 3.3, "Adoption path for MoSPI")
    steps = [("Pilot", "30 days of live collection on the 16 routes"),
             ("Backtest", "Compare with DGCA and MoSPI; publish the errors"),
             ("Parallel run", "APIx beside the manual series for 6 to 12 months"),
             ("Switch", "APIx becomes the CPI airfare input; staff move to verification")]
    for i, (h, d) in enumerate(steps):
        x = 6.85 + i * 1.53
        box(s, x, 4.9, 1.5, 0.42, [[(f"{i + 1}. {h}", True, WHITE)]], NAVY if i < 3 else GREEN, size=10,
            kind=MSO_SHAPE.CHEVRON if i else MSO_SHAPE.PENTAGON, line=None)
        text(s, x + 0.02, 5.38, 1.42, 0.8, [[(d, False, INK)]], size=8.5, align=PP_ALIGN.CENTER)
    box(s, 6.85, 6.2, 6.13, 0.6, [[("Low cost to run: ", True),
                                   ("open-source stack; one daily job of about 3.5 minutes per airline site; no paid data needed to start.", False)]],
        F_PROC, size=9, radius=0.1, line=GREEN, align=PP_ALIGN.LEFT, margin=0.1)


# ------------------------------------------------------------------ slide 5
def slide5(s, M):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "IMPACT AND BENEFITS")
    heading(s, 0.35, 1.17, 4.0, "Potential impact on the target audience")

    def card(x, title, fill, edge, items, note):
        shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, 1.6, 6.2, 2.98, fill, edge, 1.25, 0.04)
        box(s, x, 1.6, 6.2, 0.36, [[(title, True, WHITE)]], edge, size=11, radius=0.15, line=None)
        for i, (big, small) in enumerate(items):
            cx, cy = x + 0.12 + (i % 3) * 2.02, 2.05 + (i // 3) * 1.1
            sh = box(s, cx, cy, 1.94, 1.0, [[(big, True, edge)], [(small, False, INK)]], WHITE, size=8.5,
                     radius=0.08, line=RGBColor(0xCC, 0xCC, 0xCC), lw=0.75)
            big_first_run(sh, 17 if len(big) <= 10 else 13)
        text(s, x + 0.12, 4.26, 5.96, 0.26, [[(note, False, GREY)]], size=7.5)

    card(0.35, "PROTOTYPE: measured today", F_SOFT, NAVY, [
        ("Daily", "one APIx reading a day, plus weekly and monthly series"),
        ("80", "prices per source per day: 16 routes × 5 horizons"),
        (f"{M['rmse']:.2f} pts", "typical error vs a known truth, on a base of 100*"),
        (num(M['shift_airis']), f"index shift when a website drops out (plain average: {num(M['shift_plain'])})*"),
        ("7 checks", "on every fare; 3.0% held back, each with its reason*"),
        ("108 tests", "automated, plus a browser walkthrough of every screen"),
    ], "* measured on 395 days of simulated fares with a known true answer")
    card(6.78, "NATIONAL SYSTEM: target", RGBColor(0xEE, 0xF7, 0xF0), GREEN, [
        ("Next day", "a fare change is visible the next morning, not 12 to 42 days later"),
        ("5 + 6", "the 5 airlines and 6 OTAs named in the PS, via data-sharing"),
        ("PSD basket", "any routes and weights PSD issues, loaded from one file"),
        ("90%+", "of tickets covered: the online channel where they are sold (PS)"),
        ("30 days", "backtest against DGCA and MoSPI before go-live"),
        ("Every fare", "traceable from the published number back to its source"),
    ], "Targets for the national MoSPI deployment")

    heading(s, 0.35, 4.72, 5.2, "Benefits of the solution: social, economic, environmental")
    who = [("MoSPI / NSO", "A timelier, auditable CPI airfare input"),
           ("RBI", "An earlier read on a volatile transport price"),
           ("DGCA / MoCA", "A route-level view of fares and late-booking premiums"),
           ("Citizens", "A public, explainable measure of what flying costs")]
    for i, (w_, d) in enumerate(who):
        x = 0.35 + i * 1.6
        box(s, x, 5.15, 1.52, 0.3, [[(w_, True, WHITE)]], BLUE, size=9.5, radius=0.2, line=None)
        text(s, x, 5.48, 1.52, 0.62, [[(d, False)]], size=8.5, align=PP_ALIGN.CENTER)
    bens = [("Social", GREEN, "Transparent inflation evidence; fair scrutiny of fare surges"),
            ("Economic", ORANGE, "Early warning of fare shocks for policy; lower collection cost"),
            ("Environmental", RGBColor(0x2E, 0x6D, 0x8E), "No field visits or paper forms for airfare prices")]
    for i, (h, c, d) in enumerate(bens):
        x = 6.78 + i * 2.08
        box(s, x, 5.15, 2.0, 0.3, [[(h, True, WHITE)]], c, size=9.5, radius=0.2, line=None)
        text(s, x, 5.48, 2.0, 0.62, [[(d, False)]], size=8.5, align=PP_ALIGN.CENTER)
    box(s, 0.35, 6.17, 12.63, 0.6, [[("Public benchmarks already line up: ", True),
         ("DGCA reported average fares on 72 sectors up 20.5%, and the MoSPI CPI airfare item rose 19.84%, over the same span "
          "(March 2025 to June 2026). APIx will be tested against exactly these series.", False)]],
        F_NOTE, size=9.5, radius=0.1, line=NOTE_EDGE, align=PP_ALIGN.LEFT, margin=0.12)


# ------------------------------------------------------------------ slide 6
def slide6(s):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "RESEARCH AND REFERENCES")
    heading(s, 0.35, 1.17, 4.0, "Details / links of the reference work")
    text(s, 0.35, 1.62, 6.25, 2.3, [
        [("Data: ", True), "DGCA monthly domestic city-pair traffic (route weights); MoSPI eSankhyiki CPI airfare series, item 07.3.3.1.2.01"],
        [("MoSPI CPI press release, April 2026: ", True), "CPI is published on the 12th of each month. ", ("Link", True, BLUE, MOSPI_PR)],
        [("Ministry of Civil Aviation reply (July 2026): ", True), "DGCA average fare on 72 sectors up 20.5%, Mar 2025 to Jun 2026. ", ("Link", True, BLUE, DGCA_205)],
        [("Collection of Statistics Act, 2008 ", True), "and RFC 9309 (robots.txt): the lawful collection route"],
    ], size=10, bullet=True, space=5)
    text(s, 6.8, 1.62, 6.18, 2.3, [
        [("ILO, IMF, OECD et al. (2004), ", True), "Consumer Price Index Manual: Theory and Practice. Jevons for elementary aggregates, Laspeyres-type above. ",
         ("Link", True, BLUE, CPI_MANUAL)],
        [("Cavallo and Rigobon (2016), ", True), "The Billion Prices Project, Journal of Economic Perspectives 30(2), 151 to 178: daily price indexes from online prices. ",
         ("Link", True, BLUE, BPP)],
        [("Holt (1957, reprinted 2004), ", True), "Forecasting trends by exponentially weighted moving averages, International Journal of Forecasting 20(1): the 30-day projection"],
    ], size=10, bullet=True, space=5)

    heading(s, 0.35, 3.45, 2.8, "Prototype and code")
    btns = [("Prototype Video", RGBColor(0xE5, 0x3B, 0x3B), None),
            ("GitHub Repository", RGBColor(0x5B, 0x6B, 0x76), GITHUB),
            ("Methodology", BLUE, GITHUB + "/blob/main/docs/methodology.md")]
    for i, (lab, fill, url) in enumerate(btns):
        sh = box(s, 0.35, 4.02 + i * 0.86, 3.3, 0.62, [[(lab, True, WHITE)]], fill, size=15, radius=0.5, lw=1.5)
        sh.name = f"Link: {lab}"
        if url:
            sh.click_action.hyperlink.address = url

    # two GIF spaces beside the links, 16:10. The submitted PDF shows frame 1 only.
    gw, gh = 4.55, 2.84
    for i, (gif, cap) in enumerate([("gif1_index.gif", "the index, daily to monthly, total or base fare"),
                                    ("gif2_leadtime.gif", "the booking curve and the sector heatmap")]):
        x = 3.85 + i * (gw + 0.03)
        pic = s.shapes.add_picture(str(ASSETS / gif), Inches(x), Inches(3.62), width=Inches(gw), height=Inches(gh))
        pic.name = f"GIF {i + 1}"
        pic.line.color.rgb = EDGE
        pic.line.width = Pt(1)
        text(s, x, 3.62 + gh + 0.03, gw, 0.2, [[(f"GIF {i + 1}: ", True), (cap, False, GREY)]], size=8.5)


# ------------------------------------------------------------------ build
DASHES = ("\u2014", "\u2013")


def main(template: str, out: str):
    M = measured()
    prs = Presentation(template)
    slides = list(prs.slides)
    ids = prs.slides._sldIdLst
    last = ids[6]                       # the template's instruction slide
    prs.part.drop_rel(last.rId)
    ids.remove(last)
    slide1(slides[0]); slide2(slides[1]); slide3(slides[2])
    slide4(slides[3], M); slide5(slides[4], M); slide6(slides[5])
    for sl in slides[:6]:
        brand(sl)
    bad = []
    for i, sl in enumerate(prs.slides, 1):
        for sh in sl.shapes:
            frames = [sh.text_frame] if sh.has_text_frame else []
            if sh.has_table:
                frames += [c.text_frame for row in sh.table.rows for c in row.cells]
            bad += [(i, tf.text[:60]) for tf in frames if any(d in tf.text for d in DASHES)]
    if bad:
        raise SystemExit(f"em/en dash found: {bad}")
    prs.save(out)
    print("wrote", out, "| measured:", M)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
