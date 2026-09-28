"""Build the SIH 2026 idea deck for AIRIS on the official template (v3).

    python docs/build_deck.py path/to/SIH2026.pptx docs/Alter_Tides_SIH26056_AIRIS.pptx

Icons in docs/deck_assets/icons are rendered from the Noto Color Emoji font
(Apache 2.0); no brand logos are used.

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


# ------------------------------------------------------------------ v3 palette & helpers
TEAL = RGBColor(0x1E, 0x8C, 0x8C)
PURPLE = RGBColor(0x6B, 0x4F, 0xA0)
F_BLUE = RGBColor(0xDB, 0xE9, 0xFB)
F_GREEN = RGBColor(0xDF, 0xF2, 0xE5)
F_ORANGE = RGBColor(0xFD, 0xEB, 0xD0)
F_PURPLE = RGBColor(0xED, 0xE5, 0xFA)
F_TEAL = RGBColor(0xD9, 0xF1, 0xF0)
F_YELLOW = RGBColor(0xFF, 0xF3, 0xB0)
F_PINK = RGBColor(0xFA, 0xD4, 0xE2)
F_GREY = RGBColor(0xEE, 0xEE, 0xEE)
ICONS = ASSETS / "icons"
DETAILS_PDF = GITHUB + "/blob/main/docs/AIRIS_details.pdf"
REPORT_PDF = GITHUB + "/blob/main/docs/reports/AIRIS_monthly_report_sample.pdf"
METHOD_MD = GITHUB + "/blob/main/docs/methodology.md"


def icon(slide, name, x, y, size):
    return slide.shapes.add_picture(str(ICONS / f"{name}.png"), Inches(x), Inches(y), Inches(size), Inches(size))


def pill(slide, x, y, w, h, t, fill, color=WHITE, size=12, line=None, kind=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.5):
    return box(slide, x, y, w, h, [[(t, True, color)]], fill, size=size, line=line, kind=kind, radius=radius)


def para_box(slide, x, y, w, h, paras, fill, edge=None, size=11, radius=0.08, anchor=MSO_ANCHOR.TOP, lw=1.25):
    sh = shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill, edge, lw, radius)
    text(slide, x + 0.1, y + 0.06, w - 0.2, h - 0.1, paras, size=size, anchor=anchor, space=4)
    return sh


def icon_pill(slide, x, y, w, h, t, ic_, fill, edge, size=11, color=INK):
    sh = box(slide, x, y, w, h, [[(t, True, color)]], fill, size=size, radius=0.5, line=edge, lw=1.5,
             align=PP_ALIGN.LEFT)
    sh.text_frame.margin_left = Inches(h * 0.95)
    sh.text_frame.margin_right = Inches(0.06)
    icon(slide, ic_, x + 0.05, y + (h - h * 0.8) / 2, h * 0.8)
    return sh


def fmt_num(x):
    return "0.00" if abs(x) < 0.005 else f"{'+' if x > 0 else chr(0x2212)}{abs(x):.2f}"


# ------------------------------------------------------------------ slide 1
def slide1(s):
    t = by_name(s, "Title 7")
    t.left, t.top, t.width, t.height = Inches(0.3), Inches(0.15), Inches(10.2), Inches(0.85)
    label(t, [[("SMART INDIA HACKATHON 2026", True, NAVY)]], size=34)
    t.text_frame.paragraphs[0].runs[0].font.name = "Times New Roman"
    sub = by_name(s, "Subtitle 3")
    sub.left, sub.top, sub.width, sub.height = Inches(0.4), Inches(1.0), Inches(9.8), Inches(0.62)
    label(sub, [[("AIRIS", True, ORANGE), (": a daily Airfare Price Index for India", True, NAVY)]],
          size=24, align=PP_ALIGN.LEFT)

    tb = by_name(s, "TextBox 9")
    tb.left, tb.top, tb.width, tb.height = Inches(0.4), Inches(1.72), Inches(7.0), Inches(3.05)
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
        runs(p, [(lab, True, INK), (val, False, INK)], 14 if lab != "Problem Statement Title - " else 13)

    # team table: one font, one size, one colour; only the leader is marked
    names = [f"{MEMBERS[0]} (Team Leader)"] + MEMBERS[1:]
    rows = [[[(names[i], i == 0, INK)], [(names[i + 1], False, INK)]] for i in (0, 2, 4)]
    gt = table(s, 0.4, 4.9, [3.5, 3.5], rows, ["Team Members", ""], size=13.5, row_h=0.5, first_bold=False)
    gt.table.cell(0, 0).merge(gt.table.cell(0, 1))
    c = gt.table.cell(0, 0)
    clear_tf(c.text_frame)
    p = c.text_frame.add_paragraph()
    p.alignment = PP_ALIGN.CENTER
    runs(p, [("Team Members", True, WHITE)], 14.5)
    for r in range(1, 4):
        for ci in range(2):
            cc = gt.table.cell(r, ci)
            cc.fill.solid()
            cc.fill.fore_color.rgb = F_BLUE if r % 2 else WHITE
            for pp in cc.text_frame.paragraphs:
                pp.alignment = PP_ALIGN.CENTER


# ------------------------------------------------------------------ slide 2
STAGE = [("1", "COLLECT", BLUE, F_BLUE), ("2", "CHECK & COMPUTE", ORANGE, F_ORANGE), ("3", "PUBLISH", GREEN, F_GREEN)]


def workflow_v3(s):
    W, H = 2.35, 0.64
    G = (12.63 - 4 * W) / 3
    col = [0.35 + i * (W + G) for i in range(4)]
    rows = [1.6, 2.7, 3.8]

    def node(c, r, title, sub, stage, kind=MSO_SHAPE.ROUNDED_RECTANGLE):
        _, _, edge, fill = STAGE[stage]
        return box(s, col[c], rows[r], W, H, [[(title, True, INK)], [(sub, False, GREY)]], fill,
                   size=11, kind=kind, radius=0.2, line=edge, lw=1.5)

    def diamond(c, r, title, sub):
        return box(s, col[c] + 0.1, rows[r] - 0.1, W - 0.2, H + 0.2, [[(title, True, INK)], [(sub, False, GREY)]],
                   F_YELLOW, size=10.5, kind=MSO_SHAPE.DIAMOND, line=ORANGE, lw=1.5)

    def reject(c, r, t):
        y = rows[r] + H + 0.12
        arrow(s, col[c] + W / 2, rows[r] + H + 0.1, col[c] + W / 2, y + 0.02, color=RED, w=1.25)
        box(s, col[c] + 0.2, y + 0.02, W - 0.4, 0.26, [[("no: ", True, RED), (t, True, INK)]], F_PINK, size=9.5,
            radius=0.5, line=None)

    def yes(x, y):
        text(s, x, y - 0.25, 0.45, 0.2, [[("yes", True, GREEN)]], size=9.5)

    cy = [r + H / 2 for r in rows]
    # stage 1, left to right
    node(0, 0, "Every morning", "scheduled daily run", 0, MSO_SHAPE.OVAL)
    node(1, 0, "Airline websites", "+ DGCA and PSD data", 0)
    diamond(2, 0, "Allowed?", "robots.txt, terms")
    node(3, 0, "Collect fares", "16 routes × 5 horizons", 0)
    arrow(s, col[0] + W, cy[0], col[1], cy[0], w=1.75)
    arrow(s, col[1] + W, cy[0], col[2] + 0.1, cy[0], w=1.75)
    arrow(s, col[2] + W - 0.1, cy[0], col[3], cy[0], w=1.75)
    yes(col[2] + W, cy[0])
    reject(2, 0, "Skip site, log it")
    # stage 2, right to left
    arrow(s, col[3] + W / 2, rows[0] + H, col[3] + W / 2, rows[1], w=1.75)
    node(3, 1, "Clean & check", "7 checks on every fare", 1)
    diamond(2, 1, "Usable?", "")
    node(1, 1, "Compare like with like", "each fare vs its own past", 1)
    node(0, 1, "Weight by travellers", "DGCA or PSD weights", 1)
    arrow(s, col[3], cy[1], col[2] + W - 0.1, cy[1], w=1.75)
    arrow(s, col[2] + 0.1, cy[1], col[1] + W, cy[1], w=1.75)
    arrow(s, col[1], cy[1], col[0] + W, cy[1], w=1.75)
    yes(col[1] + W + 0.1, cy[1])
    reject(2, 1, "Kept, with the reason")
    # stage 3, left to right
    arrow(s, col[0] + W / 2, rows[1] + H, col[0] + W / 2, rows[2], w=1.75)
    node(0, 2, "Index + margin of error", "daily · weekly · monthly", 2)
    node(1, 2, "Index history", "every fare kept", 2, MSO_SHAPE.FLOWCHART_MAGNETIC_DISK)
    node(2, 2, "Dashboard & API", "charts, heatmaps, reports", 2)
    node(3, 2, "MoSPI · RBI · DGCA", "and analysts", 2, MSO_SHAPE.OVAL)
    for c in range(3):
        arrow(s, col[c] + W, cy[2], col[c + 1], cy[2], w=1.75)
    # stage badges on the first node of each row
    for (num, _, edge, _), (c, r) in zip(STAGE, [(0, 0), (3, 1), (0, 2)]):
        box(s, col[c] - 0.12, rows[r] - 0.14, 0.34, 0.34, [[(num, True, WHITE)]], edge, size=12,
            kind=MSO_SHAPE.OVAL, line=WHITE, lw=1.5)


def slide2(s):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "AIRIS: a daily Airfare Price Index for India", size=27)
    heading(s, 0.35, 1.13, 4.4, "Workflow: how a fare becomes an index", size=12.5)
    workflow_v3(s)

    heading(s, 0.35, 4.66, 6.2, "Proposed solution: each stage, and the problem it solves", size=12.5)
    heading(s, 9.72, 4.66, 3.26, "Innovation and uniqueness", size=12.5)
    stages = [
        ["Every morning AIRIS reads airline fares for 16 busy routes,",
         "at 1, 7, 15, 30 and 45 days before departure."],
        ["Bad fares are held back and kept on record.",
         "Each fare is compared only with its own past price."],
        ["One index, daily, weekly and monthly,",
         "with a margin of error, for MoSPI, RBI and DGCA."],
    ]
    solves = ["Today: collected by hand, once a month",
              "Today: fares swing 200 to 400% in a day (PS)",
              "Today: CPI reports it 12 to 42 days later"]
    w = 3.0
    for i, ((num, name, edge, fill), lines, sol) in enumerate(zip(STAGE, stages, solves)):
        x = 0.35 + i * (w + 0.12)
        shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, 5.08, w, 1.8, fill, edge, 1.5, 0.08)
        box(s, x, 5.08, w, 0.36, [[(f"{num}  {name}", True, WHITE)]], edge, size=12, radius=0.3, line=None)
        text(s, x + 0.1, 5.5, w - 0.2, 0.85, [[(" ".join(lines), False, INK)]], size=11.5)
        text(s, x + 0.1, 6.36, w - 0.2, 0.46, [[("Solves ▸ ", True, edge), (sol, True, INK)]], size=10.5)
    inn = [("target", "Price surface", "what booking late costs, by route"),
           ("shield", "Outage-proof", "a lost website does not move it"),
           ("search", "Fully traceable", "every fare kept with its reason"),
           ("check", "Lawful by design", "never bypasses a CAPTCHA")]
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 9.72, 5.08, 3.26, 1.8, F_PURPLE, PURPLE, 1.5, 0.06)
    for i, (ic_, t, d) in enumerate(inn):
        y = 5.14 + i * 0.43
        icon(s, ic_, 9.8, y + 0.02, 0.36)
        text(s, 10.2, y, 2.75, 0.42, [[(t + ": ", True, PURPLE), (d, False, INK)]], size=10.5, anchor=MSO_ANCHOR.MIDDLE)


# ------------------------------------------------------------------ slide 3
def slide3(s):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "TECHNICAL APPROACH")

    heading(s, 0.35, 1.13, 3.0, "Technology used", size=13)
    used = [("web", "Web collection", "Python + Playwright open airline pages like a real browser, after checking robots.txt."),
            ("broom", "Cleaning and index maths", "pandas + NumPy run the 7 checks and the Jevons and Laspeyres formulas."),
            ("fastapi", "Backend and API", "FastAPI serves the index; SQLite today, PostgreSQL at national scale."),
            ("dashboard", "Dashboard", "React + Recharts draw trends, sector heatmaps and lead-time curves."),
            ("actions", "Automation and testing", "GitHub Actions runs the daily job; pytest and vitest guard every change.")]
    for i, (ic_, t, d) in enumerate(used):
        y = 1.55 + i * 0.5
        icon(s, ic_, 0.38, y, 0.42)
        text(s, 0.88, y - 0.03, 5.5, 0.5, [[(t + ": ", True, BLUE), (d, False, INK)]], size=11, anchor=MSO_ANCHOR.MIDDLE)

    heading(s, 0.35, 4.1, 3.0, "Technology stack", size=13)
    stack = [("python", "Python", "the language", F_BLUE), ("playwright", "Playwright", "browser robot", F_PURPLE),
             ("pandas", "pandas", "data tables", F_GREEN), ("numpy", "NumPy", "index maths", F_ORANGE),
             ("fastapi", "FastAPI", "the API", F_YELLOW), ("database", "SQLite / Postgres", "storage", F_TEAL),
             ("charts", "React + Recharts", "dashboard", F_BLUE), ("actions", "GitHub Actions", "daily schedule", F_GREY)]
    tw, th = 1.44, 1.17
    for i, (ic_, name, role, fill) in enumerate(stack):
        x, y = 0.35 + (i % 4) * (tw + 0.1), 4.52 + (i // 4) * (th + 0.1)
        shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, tw, th, fill, EDGE, 1.0, 0.15)
        icon(s, ic_, x + (tw - 0.5) / 2, y + 0.06, 0.5)
        text(s, x, y + 0.58, tw, 0.28, [[(name, True, INK)]], size=10.5, align=PP_ALIGN.CENTER)
        text(s, x, y + 0.84, tw, 0.26, [[(role, False, GREY)]], size=9.5, align=PP_ALIGN.CENTER)

    # ---------------- program architecture (right)
    heading(s, 6.6, 1.13, 3.2, "Program architecture", size=13)
    x0, W_ = 6.6, 6.38
    icon_pill(s, x0 + W_ / 2 - 1.5, 1.52, 3.0, 0.44, "AIRIS runs every morning", "sunrise", NAVY, None, 11.5, WHITE)
    inputs = [("plane", "Airline websites"), ("handshake", "Licensed feeds"), ("traffic", "DGCA traffic"), ("basket", "PSD basket")]
    xs = [x0 + 0.25 + i * 1.62 for i in range(4)]
    for (ic_, lab), x in zip(inputs, xs):
        icon(s, ic_, x + 0.37, 2.08, 0.5)
        text(s, x - 0.1, 2.58, 1.45, 0.26, [[(lab, True, INK)]], size=10, align=PP_ALIGN.CENTER)
    arrow(s, x0 + W_ / 2, 1.94, x0 + W_ / 2, 2.1, w=1.25)
    shape(s, MSO_SHAPE.RECTANGLE, x0, 2.93, W_, 0.0, None, GREY, 1.0, dash=True)
    text(s, x0, 2.76, 0.8, 0.18, [[("INPUTS", True, GREY)]], size=8)
    # processing pills
    pw = 1.8
    pxs = [x0 + 0.15, x0 + W_ / 2 - pw / 2, x0 + W_ - pw - 0.15]
    procs = [("web", "Collectors", F_BLUE, BLUE), ("broom", "7-check cleaner", F_ORANGE, ORANGE), ("scale", "Index engine", F_GREEN, GREEN)]
    for (ic_, lab, fill, edge), x in zip(procs, pxs):
        icon_pill(s, x, 3.1, pw, 0.52, lab, ic_, fill, edge, 11)
    for x in xs[:2]:
        arrow(s, x + 0.62, 2.86, min(max(x + 0.62, pxs[0] + 0.3), pxs[0] + pw - 0.3), 3.1, w=1.25)
    for x in xs[2:]:
        arrow(s, x + 0.62, 2.86, min(max(x + 0.62, pxs[2] + 0.3), pxs[2] + pw - 0.3), 3.1, w=1.25)
    arrow(s, pxs[0] + pw, 3.36, pxs[1], 3.36, w=1.5)
    arrow(s, pxs[1] + pw, 3.36, pxs[2], 3.36, w=1.5)
    shape(s, MSO_SHAPE.RECTANGLE, x0, 3.8, W_, 0.0, None, GREY, 1.0, dash=True)
    text(s, x0, 3.63, 1.0, 0.18, [[("PROCESSING", True, GREY)]], size=8)
    # outputs
    outs = [("trend", "Daily / weekly /\nmonthly index"), ("map", "Sector\nheatmaps"), ("stopwatch", "Lead-time\ncurves"),
            ("report", "Quality\nreport"), ("alert", "Surge\nalerts")]
    oxs = [x0 + 0.1 + i * 1.27 for i in range(5)]
    arrow(s, pxs[2] + pw / 2, 3.62, pxs[2] + pw / 2, 3.95, w=1.5)
    for (ic_, lab), x in zip(outs, oxs):
        icon(s, ic_, x + 0.36, 3.95, 0.46)
        text(s, x - 0.05, 4.42, 1.25, 0.44, [[(ln, True, INK)] for ln in lab.split("\n")][0:1] +
             [[(ln, False, INK)] for ln in lab.split("\n")][1:], size=9.5, align=PP_ALIGN.CENTER, space=0)
    shape(s, MSO_SHAPE.RECTANGLE, x0, 4.92, W_, 0.0, None, GREY, 1.0, dash=True)
    text(s, x0, 4.75, 1.0, 0.18, [[("OUTPUTS", True, GREY)]], size=8)
    # serve
    arrow(s, x0 + W_ / 2, 4.92, x0 + W_ / 2, 5.08, w=1.5)
    icon_pill(s, x0 + W_ / 2 - 1.55, 5.06, 3.1, 0.5, "Dashboard + API /api/v1", "plug", TEAL, None, 11.5, WHITE)
    finals = [("mospi", "MoSPI · RBI · DGCA", F_BLUE, BLUE), ("file", "Monthly PDF report", F_PURPLE, PURPLE),
              ("check", "Backtest: DGCA, MoSPI", F_GREEN, GREEN)]
    fw = 2.02
    for i, (ic_, lab, fill, edge) in enumerate(finals):
        x = x0 + i * (fw + 0.16)
        arrow(s, x0 + W_ / 2, 5.56, x + fw / 2, 5.78, w=1.25)
        icon_pill(s, x, 5.78, fw, 0.5, lab, ic_, fill, edge, 10)
    text(s, x0, 6.38, W_, 0.4, [[("Real fares enter only with a provenance record. Scheduled daily by GitHub Actions.", False, GREY)]],
         size=9.5, align=PP_ALIGN.CENTER)


# ------------------------------------------------------------------ slide 4
def slide4(s, M):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "FEASIBILITY AND VIABILITY")

    heading(s, 0.35, 1.13, 4.2, "Analysis of the feasibility of the idea", size=12.5)
    tiles = [("check", "Built and running", "The prototype runs end to end: collect, check, index, publish.", F_GREEN, GREEN),
             ("book", "Standard CPI method", "Jevons and Laspeyres, as set out in the ILO/IMF CPI Manual.", F_BLUE, BLUE),
             ("shield", "Lawful by design", "Site rules respected; OTA data through data-sharing agreements.", F_PURPLE, PURPLE),
             ("recycle", "Open source, low cost", "No licence fees; one scheduled job a day does the work.", F_ORANGE, ORANGE)]
    for i, (ic_, t, d, fill, edge) in enumerate(tiles):
        x, y = 0.35 + (i % 2) * 3.08, 1.55 + (i // 2) * 0.9
        shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, 3.0, 0.82, fill, edge, 1.25, 0.12)
        icon(s, ic_, x + 0.08, y + 0.14, 0.52)
        text(s, x + 0.66, y + 0.05, 2.3, 0.75, [[(t, True, edge)], [(d, False, INK)]], size=10.5, space=1,
             anchor=MSO_ANCHOR.MIDDLE)

    heading(s, 0.35, 3.45, 4.6, "Potential challenges and risks  ▸  strategies", size=12.5)
    risks = [("no", "Site blocks bots or shows a CAPTCHA", "Detect, log and pause for the day; never bypass"),
             ("puzzle", "A website changes its page", "One small adapter per site; the index still publishes"),
             ("chart_down", "A source goes offline", "Each site compared only with itself: no false jump"),
             ("warning", "Glitch prices (₹99 banners)", "Price band + outlier filter; sold-out is never ₹0"),
             ("lock", "Test data in official numbers", "Kept apart; real data admitted only with provenance")]
    for i, (ic_, r, st) in enumerate(risks):
        y = 3.88 + i * 0.6
        box(s, 0.35, y, 2.75, 0.5, [[(r, True, INK)]], F_PINK, size=10, radius=0.5, line=RED, lw=1.0,
            align=PP_ALIGN.LEFT, margin=0.5)
        icon(s, ic_, 0.4, y + 0.06, 0.38)
        arrow(s, 3.12, y + 0.25, 3.4, y + 0.25, color=GREY, w=1.75)
        box(s, 3.42, y, 2.93, 0.5, [[(st, False, INK)]], F_GREEN, size=10, radius=0.5, line=GREEN, lw=1.0,
            align=PP_ALIGN.LEFT, margin=0.12)

    heading(s, 6.75, 1.13, 5.0, "Viability: how AIRIS replaces today's method", size=12.5)
    pill(s, 8.35, 1.55, 2.0, 0.34, "Today (CPI airfare)", GREY, size=11)
    pill(s, 10.75, 1.55, 2.23, 0.34, "With AIRIS", GREEN, size=11)
    comp = [("calendar", "How often", "Once a month", "Every day"),
            ("globe", "Where prices come from", "Outlets and ticket offices*", "Online, where 90%+ are sold*"),
            ("stopwatch", "Booking time", "Not controlled", "5 fixed horizons, T+1 to T+45"),
            ("hourglass", "Delay to official figure", "12 to 42 days", "The next morning"),
            ("search", "Checking a number", "Not traceable", "Every fare kept, with its reason")]
    for i, (ic_, a, t, n) in enumerate(comp):
        y = 2.0 + i * 0.52
        icon(s, ic_, 6.75, y + 0.04, 0.36)
        text(s, 7.13, y, 1.22, 0.46, [[(a, True, NAVY)]], size=9.5, anchor=MSO_ANCHOR.MIDDLE)
        box(s, 8.35, y + 0.03, 2.0, 0.42, [[(t, False, INK)]], F_GREY, size=10, radius=0.3, line=None)
        arrow(s, 10.37, y + 0.24, 10.73, y + 0.24, color=ORANGE, w=2)
        box(s, 10.75, y + 0.03, 2.23, 0.42, [[(n, True, GREEN)]], F_GREEN, size=10, radius=0.3, line=GREEN, lw=0.75)
    text(s, 6.75, 4.62, 6.23, 0.2, [[("* SIH26056 problem statement. CPI release date: MoSPI press calendar (12th of each month).", False, GREY)]], size=8)

    heading(s, 6.75, 4.92, 3.3, "Adoption path for MoSPI", size=12.5)
    steps = [("1. Pilot", "30 days of live collection", NAVY), ("2. Backtest", "vs DGCA and MoSPI, errors published", BLUE),
             ("3. Parallel run", "beside the manual series, 6 to 12 months", TEAL), ("4. Switch", "becomes the CPI airfare input", GREEN)]
    for i, (h, d, c) in enumerate(steps):
        x = 6.75 + i * 1.56
        box(s, x, 5.36, 1.58, 0.46, [[(h, True, WHITE)]], c, size=11,
            kind=MSO_SHAPE.CHEVRON if i else MSO_SHAPE.PENTAGON, line=None)
        text(s, x + 0.05, 5.86, 1.45, 0.9, [[(d, False, INK)]], size=10, align=PP_ALIGN.CENTER)


# ------------------------------------------------------------------ slide 5
def slide5(s, M):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "IMPACT AND BENEFITS")
    heading(s, 0.35, 1.13, 4.3, "Potential impact on the target audience", size=12.5)

    def card(x, title, fill, edge, items, note):
        shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, 1.55, 6.2, 1.86, fill, edge, 1.5, 0.06)
        box(s, x, 1.55, 6.2, 0.36, [[(title, True, WHITE)]], edge, size=12, radius=0.3, line=None)
        for i, (ic_, big, small) in enumerate(items):
            cx = x + 0.1 + i * 2.02
            shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, cx, 1.98, 1.95, 1.2, WHITE, EDGE, 0.75, 0.1)
            icon(s, ic_, cx + 0.07, 2.03, 0.38)
            text(s, cx + 0.5, 2.0, 1.43, 0.42, [[(big, True, edge)]], size=17 if len(big) < 9 else 13.5,
                 anchor=MSO_ANCHOR.MIDDLE)
            text(s, cx + 0.07, 2.45, 1.83, 0.72, [[(small, False, INK)]], size=10)
        text(s, x + 0.1, 3.2, 6.0, 0.2, [[(note, False, GREY)]], size=8.5)

    card(0.35, "PROTOTYPE: measured today", F_BLUE, NAVY, [
        ("calendar", "Daily", "an index every day, plus weekly and monthly"),
        ("target", f"{M['rmse']:.2f} pts", "typical error against a known true index*"),
        ("shield", fmt_num(M["shift_airis"]), f"shift when a website drops out (plain average {fmt_num(M['shift_plain'])})*"),
    ], "* measured over 395 days of simulated fares, where the true answer is known")
    card(6.78, "NATIONAL SYSTEM: target", F_GREEN, GREEN, [
        ("sunrise", "Next day", "a fare change shows the next morning, not 12 to 42 days later"),
        ("plane", "5 + 6", "airlines and OTAs named in the PS, via data-sharing"),
        ("globe", "90%+", "of tickets: the online channel where they are sold"),
    ], "Targets for the national MoSPI deployment")

    heading(s, 0.35, 3.58, 5.4, "Beyond what the PS asks: extra capabilities we built", size=12.5)
    extras = [("target", "Margin of error", "Every daily value comes with its 95% range", F_BLUE, BLUE),
              ("shield", "Outage-proof", "A missing website does not move the index", F_PURPLE, PURPLE),
              ("map", "Price surface", "What booking late costs, route by route", F_ORANGE, ORANGE),
              ("search", "Audit trail", "Every fare kept, with the reason it was used or not", F_TEAL, TEAL),
              ("alert", "Surge alerts", "Unusual fare jumps flagged by route", F_PINK, RED),
              ("file", "Auto reports", "A monthly PDF report straight from the API", F_GREEN, GREEN)]
    ew = 2.03
    for i, (ic_, t, d, fill, edge) in enumerate(extras):
        x = 0.35 + i * (ew + 0.09)
        shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, 4.0, ew, 1.3, fill, edge, 1.25, 0.1)
        icon(s, ic_, x + (ew - 0.46) / 2, 4.05, 0.46)
        text(s, x + 0.05, 4.52, ew - 0.1, 0.26, [[(t, True, edge)]], size=11, align=PP_ALIGN.CENTER)
        text(s, x + 0.08, 4.78, ew - 0.16, 0.5, [[(d, False, INK)]], size=9.5, align=PP_ALIGN.CENTER)

    heading(s, 0.35, 5.46, 5.2, "Benefits: social, economic, environmental", size=12.5)
    bens = [("people", "Social", "Citizens get a public, explainable measure of what flying costs", F_BLUE, BLUE),
            ("bulb", "Economic", "MoSPI and RBI get early warning of fare shocks, at lower collection cost", F_ORANGE, ORANGE),
            ("leaf", "Environmental", "No field visits or paper forms for airfare prices", F_GREEN, GREEN)]
    for i, (ic_, t, d, fill, edge) in enumerate(bens):
        x = 0.35 + i * 3.02
        shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, 5.88, 2.94, 0.95, fill, edge, 1.25, 0.12)
        icon(s, ic_, x + 0.07, 5.98, 0.46)
        text(s, x + 0.58, 5.9, 2.3, 0.9, [[(t, True, edge)], [(d, False, INK)]], size=10, space=1, anchor=MSO_ANCHOR.MIDDLE)
    more = box(s, 9.55, 5.88, 3.43, 0.95, [[("More details  ▸", True, WHITE)], [("impact, method and roadmap (PDF)", False, WHITE)]],
               NAVY, size=14, radius=0.3, line=None)
    more.click_action.hyperlink.address = DETAILS_PDF
    more.text_frame.paragraphs[1].runs[0].font.size = Pt(10)


# ------------------------------------------------------------------ slide 6
def slide6(s):
    remove(by_name(s, "TextBox 8"))
    set_title(s, "RESEARCH AND REFERENCES")

    def refs(x, title, ic_, fill, edge, items):
        box(s, x, 1.15, 6.1, 0.4, [[(title, True, WHITE)]], edge, size=12.5, radius=0.5, line=None)
        icon(s, ic_, x + 0.05, 1.12, 0.44)
        y = 1.68
        for i, (bold, rest, url) in enumerate(items):
            box(s, x + 0.08, y + 0.03, 0.32, 0.32, [[(str(i + 1), True, WHITE)]], edge, size=11, kind=MSO_SHAPE.OVAL, line=None)
            parts = [(bold, True, INK), (rest, False, INK)]
            if url:
                parts += [("  ", False, INK), ("Open ▸", True, edge, url)]
            text(s, x + 0.52, y, 5.55, 0.62, [parts], size=11)
            y += 0.62

    refs(0.35, "Data and official sources", "cpi", F_BLUE, BLUE, [
        ("MoSPI eSankhyiki: ", "CPI airfare series, item 07.3.3.1.2.01", None),
        ("MoSPI CPI press release (Apr 2026): ", "CPI published on the 12th of each month", MOSPI_PR),
        ("Ministry of Civil Aviation (Jul 2026): ", "DGCA average fare on 72 sectors, +20.5%", DGCA_205),
        ("DGCA: ", "monthly domestic city-pair passenger traffic (route weights)", None)])
    refs(6.88, "Research and standards", "book", F_PURPLE, PURPLE, [
        ("ILO, IMF, OECD et al. (2004): ", "Consumer Price Index Manual, Theory and Practice", CPI_MANUAL),
        ("Cavallo and Rigobon (2016): ", "The Billion Prices Project, J. of Economic Perspectives 30(2)", BPP),
        ("Holt (1957, reprinted 2004): ", "trend smoothing, Int. J. of Forecasting 20(1)", None),
        ("Collection of Statistics Act, 2008 ", "and RFC 9309 (robots.txt): lawful collection", None)])

    gw, gh = 4.1, 2.56
    for i, (gif, cap, x) in enumerate([("gif1_index.gif", "The index, daily to monthly", 0.35),
                                       ("gif2_leadtime.gif", "Lead time and sector heatmap", 12.98 - gw)]):
        pic = s.shapes.add_picture(str(ASSETS / gif), Inches(x), Inches(4.2), width=Inches(gw), height=Inches(gh))
        pic.name = f"GIF {i + 1}"
        pic.line.color.rgb = EDGE
        pic.line.width = Pt(1.25)
        text(s, x, 4.2 + gh + 0.02, gw, 0.2, [[(f"▲ {cap}", True, GREY)]], size=9.5, align=PP_ALIGN.CENTER)
    lx, lw_ = 4.7, 3.93
    btns = [("video", "Prototype Video", RGBColor(0xE5, 0x3B, 0x3B), None),
            ("link", "GitHub Repository", RGBColor(0x5B, 0x6B, 0x76), GITHUB),
            ("book", "Methodology", BLUE, METHOD_MD),
            ("file", "Generated Report", TEAL, REPORT_PDF)]
    for i, (ic_, lab, fill, url) in enumerate(btns):
        y = 4.2 + i * 0.66
        sh = box(s, lx, y, lw_, 0.56, [[(lab, True, WHITE)]], fill, size=15, radius=0.5, line=INK, lw=1.25)
        sh.name = f"Link: {lab}"
        if url:
            sh.click_action.hyperlink.address = url
        icon(s, ic_, lx + 0.1, y + 0.06, 0.44)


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
