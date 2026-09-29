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


# ------------------------------------------------------------------ v4: one palette, diagrams as images
# Template navy and blue carry the deck; saffron is the single highlight colour.
# Diagrams are drawn separately (docs/build_diagrams.py) and placed at exact size.
SKY = RGBColor(0xDC, 0xEA, 0xF8)
PALE = RGBColor(0xF2, 0xF6, 0xFB)
SAFFRON = RGBColor(0xE8, 0x87, 0x1E)
AMBER = RGBColor(0xC7, 0x7A, 0x12)
F_AMBER = RGBColor(0xFC, 0xE9, 0xCE)
F_GREEN = RGBColor(0xDD, 0xF1, 0xE4)
BLACK = RGBColor(0, 0, 0)
DIAG = ASSETS / "diagrams"
DETAILS_PDF = GITHUB + "/blob/main/docs/AIRIS_details.pdf"
REPORT_PDF = GITHUB + "/blob/main/docs/reports/AIRIS_monthly_report_sample.pdf"
METHOD_MD = GITHUB + "/blob/main/docs/methodology.md"
DATA_DIR = GITHUB + "/tree/main/data/reference"
ESANKHYIKI = "https://esankhyiki.mospi.gov.in"
RFC9309 = "https://www.rfc-editor.org/rfc/rfc9309"
HOLT = "https://doi.org/10.1016/j.ijforecast.2003.09.015"
TOP = 1.32          # content starts below the team oval and the SIH logo


def diagram(slide, name, x, y, w):
    return slide.shapes.add_picture(str(DIAG / f"{name}.png"), Inches(x), Inches(y), width=Inches(w))


def fmt_num(x):
    return "0.00" if abs(x) < 0.005 else f"{'+' if x > 0 else chr(0x2212)}{abs(x):.2f}"


def link_run(p, t, url, size, color=BLUE, bold=True):
    r = p.add_run()
    r.text = t
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.name = FONT
    r.font.color.rgb = color
    r.font.underline = True
    r.hyperlink.address = url


def button(slide, x, y, w, h, label_, fill, url, size=14, sub_=None, radius=0.5):
    sh = box(slide, x, y, w, h, [], fill, radius=radius, line=None)
    tf = sh.text_frame
    p = tf.add_paragraph()
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label_
    r.font.size, r.font.bold, r.font.name, r.font.underline = Pt(size), True, FONT, True
    r.font.color.rgb = WHITE
    if sub_:
        p2 = tf.add_paragraph()
        p2.alignment = PP_ALIGN.CENTER
        runs(p2, [(sub_, False, WHITE)], 10)
    if url:
        sh.click_action.hyperlink.address = url
    return sh


def cell_borders(cell, color="000000", w=12700):
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        for old in tcPr.findall(qn(tag)):
            tcPr.remove(old)
        ln = tcPr.makeelement(qn(tag), {"w": str(w), "cap": "flat", "cmpd": "sng", "algn": "ctr"})
        sf = ln.makeelement(qn("a:solidFill"), {})
        sf.append(sf.makeelement(qn("a:srgbClr"), {"val": color}))
        ln.append(sf)
        ln.append(ln.makeelement(qn("a:prstDash"), {"val": "solid"}))
        tcPr.append(ln)


def accent_card(s, x, y, w, h, title, body, size=10.5, title_col=NAVY, bar=SAFFRON, fill=PALE):
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill, SKY, 1.0, 0.08)
    shape(s, MSO_SHAPE.RECTANGLE, x, y + 0.08, 0.06, h - 0.16, bar, None)
    text(s, x + 0.14, y + 0.05, w - 0.22, h - 0.1, [[(title, True, title_col)], [(body, False, INK)]],
         size=size, space=2, anchor=MSO_ANCHOR.MIDDLE)


