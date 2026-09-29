"""Deck diagrams, drawn as SVG and rendered to print-resolution PNGs.

    python docs/build_diagrams.py        # -> docs/deck_assets/diagrams/*.png

Each diagram is laid out on a fixed grid (200 px per slide inch) that matches
the exact box it fills on its slide, so text sizes in the image equal point
sizes on the slide and nothing is stretched. Icons are simple line drawings
defined below; no emoji or brand logos.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "deck_assets" / "diagrams"
PX = 200                       # pixels per slide inch; 1 pt = 200/72 px

# ---- one palette for the whole deck -------------------------------------
NAVY, BLUE, SKY, PALE = "#1F3A6E", "#2F6FB5", "#DCEAF8", "#F2F6FB"
INK, GREY, LINE, LGREY = "#1B2430", "#5F6B7A", "#44505E", "#E9EDF2"
SAFFRON, SAFF_L = "#E8871E", "#FCEBD4"
GREEN, GREEN_L = "#2E7D4F", "#DDF1E4"
AMBER, AMBER_L = "#C77A12", "#FCE9CE"
RED, PINK = "#B83227", "#FADBE2"
YEL, YEL_E = "#FFF3B8", "#C9A227"
FONT = "Arial, 'Liberation Sans', sans-serif"


def pt(p):
    return p * PX / 72


# ---------------------------------------------------------------- primitives
class Svg:
    def __init__(self, w_in, h_in):
        self.W, self.H = round(w_in * PX), round(h_in * PX)
        self.parts = []

    def add(self, s):
        self.parts.append(s)

    def rect(self, x, y, w, h, fill, stroke=None, rx=14, sw=2.5, dash=None):
        st = f'stroke="{stroke}" stroke-width="{sw}"' if stroke else 'stroke="none"'
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" {st}{d}/>')

    def text(self, x, y, s, size, weight=400, fill=INK, anchor="middle"):
        self.add(f'<text x="{x}" y="{y}" font-size="{size:.1f}" font-weight="{weight}" fill="{fill}" '
                 f'text-anchor="{anchor}" font-family="{FONT}">{s}</text>')

    def lines(self, x, y, rows, anchor="middle", gap=1.22):
        """rows: [(text, size_pt, weight, colour)]"""
        for t, size, weight, col in rows:
            y += pt(size)
            self.text(x, y, t, pt(size), weight, col, anchor)
            y += pt(size) * (gap - 1)

    def label_box(self, x, y, w, h, rows, fill, stroke, rx=14, sw=2.5):
        self.rect(x, y, w, h, fill, stroke, rx, sw)
        total = sum(pt(s) * 1.22 for _, s, _, _ in rows) - sum(pt(s) * 0.22 for _, s, _, _ in rows[-1:])
        self.lines(x + w / 2, y + (h - total) / 2 - pt(rows[0][1]) * 0.12, rows)

    def arrow(self, pts, col=LINE, sw=3, dash=None, head=True):
        d = " ".join(f"{a:.1f},{b:.1f}" for a, b in pts)
        m = f' marker-end="url(#ah{col[1:]})"' if head else ""
        ds = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<polyline points="{d}" fill="none" stroke="{col}" stroke-width="{sw}" '
                 f'stroke-linejoin="round"{ds}{m}/>')
        self._markers.add(col)

    _markers: set = set()

    def dotted(self, y, x1=0, x2=None):
        self.add(f'<line x1="{x1}" y1="{y}" x2="{x2 or self.W}" y2="{y}" stroke="#8C96A3" '
                 f'stroke-width="2.5" stroke-dasharray="3 7" stroke-linecap="round"/>')

    def icon(self, name, cx, cy, size, col=NAVY):
        s = size / 24
        self.add(f'<g transform="translate({cx - size / 2:.1f},{cy - size / 2:.1f}) scale({s:.3f})" '
                 f'fill="none" stroke="{col}" stroke-width="{1.7:.2f}" stroke-linecap="round" '
                 f'stroke-linejoin="round">{ICONS[name]}</g>')

    def svg(self):
        marks = "".join(
            f'<marker id="ah{c[1:]}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5.5" markerHeight="5.5" '
            f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>'
            for c in self._markers)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.W}" height="{self.H}" '
                f'viewBox="0 0 {self.W} {self.H}"><defs>{marks}</defs>{"".join(self.parts)}</svg>')


# simple line icons on a 24 x 24 grid
ICONS = {
    "globe": '<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18M4.5 7.5h15M4.5 16.5h15"/>',
    "feed": '<rect x="5" y="3" width="12" height="15" rx="1.5"/><path d="M8 7h6M8 10h6M8 13h4"/><path d="M8 21h11a1 1 0 0 0 1-1V7"/>',
    "plane": '<path d="M21 15.5 13.5 11V4.5a1.5 1.5 0 0 0-3 0V11L3 15.5v2l7.5-2.3V19l-2 1.5V22l3.5-1 3.5 1v-1.5l-2-1.5v-3.8l7.5 2.3z"/>',
    "list": '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V2.8h6V4"/><path d="M8.5 9.5h1M11.5 9.5h4M8.5 13h1M11.5 13h4M8.5 16.5h1M11.5 16.5h4"/>',
    "trend": '<path d="M3 20h18"/><path d="M4 16l5-5 4 3 7-7"/><path d="M15 7h5v5"/>',
    "grid": '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18M15 3v18M3 9h18M3 15h18"/><rect x="9" y="9" width="6" height="6" fill="#1F3A6E" stroke="none" opacity=".35"/><rect x="15" y="3" width="6" height="6" fill="#1F3A6E" stroke="none" opacity=".6"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "report": '<path d="M6 2.5h8l4.5 4.5v14.5H6z"/><path d="M14 2.5V7h4.5"/><path d="M9 17v-3M12 17v-6M15 17v-4"/>',
    "alert": '<path d="M12 3.5 2.5 20h19z"/><path d="M12 10v4.5M12 17.2v.3"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.7 2.7L16.5 9.5"/>',
    "airis": '<path d="M4 18l5-5 3.5 3 7.5-8"/><path d="M15 8h5v5"/>',
}


def render(svg: Svg, name: str):
    from playwright.sync_api import sync_playwright
    OUT.mkdir(parents=True, exist_ok=True)
    html = f"<html><body style='margin:0;background:transparent'>{svg.svg()}</body></html>"
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": svg.W, "height": svg.H}, device_scale_factor=2)
        pg.set_content(html)
        pg.wait_for_timeout(200)
        pg.locator("svg").screenshot(path=str(OUT / f"{name}.png"), omit_background=True)
        b.close()
    print("diagram", name, f"{svg.W}x{svg.H}px")


# ---------------------------------------------------------------- workflow
def workflow():
    """Slide 2. Three stages, snaking; reject paths drop diagonally so every arrow shows."""
    g = Svg(12.63, 2.9)
    W, H = 420, 104
    cols = [44 + i * (W + 262) for i in range(4)]
    rows = [34, 252, 470]
    stage = [(BLUE, SKY), (AMBER, AMBER_L), (GREEN, GREEN_L)]

    def node(c, r, title, sub, s, shape="box"):
        x, y = cols[c], rows[r]
        edge, fill = stage[s]
        if shape == "oval":
            g.add(f'<rect x="{x}" y="{y}" width="{W}" height="{H}" rx="{H/2}" fill="{fill}" stroke="{edge}" stroke-width="3"/>')
        elif shape == "db":
            e = 16
            g.add(f'<path d="M{x},{y+e} v{H-2*e} a{W/2},{e} 0 0 0 {W},0 v{-(H-2*e)}" fill="{fill}" stroke="{edge}" stroke-width="3"/>'
                  f'<ellipse cx="{x+W/2}" cy="{y+e}" rx="{W/2}" ry="{e}" fill="{fill}" stroke="{edge}" stroke-width="3"/>')
        else:
            g.rect(x, y, W, H, fill, edge, 18, 3)
        yy = y + (10 if shape == "db" else 0)
        g.lines(x + W / 2, yy + 17, [(title, 12, 700, INK), (sub, 9.5, 400, GREY)])

    def diamond(c, r, title, sub):
        cx, cy = cols[c] + W / 2, rows[r] + H / 2
        w, h = 390, 156
        g.add(f'<polygon points="{cx},{cy-h/2} {cx+w/2},{cy} {cx},{cy+h/2} {cx-w/2},{cy}" fill="{YEL}" stroke="{YEL_E}" stroke-width="3"/>')
        g.lines(cx, cy - (26 if sub else 14), [(title, 11.5, 700, INK)] + ([(sub, 8.5, 400, GREY)] if sub else []))
        return cx, cy, w, h

    def reject(cx, cy, w, h, label):
        # leaves the diamond's lower-right edge and runs diagonally into the gap
        sx, sy = cx + w / 4, cy + h / 4
        bx, by, bw, bh = cx + 140, cy + h / 2 + 16, 360, 48
        g.arrow([(sx, sy), (bx + 30, by + 2)], RED, 3)
        g.rect(bx, by, bw, bh, PINK, RED, 24, 2.5)
        g.add(f'<text x="{bx + bw/2}" y="{by + 32}" font-size="{pt(9.5):.1f}" text-anchor="middle" font-family="{FONT}">'
              f'<tspan font-weight="700" fill="{RED}">No: </tspan><tspan fill="{INK}" font-weight="700">{label}</tspan></text>')
        g.text(sx + 8, sy + 44, "no", pt(9), 700, RED, "start")

    mid = [r + H / 2 for r in rows]
    # stage 1
    node(0, 0, "Every morning", "scheduled daily run", 0, "oval")
    node(1, 0, "Fare sources", "airline websites · DGCA · PSD", 0)
    d1 = diamond(2, 0, "Allowed?", "robots.txt · terms")
    node(3, 0, "Collect fares", "16 routes × 5 booking horizons", 0)
    g.arrow([(cols[0] + W, mid[0]), (cols[1] - 4, mid[0])])
    g.arrow([(cols[1] + W, mid[0]), (d1[0] - d1[2] / 2 - 4, mid[0])])
    g.arrow([(d1[0] + d1[2] / 2, mid[0]), (cols[3] - 4, mid[0])])
    g.text(d1[0] + d1[2] / 2 + 40, mid[0] - 14, "yes", pt(9.5), 700, GREEN)
    reject(*d1, "skip the site, log it")
    # stage 2 (right to left)
    g.arrow([(cols[3] + W / 2, rows[0] + H), (cols[3] + W / 2, rows[1] - 4)])
    node(3, 1, "Clean &amp; check", "7 checks on every fare", 1)
    d2 = diamond(2, 1, "Usable?", "")
    node(1, 1, "Compare like with like", "each fare vs its own past price", 1)
    node(0, 1, "Weight by travellers", "DGCA or PSD route weights", 1)
    g.arrow([(cols[3], mid[1]), (d2[0] + d2[2] / 2 + 4, mid[1])])
    g.arrow([(d2[0] - d2[2] / 2, mid[1]), (cols[1] + W + 4, mid[1])])
    g.arrow([(cols[1], mid[1]), (cols[0] + W + 4, mid[1])])
    g.text(d2[0] - d2[2] / 2 - 44, mid[1] - 14, "yes", pt(9.5), 700, GREEN)
    reject(*d2, "kept, with its reason")
    # stage 3
    g.arrow([(cols[0] + W / 2, rows[1] + H), (cols[0] + W / 2, rows[2] - 4)])
    node(0, 2, "Index + margin of error", "daily · weekly · monthly", 2)
    node(1, 2, "Index history", "every fare kept, with reasons", 2, "db")
    node(2, 2, "Dashboard &amp; API", "charts · heatmaps · reports", 2)
    node(3, 2, "MoSPI · RBI · DGCA", "CPI airfare input", 2, "oval")
    for c in range(3):
        g.arrow([(cols[c] + W, mid[2]), (cols[c + 1] - 4, mid[2])])
    # stage badges
    for (edge, _), (c, r), n in zip(stage, [(0, 0), (3, 1), (0, 2)], "123"):
        x, y = cols[c], rows[r]
        g.add(f'<circle cx="{x + 8}" cy="{y + 6}" r="25" fill="{edge}" stroke="#fff" stroke-width="4"/>')
        g.text(x + 8, y + 16, n, pt(12), 700, "#fff")
    render(g, "workflow")


# ---------------------------------------------------------------- architecture
def architecture():
    """Slide 3. Actors, inputs, processing, outputs, delivery; dotted layers."""
    g = Svg(6.43, 5.14)
    W = g.W
    cx = W / 2
    # system
    g.add(f'<circle cx="{cx}" cy="48" r="36" fill="{NAVY}"/>')
    g.icon("airis", cx, 48, 44, "#fff")
    g.text(cx, 112, "AIRIS", pt(11), 700, NAVY)
    g.text(cx, 136, "daily Airfare Price Index", pt(8.5), 400, GREY)
    # actors
    g.arrow([(cx, 146), (cx, 158), (300, 158), (300, 176)])
    g.arrow([(cx, 158), (1015, 158), (1015, 176)], head=True)
    g.rect(150, 178, 300, 50, SKY, BLUE, 25, 2.5)
    g.text(300, 211, "Daily collection job", pt(9.5), 700, NAVY)
    g.rect(800, 178, 430, 50, SKY, BLUE, 25, 2.5)
    g.text(1015, 210, "Analyst: MoSPI · RBI · DGCA", pt(9), 700, NAVY)
    # inputs
    ins = [("globe", "Airline websites", 130), ("feed", "Licensed OTA feeds", 400),
           ("plane", "DGCA traffic", 790), ("list", "PSD basket", 1060)]
    g.arrow([(300, 228), (300, 246), (130, 246), (130, 262)])
    g.arrow([(300, 246), (400, 246), (400, 262)])
    g.arrow([(1060, 228), (1060, 262)])
    g.text(1072, 252, "uploads", pt(8), 400, GREY, "start")
    for ic, lab, x in ins:
        g.icon(ic, x, 290, 50)
        g.text(x, 344, lab, pt(9), 700, INK)
    g.text(790 + 34, 297, "reference", pt(7.5), 400, GREY, "start")
    g.dotted(386)
    # processing
    procs = [("Policy check", "robots.txt · terms", 22), ("Collectors", "Playwright browser", 344),
             ("Cleaning", "7 checks", 666), ("Index engine", "Jevons → Laspeyres", 988)]
    pw, py, ph = 276, 410, 72
    for t, s, x in procs:
        g.label_box(x, py, pw, ph, [(t, 10, 700, INK), (s, 8.5, 400, GREY)], GREEN_L, GREEN, 36, 2.5)
    for i in range(3):
        g.arrow([(procs[i][2] + pw, py + ph / 2), (procs[i + 1][2] - 3, py + ph / 2)])
    g.arrow([(130, 356), (150, py - 3)])
    g.arrow([(400, 356), (470, py - 3)])
    g.arrow([(790, 358), (1060, py - 3)])
    g.arrow([(1060, 356), (1100, py - 3)])
    g.dotted(506)
    # outputs
    outs = [("trend", "Daily · weekly ·", "monthly index"), ("grid", "Sector", "heatmaps"), ("clock", "Lead-time", "curves"),
            ("report", "Data-quality", "report"), ("alert", "Surge", "alerts"), ("check", "Backtest vs", "DGCA · MoSPI")]
    ox = [W * (i + 0.5) / 6 for i in range(6)]
    g.arrow([(1105, py + ph), (1105, 522)], head=False)
    g.arrow([(ox[0], 522), (ox[-1], 522)], head=False)
    for x in ox:
        g.arrow([(x, 522), (x, 540)])
    for (ic, a, b), x in zip(outs, ox):
        g.icon(ic, x, 568, 48)
        g.lines(x, 596, [(a, 8.5, 700, INK), (b, 8.5, 700, INK)])
    g.dotted(668)
    # delivery
    for x in ox:
        g.arrow([(x, 650), (x, 686)], head=False)
    g.arrow([(ox[0], 686), (ox[-1], 686)], head=False)
    g.arrow([(cx, 686), (cx, 708)])
    g.rect(cx - 240, 710, 480, 58, NAVY, None, 29)
    g.text(cx, 748, "Dashboard + API  /api/v1", pt(10.5), 700, "#fff")
    outs2 = [("CSV / JSON export", 200), ("Monthly PDF report", cx), ("Analyst review", W - 200)]
    g.arrow([(cx, 768), (cx, 790)], head=False)
    g.arrow([(200, 790), (W - 200, 790)], head=False)
    for t, x in outs2:
        g.arrow([(x, 790), (x, 806)])
        g.rect(x - 175, 808, 350, 54, SKY, BLUE, 27, 2.5)
        g.text(x, 843, t, pt(9.5), 700, NAVY)
    for t, x in outs2:
        g.arrow([(x, 862), (x, 884)], head=False)
    g.arrow([(200, 884), (W - 200, 884)], head=False)
    g.arrow([(cx, 884), (cx, 906)])
    g.rect(cx - 250, 908, 500, 62, SAFFRON, None, 31)
    g.icon("check", cx - 205, 939, 40, "#fff")
    g.text(cx + 20, 948, "CPI airfare input for MoSPI", pt(10.5), 700, "#fff")
    g.text(cx, 1010, "Real fares enter only with a provenance record · scheduled daily by GitHub Actions",
           pt(8), 400, GREY)
    render(g, "architecture")


# ---------------------------------------------------------------- tech stack
def techstack():
    """Slide 3, lower left. Every tool actually used, grouped by job."""
    g = Svg(6.0, 2.28)
    groups = [
        ("Collection", [("Python", "core language"), ("Playwright", "headless browser"), ("httpx · pypdf", "HTTP, PDF fare sheets"),
                        ("BeautifulSoup · lxml", "page parsing")]),
        ("Index maths", [("pandas", "fare tables"), ("NumPy", "Jevons · Laspeyres · errors"), ("SQLAlchemy", "data access")]),
        ("API &amp; storage", [("FastAPI · Uvicorn", "REST API /api/v1"), ("SQLite", "prototype store"), ("PostgreSQL", "national scale")]),
        ("Dashboard", [("React 18 · Router", "9 screens"), ("Recharts", "charts, heatmaps"), ("Vite · Axios", "build, API calls")]),
        ("Automation, QA", [("GitHub Actions", "daily job + CI"), ("pytest", "backend tests"), ("vitest", "UI tests")]),
    ]
    rh, gap, lw = 80, 11, 250
    for i, (grp, tools) in enumerate(groups):
        y = i * (rh + gap)
        g.rect(0, y, lw, rh, NAVY, None, 12)
        g.text(lw / 2, y + rh / 2 + pt(9.5) * 0.35, grp, pt(9.5), 700, "#fff")
        n = len(tools)
        avail = g.W - lw - 14
        widths = [max(len(t) * 1.05, len(r) * 0.92, 13) for t, r in tools]
        x = lw + 14
        for (t, r), w0 in zip(tools, widths):
            w = (avail - (n - 1) * 10) * w0 / sum(widths)
            g.rect(x, y, w, rh, PALE, "#C9D6E6", 12, 2)
            g.add(f'<rect x="{x}" y="{y}" width="7" height="{rh}" rx="3" fill="{SAFFRON}"/>')
            g.lines(x + w / 2 + 3, y + 12, [(t, 10, 700, NAVY), (r, 8.5, 400, GREY)])
            x += w + 10
    render(g, "techstack")


# ---------------------------------------------------------------- risks
def risks():
    """Slide 4, lower left. Risk -> strategy pairs."""
    g = Svg(6.05, 2.92)
    rows = [("Site blocks bots|or shows a CAPTCHA", "Detect, log and pause that site for the day. Never bypass; OTAs join through data-sharing."),
            ("A website|redesigns its page", "One small adapter per site; failures are logged and the index still publishes."),
            ("A source goes offline", "Each site is compared only with itself, so losing one changes coverage, not the price level."),
            ("Glitch prices|(a ₹99 banner)", "Price band and a robust outlier filter; a sold-out seat is recorded as missing, never ₹0."),
            ("Test data reaching|official numbers", "Simulated and real data are kept apart; real data needs a provenance record.")]
    rh, gap, lw = 100, 16, 440
    for i, (r, s) in enumerate(rows):
        y = i * (rh + gap)
        g.rect(0, y, lw, rh, "#FBE9EA", "#E3B4B8", 14, 2)
        g.add(f'<rect x="0" y="{y}" width="9" height="{rh}" rx="4" fill="{RED}"/>')
        a, b = (r.split("|") + [""])[:2]
        g.lines(lw / 2 + 4, y + (rh - (pt(10.5) * 2.2 if b else pt(10.5))) / 2 - 4,
                [(a, 10.5, 700, INK)] + ([(b, 10.5, 700, INK)] if b else []))
        g.arrow([(lw + 8, y + rh / 2), (lw + 56, y + rh / 2)], SAFFRON, 4)
        sx = lw + 64
        g.rect(sx, y, g.W - sx, rh, SKY, "#B7CDE8", 14, 2)
        # wrap the strategy onto two lines
        words = s.split(" ")
        cut, line1 = 0, ""
        for i2, wd in enumerate(words):
            if len(line1) + len(wd) > 48:
                cut = i2
                break
            line1 += (" " if line1 else "") + wd
        line2 = " ".join(words[cut:]) if cut else ""
        g.lines(sx + 22, y + (rh - pt(10) * 2.3) / 2 - 2, [(line1, 10, 400, INK), (line2, 10, 400, INK)], anchor="start")
    render(g, "risks")


# ---------------------------------------------------------------- viability
def viability():
    """Slide 4, right. Today's CPI airfare collection vs AIRIS."""
    g = Svg(6.23, 2.96)
    lw, tw, aw = 250, 385, 70
    ax = lw + tw + aw + 10
    g.rect(lw + 10, 0, tw, 54, GREY, None, 27)
    g.text(lw + 10 + tw / 2, 36, "Today (CPI airfare)", pt(10.5), 700, "#fff")
    g.rect(ax, 0, g.W - ax, 54, NAVY, None, 27)
    g.text(ax + (g.W - ax) / 2, 36, "With AIRIS", pt(10.5), 700, "#fff")
    rows = [("How often", "Once a month", "Every day"),
            ("Where prices come from", "Outlets and ticket offices*", "Online, where 90%+ are sold*"),
            ("Booking time", "Not controlled", "5 fixed horizons, T+1 to T+45"),
            ("Delay to official figure", "12 to 42 days", "The next morning"),
            ("Checking a number", "Not traceable", "Every fare kept, with its reason")]
    rh, gap = 88, 14
    for i, (a, t, n) in enumerate(rows):
        y = 70 + i * (rh + gap)
        wa = a.split(" ")
        la = [(" ".join(wa[:2]), 10, 700, NAVY), (" ".join(wa[2:]), 10, 700, NAVY)] if len(a) > 14 else [(a, 10, 700, NAVY)]
        g.lines(0, y + (rh - pt(10) * (2.25 if len(la) == 2 else 1)) / 2 - 3, la, anchor="start")
        g.rect(lw + 10, y, tw, rh, LGREY, None, 14)
        g.text(lw + 10 + tw / 2, y + rh / 2 + 10, t, pt(10), 400, INK)
        g.arrow([(lw + tw + 18, y + rh / 2), (ax - 8, y + rh / 2)], SAFFRON, 4)
        g.rect(ax, y, g.W - ax, rh, SKY, BLUE, 14, 2.5)
        g.text(ax + (g.W - ax) / 2, y + rh / 2 + 10, n, pt(10), 700, NAVY)
    render(g, "viability")