# ------------------------------------------------------------------ slide 1
def slide1(s):
    t = by_name(s, "Title 7")
    t.left, t.top, t.width, t.height = Inches(0.3), Inches(0.15), Inches(10.2), Inches(0.85)
    label(t, [[("SMART INDIA HACKATHON 2026", True, NAVY)]], size=34)
    t.text_frame.paragraphs[0].runs[0].font.name = "Times New Roman"
    sub = by_name(s, "Subtitle 3")
    sub.left, sub.top, sub.width, sub.height = Inches(0.4), Inches(1.02), Inches(9.8), Inches(0.55)
    label(sub, [[("AIRIS: a daily Airfare Price Index for India", True, NAVY)]], size=22, align=PP_ALIGN.LEFT)

    tb = by_name(s, "TextBox 9")
    tb.left, tb.top, tb.width, tb.height = Inches(0.4), Inches(1.7), Inches(7.0), Inches(3.1)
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
        p.space_after = Pt(6)
        runs(p, [("•  ", False, INK), (lab, True, INK), (val, False, INK)], 13.5)

    # plain, black-bordered table, as in the template's reference decks
    names = [f"{MEMBERS[0]} (Team Leader)"] + MEMBERS[1:]
    gt = s.shapes.add_table(4, 2, Inches(0.45), Inches(4.95), Inches(6.3), Inches(1.9))
    tbl = gt.table
    tbl.first_row = False
    tbl.horz_banding = False
    for ci in range(2):
        tbl.columns[ci].width = Inches(3.15)
    for r in range(4):
        tbl.rows[r].height = Inches(0.475)
    tbl.cell(0, 0).merge(tbl.cell(0, 1))
    cells = [(0, 0, "Team Members", True)] + [(1 + i // 2, i % 2, n, False) for i, n in enumerate(names)]
    for r, c, t_, bold in cells:
        cell = tbl.cell(r, c)
        cell.fill.solid()
        cell.fill.fore_color.rgb = WHITE
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        clear_tf(cell.text_frame)
        p = cell.text_frame.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        runs(p, [(t_, bold, BLACK)], 13.5 if bold else 12.5)
    for r in range(4):
        for c in range(2):
            cell_borders(tbl.cell(r, c))


# ------------------------------------------------------------------ slide 2
STAGES = [("1  COLLECT", BLUE, SKY,
           "Every morning AIRIS visits airline websites for 16 of India's busiest routes and records the fare 1, 7, 15, 30 and 45 days before departure.",
           "prices collected by hand, once a month"),
          ("2  CHECK & COMPUTE", AMBER, F_AMBER,
           "Glitches, duplicates and sold-out seats are held back and kept on record. Each fare is compared only with its own past price, then routes are weighted by travellers.",
           "fares that swing 200 to 400% in a day (PS)"),
          ("3  PUBLISH", GREEN, F_GREEN,
           "One index, published daily, weekly and monthly with a margin of error, on a dashboard and an API that MoSPI, RBI and DGCA can use directly.",
           "the CPI shows a change 12 to 42 days later")]


def slide2(s):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "AIRIS: a daily Airfare Price Index for India", size=27)
    heading(s, 0.35, TOP, 4.6, "Workflow: how a fare becomes an index", size=12.5)
    diagram(s, "workflow", 0.35, 1.72, 12.63)

    heading(s, 0.35, 4.76, 6.4, "Proposed solution: each stage, and the problem it solves", size=12.5)
    heading(s, 9.72, 4.76, 3.26, "Innovation and uniqueness", size=12.5)
    w = 3.02
    for i, (name, edge, fill, body, sol) in enumerate(STAGES):
        x = 0.35 + i * (w + 0.1)
        shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, 5.16, w, 1.7, fill, edge, 1.25, 0.06)
        box(s, x, 5.16, w, 0.34, [[(name, True, WHITE)]], edge, size=11.5, radius=0.25, line=None)
        text(s, x + 0.1, 5.53, w - 0.2, 0.9, [[(body, False, INK)]], size=10.5)
        text(s, x + 0.1, 6.42, w - 0.2, 0.42, [[("Solves: ", True, edge), (sol, True, INK)]], size=10)
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 9.72, 5.16, 3.26, 1.7, PALE, NAVY, 1.25, 0.06)
    items = [("Price surface: ", "what booking late costs, route by route"),
             ("Outage-proof: ", "losing one website does not move the index"),
             ("Traceable: ", "every fare kept, with the reason it was used"),
             ("Lawful: ", "follows site rules, never bypasses a CAPTCHA")]
    for i, (t_, d) in enumerate(items):
        y = 5.23 + i * 0.4
        shape(s, MSO_SHAPE.RECTANGLE, 9.84, y + 0.13, 0.09, 0.09, SAFFRON, None)
        text(s, 10.0, y, 2.92, 0.42, [[(t_, True, NAVY), (d, False, INK)]], size=10, anchor=MSO_ANCHOR.MIDDLE)


# ------------------------------------------------------------------ slide 3
def slide3(s):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "TECHNICAL APPROACH")
    heading(s, 0.35, TOP, 2.9, "Technology used", size=12.5)
    used = [("Web collection", "Python and Playwright open airline pages like a real browser, after checking robots.txt and site terms."),
            ("Cleaning and index maths", "pandas and NumPy run the seven checks, then the Jevons and Laspeyres formulas with a margin of error."),
            ("Backend and API", "FastAPI serves every number at /api/v1; SQLite in the prototype, PostgreSQL at national scale."),
            ("Dashboard", "React and Recharts show trends, sector heatmaps, lead-time curves and data quality."),
            ("Automation and testing", "GitHub Actions runs the daily job; pytest and vitest check every change before it ships.")]
    for i, (t_, d) in enumerate(used):
        y = 1.72 + i * 0.47
        box(s, 0.35, y + 0.07, 0.3, 0.3, [[(str(i + 1), True, WHITE)]], NAVY, size=10.5, kind=MSO_SHAPE.OVAL, line=None)
        text(s, 0.75, y, 5.6, 0.46, [[(t_ + ": ", True, NAVY), (d, False, INK)]], size=10, anchor=MSO_ANCHOR.MIDDLE)
    heading(s, 0.35, 4.16, 2.9, "Technology stack", size=12.5)
    diagram(s, "techstack", 0.35, 4.56, 6.0)
    heading(s, 6.55, TOP, 3.0, "Program architecture", size=12.5)
    diagram(s, "architecture", 6.55, 1.72, 6.43)