def adoption():
    """Slide 4, lower right. Four-step path; the last step is the highlight."""
    g = Svg(6.23, 1.02)
    steps = [("1. Pilot", "30 days of live", "collection, 16 routes", NAVY),
             ("2. Backtest", "vs DGCA and MoSPI;", "errors published", BLUE),
             ("3. Parallel run", "beside the manual", "series, 6 to 12 months", "#4A8BCB"),
             ("4. Switch", "becomes the CPI", "airfare input", SAFFRON)]
    n, h, tip = 4, 90, 34
    w = (g.W + (n - 1) * (tip - 8)) / n
    for i, (t, a, b, c) in enumerate(steps):
        x = i * (w - tip + 8)
        left = f"{x},0 {x + tip},{h / 2} {x},{h}" if i else f"{x},0 {x},{h}"
        pts = f"{x},0 {x + w - tip},0 {x + w},{h / 2} {x + w - tip},{h} {x},{h} " + (f"{x + tip},{h / 2}" if i else "")
        g.add(f'<polygon points="{pts}" fill="{c}"/>')
        g.text(x + w / 2 + (8 if i else -6), h / 2 + 13, t, pt(11.5), 700, "#fff")
        g.lines(x + w / 2, h + 14, [(a, 9.5, 400, INK), (b, 9.5, 400, INK)])
    render(g, "adoption")


if __name__ == "__main__":
    workflow(); architecture(); techstack(); risks(); viability(); adoption()