# ------------------------------------------------------------------ slide 4
def slide4(s, M):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "FEASIBILITY AND VIABILITY")
    heading(s, 0.35, TOP, 4.3, "Analysis of the feasibility of the idea", size=12.5)
    tiles = [("Built and running", "The prototype already collects, checks, indexes and publishes, end to end."),
             ("Standard CPI method", "Jevons and Laspeyres, exactly as set out in the ILO/IMF CPI Manual."),
             ("Lawful by design", "Site rules respected; OTA fares arrive through data-sharing agreements."),
             ("Open source, low cost", "No licence fees; a single scheduled job a day does the collection.")]
    for i, (t_, d) in enumerate(tiles):
        accent_card(s, 0.35 + (i % 2) * 3.07, 1.72 + (i // 2) * 0.86, 2.98, 0.78, t_, d, size=10)
    heading(s, 0.35, 3.5, 4.9, "Potential challenges and risks, and our strategies", size=12.5)
    diagram(s, "risks", 0.35, 3.9, 6.05)

    heading(s, 6.75, TOP, 5.0, "Viability: how AIRIS replaces today's method", size=12.5)
    diagram(s, "viability", 6.75, 1.72, 6.23)
    text(s, 6.75, 4.7, 6.23, 0.2, [[("* SIH26056 problem statement. CPI release date: MoSPI press calendar, 12th of each month.", False, GREY)]], size=8)
    heading(s, 6.75, 5.0, 3.2, "Adoption path for MoSPI", size=12.5)
    diagram(s, "adoption", 6.75, 5.4, 6.23)
    text(s, 6.75, 6.48, 6.23, 0.36, [[("Low running cost: ", True, SAFFRON),
                                        ("open-source stack, no licence fees, one scheduled job a day.", False, INK)]], size=10)


# ------------------------------------------------------------------ slide 5
def slide5(s, M):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "IMPACT AND BENEFITS")
    heading(s, 0.35, TOP, 4.4, "Potential impact on the target audience", size=12.5)

    def card(x, title, head, items, note):
        shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, 1.72, 6.2, 1.8, PALE, head, 1.25, 0.05)
        box(s, x, 1.72, 6.2, 0.36, [[(title, True, WHITE)]], head, size=11.5, radius=0.3, line=None)
        for i, (big, small) in enumerate(items):
            cx = x + 0.1 + i * 2.02
            shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, cx, 2.16, 1.95, 1.1, WHITE, SKY, 1.0, 0.08)
            text(s, cx + 0.08, 2.18, 1.8, 0.42, [[(big, True, SAFFRON)]], size=19 if len(big) < 10 else 15,
                 anchor=MSO_ANCHOR.MIDDLE)
            text(s, cx + 0.08, 2.6, 1.8, 0.64, [[(small, False, INK)]], size=9.5)
        text(s, x + 0.1, 3.28, 6.0, 0.22, [[(note, False, GREY)]], size=8.5)

    card(0.35, "PROTOTYPE: measured today", NAVY, [
        ("Daily", "an index every day, with weekly and monthly series from the same data"),
        (f"{M['rmse']:.2f} pts", "typical error against a known true index, on a base of 100*"),
        (fmt_num(M["shift_airis"]), f"index shift when a whole website drops out (plain average: {fmt_num(M['shift_plain'])})*"),
    ], "* measured over 395 days of simulated fares, where the true answer is known in advance")
    card(6.78, "NATIONAL SYSTEM: target", BLUE, [
        ("Next day", "a fare change shows the next morning, instead of 12 to 42 days later"),
        ("5 + 6", "the airlines and OTAs named in the PS, joined through data-sharing"),
        ("90%+", "of tickets covered: the online channel where they are actually sold"),
    ], "Targets for the national MoSPI deployment")

    heading(s, 0.35, 3.66, 5.6, "Beyond what the PS asks: extra capabilities we built", size=12.5)
    extras = [("Margin of error", "Every daily value comes with its 95% range, so users see how sure the number is."),
              ("Outage-proof", "Each website is compared only with itself; losing one does not move the index."),
              ("Price surface", "Shows what booking late costs on each route, not just one average fare."),
              ("Audit trail", "Every fare is kept with the reason it was used or held back."),
              ("Surge alerts", "Unusual fare jumps on any route are flagged automatically."),
              ("Auto reports", "A monthly PDF report is generated straight from the API.")]
    ew = 2.03
    for i, (t_, d) in enumerate(extras):
        x = 0.35 + i * (ew + 0.09)
        shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, 4.06, ew, 1.3, WHITE, SKY, 1.25, 0.06)
        shape(s, MSO_SHAPE.RECTANGLE, x + 0.12, 4.06, ew - 0.24, 0.06, SAFFRON, None)
        text(s, x + 0.08, 4.16, ew - 0.16, 0.3, [[(t_, True, NAVY)]], size=11)
        text(s, x + 0.08, 4.46, ew - 0.16, 0.88, [[(d, False, INK)]], size=10.5)

    heading(s, 0.35, 5.5, 5.0, "Benefits: social, economic, environmental", size=12.5)
    bens = [("Social", "Citizens get a public, explainable measure of what flying really costs."),
            ("Economic", "MoSPI and RBI see fare shocks early, at a lower cost of collection."),
            ("Environmental", "No field visits or paper forms are needed for airfare prices.")]
    for i, (t_, d) in enumerate(bens):
        accent_card(s, 0.35 + i * 3.06, 5.9, 2.98, 0.95, t_, d, size=10)
    button(s, 9.58, 5.9, 3.4, 0.95, "More details ▸", NAVY, DETAILS_PDF, size=15,
           sub_="impact, method and roadmap (PDF)", radius=0.2)


# ------------------------------------------------------------------ slide 6
def ref_table(s, x, title, rows):
    heading(s, x, TOP, 3.6, title, size=12.5)
    gt = s.shapes.add_table(len(rows) + 1, 4, Inches(x), Inches(1.72), Inches(6.2), Inches(0.46 * (len(rows) + 1)))
    tbl = gt.table
    for ci, cw in enumerate([0.36, 2.3, 2.74, 0.8]):
        tbl.columns[ci].width = Inches(cw)
    head = ["#", "Source", "What it gives AIRIS", "Link"]
    for ci, h in enumerate(head):
        c = tbl.cell(0, ci)
        c.fill.solid()
        c.fill.fore_color.rgb = NAVY
        clear_tf(c.text_frame)
        pp = c.text_frame.add_paragraph()
        runs(pp, [(h, True, WHITE)], 10.5)
    for ri, (src, use, url) in enumerate(rows, start=1):
        vals = [str(ri), src, use]
        for ci, v in enumerate(vals):
            c = tbl.cell(ri, ci)
            c.fill.solid()
            c.fill.fore_color.rgb = PALE if ri % 2 else WHITE
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            clear_tf(c.text_frame)
            pp = c.text_frame.add_paragraph()
            runs(pp, [(v, ci == 1, NAVY if ci == 1 else INK)], 9.5)
        c = tbl.cell(ri, 3)
        c.fill.solid()
        c.fill.fore_color.rgb = PALE if ri % 2 else WHITE
        c.vertical_anchor = MSO_ANCHOR.MIDDLE
        clear_tf(c.text_frame)
        pp = c.text_frame.add_paragraph()
        link_run(pp, "Open ▸", url, 9.5)
        for r in range(len(rows) + 1):
            tbl.rows[r].height = Inches(0.46)


def slide6(s):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "RESEARCH AND REFERENCES")
    ref_table(s, 0.35, "Data and official sources", [
        ("MoSPI eSankhyiki", "CPI airfare series, item 07.3.3.1.2.01: the benchmark", ESANKHYIKI),
        ("MoSPI CPI press release, Apr 2026", "CPI is published on the 12th of each month", MOSPI_PR),
        ("Ministry of Civil Aviation, Jul 2026", "DGCA average fare on 72 sectors, up 20.5%", DGCA_205),
        ("DGCA city-pair traffic", "Monthly passengers: the route weights", DATA_DIR)])
    ref_table(s, 6.78, "Research and standards", [
        ("ILO, IMF, OECD et al. (2004)", "CPI Manual: Jevons and Laspeyres, the method", CPI_MANUAL),
        ("Cavallo and Rigobon (2016)", "Billion Prices Project: daily indexes from online prices", BPP),
        ("Holt (1957, reprinted 2004)", "Trend smoothing: the 30-day projection", HOLT),
        ("RFC 9309 and the Collection of Statistics Act, 2008", "robots.txt standard and lawful data-sharing", RFC9309)])

    gw, gh = 3.9, 2.44
    for i, (gif, cap, x) in enumerate([("gif1_index.gif", "The index: daily, weekly, monthly", 0.35),
                                       ("gif2_leadtime.gif", "Lead time and sector heatmap", 12.98 - gw)]):
        pic = s.shapes.add_picture(str(ASSETS / gif), Inches(x), Inches(4.24), width=Inches(gw), height=Inches(gh))
        pic.name = f"GIF {i + 1}"
        pic.line.color.rgb = SKY
        pic.line.width = Pt(1.25)
        text(s, x, 4.24 + gh + 0.02, gw, 0.2, [[(cap, True, GREY)]], size=9, align=PP_ALIGN.CENTER)
    lx, lw_ = 4.55, 4.23
    btns = [("Prototype Video", SAFFRON, None), ("GitHub Repository", NAVY, GITHUB),
            ("Methodology", BLUE, METHOD_MD), ("Generated Report", NAVY, REPORT_PDF)]
    for i, (lab, fill, url) in enumerate(btns):
        sh = button(s, lx, 4.28 + i * 0.6, lw_, 0.5, lab, fill, url)
        sh.name = f"Link: {lab}"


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
            bad += [(i, tf.text[:60]) for tf in frames if any(d in tf.text for d in DASHES) or "APIx" in tf.text]
    if bad:
        raise SystemExit(f"em/en dash or APIx found: {bad}")
    prs.save(out)
    print("wrote", out, "| measured:", M)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
