"""The 'More details' document linked from the deck (impact, method, roadmap).

    python docs/build_details.py     # -> docs/AIRIS_details.pdf

Three landscape pages. Figures are sourced exactly as in the deck:
MoSPI press calendar, the SIH26056 problem statement, DGCA / MoSPI series in
data/reference, and data/validation/recovery.json (simulated, labelled).
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
A = ROOT / "docs" / "deck_assets"
OUT = ROOT / "docs" / "AIRIS_details.pdf"


def uri(name):
    return (A / name).as_uri()


def build():
    r = json.loads((ROOT / "data" / "validation" / "recovery.json").read_text())
    m, st = r["matched"], r["outage_stress"]
    shift_a = "0.00" if abs(st["matched"]["outage_shift"]) < 0.005 else f"{st['matched']['outage_shift']:+.2f}"
    shift_p = f"{st['pooled']['outage_shift']:.2f}".replace("-", "−")

    css = """
@page { size: A4 landscape; margin: 0; }
* { box-sizing: border-box; }
body { margin: 0; font-family: 'IBM Plex Sans', Arial, sans-serif; color: #1b2430; }
.page { width: 297mm; height: 210mm; padding: 13mm 15mm; position: relative; page-break-after: always; overflow: hidden; }
.page:last-child { page-break-after: auto; }
.page > *:not(.band) { zoom: 1.17; }
.band { position: absolute; left: 0; right: 0; bottom: 0; height: 9mm; background: #1f6fb5; color: #fff;
        font-size: 10px; display: flex; align-items: center; justify-content: space-between; padding: 0 15mm; }
.eyebrow { font-size: 11px; letter-spacing: .12em; color: #d98a2b; font-weight: 700; text-transform: uppercase; }
h1 { font-size: 34px; margin: 4px 0 6px; color: #1f3a6e; line-height: 1.1; }
h2 { font-size: 22px; margin: 0 0 10px; color: #1f3a6e; }
.lead { font-size: 14.5px; color: #3b4755; max-width: 175mm; line-height: 1.5; }
.row { display: flex; gap: 12px; }
.card { flex: 1; border-radius: 14px; padding: 13px 15px; background: #f4f7fb; border: 1.5px solid #d9e3ef; }
.card img { width: 42px; height: 42px; float: left; margin: 0 10px 4px 0; }
.card h3 { border-left: 4px solid #E8871E; padding-left: 8px; margin: 2px 0 6px; font-size: 15px; color: #1f3a6e; }
.card p { margin: 0; font-size: 12.5px; line-height: 1.45; color: #3b4755; }
.big { font-size: 30px; font-weight: 700; color: #1f3a6e; line-height: 1.05; }
.vs { display: grid; grid-template-columns: 1fr 44px 1fr; gap: 0; align-items: stretch; margin-top: 12px; }
.today { background: #f1f1f1; border-radius: 14px; padding: 12px 16px; }
.airis { background: #e3f3e8; border-radius: 14px; padding: 12px 16px; border: 1.5px solid #9fd1ae; }
.today li, .airis li { font-size: 13px; margin: 5px 0; } .airis li b { color: #2e7d4f; }
.arrow { display: flex; align-items: center; justify-content: center; font-size: 30px; color: #d98a2b; font-weight: 700; }
.pill { display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 11px; font-weight: 700; }
.steps { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin: 10px 0 12px; }
.step { border-radius: 14px; padding: 12px 13px; color: #1b2430; }
.step img { width: 38px; height: 38px; } .step h3 { margin: 4px 0 3px; font-size: 14.5px; } .step p { margin: 0; font-size: 12px; line-height: 1.4; }
.shot { border: 1.5px solid #cfd8e3; border-radius: 10px; width: 100%; }
.cap { font-size: 10.5px; color: #6b7785; margin-top: 3px; }
.tiles { display: grid; grid-template-columns: repeat(3, 1fr); gap: 9px; }
.tile { border-radius: 12px; padding: 10px 12px; background: #fff; border: 1.5px solid #d9e3ef; }
.tile b { display: block; font-size: 22px; } .tile span { font-size: 11.5px; color: #3b4755; }
.chev { display: flex; gap: 0; margin-top: 8px; }
.chev div { flex: 1; color: #fff; padding: 10px 18px 10px 26px; font-weight: 700; font-size: 14px;
            clip-path: polygon(0 0, calc(100% - 16px) 0, 100% 50%, calc(100% - 16px) 100%, 0 100%, 16px 50%); }
.chev div:first-child { clip-path: polygon(0 0, calc(100% - 16px) 0, 100% 50%, calc(100% - 16px) 100%, 0 100%); padding-left: 16px; }
.chevtxt { display: flex; } .chevtxt p { flex: 1; font-size: 12px; margin: 6px 8px 0; color: #3b4755; }
.src { font-size: 10.5px; color: #3b4755; line-height: 1.5; } .src b { color: #1f3a6e; }
.note { font-size: 10.5px; color: #6b7785; }
"""
    ic = lambda n: ""  # noqa: E731  (no pictograms: plain, mature cards)

    page1 = f"""
<div class="page">
  <div class="eyebrow">AIRIS · SIH26056 · Team Alter Tides</div>
  <h1>A daily Airfare Price Index for India</h1>
  <div class="lead">Airfares change by the hour, but India's CPI measures them once a month, by hand, from a few outlets.
  AIRIS reads the fares Indians actually pay online, every day, and turns them into one official-grade index that can feed the CPI.</div>
  <div class="row" style="margin-top:14px">
    <div class="card">{ic('ticket')}<h3>Tickets are bought online</h3><p>Over 90% of domestic air tickets are sold through airline websites and travel aggregators, not ticket counters.</p></div>
    <div class="card">{ic('chart_down')}<h3>Fares swing within a day</h3><p>The same route can vary by 200 to 400% in a single day, depending on how far ahead it is booked.</p></div>
    <div class="card">{ic('hourglass')}<h3>The official figure lags</h3><p>CPI is published on the 12th of each month, so a fare change reaches it 12 to 42 days later.</p></div>
  </div>
  <div class="vs">
    <div class="today"><span class="pill" style="background:#ddd">TODAY (CPI airfare)</span><ul>
      <li>Collected by hand, once a month</li><li>From a limited set of outlets and ticket offices</li>
      <li>Booking time not controlled</li><li>One total price, no breakdown</li><li>Hard to trace a number back to its fares</li></ul></div>
    <div class="arrow"></div>
    <div class="airis"><span class="pill" style="background:#2e7d4f;color:#fff">WITH AIRIS</span><ul>
      <li><b>Every day</b>, automatically</li><li><b>The online channel</b> where tickets are actually sold</li>
      <li><b>5 fixed booking horizons</b>, 1 to 45 days ahead</li><li><b>Base fare split</b> from taxes, UDF and convenience fee</li>
      <li><b>Every fare kept</b>, with the reason it was used or not</li></ul></div>
  </div>
  <p class="note" style="margin-top:8px">Sources: SIH26056 problem statement (online share, daily swings); MoSPI CPI press release calendar (12th of each month).</p>
  <div class="band"><span>AIRIS · details</span><span>1 / 3</span></div>
</div>"""

    page2 = f"""
<div class="page">
  <div class="eyebrow">How it works</div>
  <h2>From a fare on a website to a number in the CPI</h2>
  <div class="steps">
    <div class="step" style="background:#dbe9fb">{ic('web')}<h3>1. Collect politely</h3><p>Every morning, 16 of the busiest routes at 5 booking horizons. robots.txt and site terms checked first; a CAPTCHA is detected, never solved.</p></div>
    <div class="step" style="background:#fdf1dc">{ic('broom')}<h3>2. Check every fare</h3><p>Seven checks: sold out, cancelled, unreadable, implausible, broken price split, duplicate, statistical outlier. Nothing is deleted.</p></div>
    <div class="step" style="background:#e3f3e8">{ic('scale')}<h3>3. Compare like with like</h3><p>Each fare is compared with its own past price (same route, horizon and website), then routes are weighted by how many people fly them.</p></div>
    <div class="step" style="background:#efe6fb">{ic('trend')}<h3>4. Publish</h3><p>Daily, weekly and monthly index with a 95% margin of error, on a dashboard and an API for MoSPI, RBI and analysts.</p></div>
  </div>
  <div class="row" style="align-items:flex-start">
    <div style="flex:1.45"><img class="shot" src="{uri('validation_panel.png')}"><div class="cap">The prototype's validation screen: the method recovers a known true index, and ignores a website going offline.</div></div>
    <div style="flex:1">
      <div class="tiles" style="grid-template-columns:1fr 1fr">
        <div class="tile"><b style="color:#1f3a6e">{m['rmse']:.2f} pts</b><span>typical error against a known true index, over {m['n_days']} days</span></div>
        <div class="tile"><b style="color:#1f3a6e">{m['correlation']:.4f}</b><span>correlation with the known truth</span></div>
        <div class="tile"><b style="color:#2e7d4f">{shift_a}</b><span>index shift when a whole website drops out</span></div>
        <div class="tile"><b style="color:#b43a2e">{shift_p}</b><span>shift for a plain average in the same test</span></div>
      </div>
      <p class="note" style="margin-top:8px">Measured on the prototype using 395 days of simulated fares, where the true answer is known in advance.
      The method follows the ILO/IMF CPI Manual: Jevons at the elementary level, Laspeyres-type weights above.</p>
    </div>
  </div>
  <div class="band"><span>AIRIS · details</span><span>2 / 3</span></div>
</div>"""

    page3 = f"""
<div class="page">
  <div class="eyebrow">Impact and roadmap</div>
  <h2>Who gains, and how AIRIS becomes part of the CPI</h2>
  <div class="row">
    <div class="card">{ic('mospi')}<h3>MoSPI / NSO</h3><p>A timelier, auditable input for the CPI airfare item, with every movement traceable to routes and fares.</p></div>
    <div class="card">{ic('trend')}<h3>RBI</h3><p>An earlier read on a volatile transport price that feeds inflation expectations.</p></div>
    <div class="card">{ic('plane')}<h3>DGCA / MoCA</h3><p>A route-level view of fares and of what travellers pay for booking late.</p></div>
    <div class="card">{ic('people')}<h3>Citizens</h3><p>A public, explainable measure of what flying costs, month after month.</p></div>
  </div>
  <div class="tiles" style="margin-top:12px">
    <div class="tile" style="background:#e3f3e8"><b style="color:#2e7d4f"> Environmental</b><span>No field visits or paper forms for airfare prices.</span></div>
    <div class="tile" style="background:#fdf1dc"><b style="color:#c76e12"> Economic</b><span>Early warning of fare shocks; lower cost of collection.</span></div>
    <div class="tile" style="background:#dbe9fb"><b style="color:#1f3a6e"> Social</b><span>Transparent inflation evidence and fair scrutiny of fare surges.</span></div>
  </div>
  <h2 style="margin-top:16px;font-size:18px">Adoption path for MoSPI</h2>
  <div class="chev"><div style="background:#1f3a6e">1. Pilot</div><div style="background:#2f6fb5">2. Backtest</div><div style="background:#3b8fc9">3. Parallel run</div><div style="background:#2e7d4f">4. Switch</div></div>
  <div class="chevtxt"><p>30 days of live collection on the 16-route basket.</p><p>Compare with DGCA average fares and the MoSPI CPI airfare item; publish the errors.</p>
  <p>The index runs beside the manual series for 6 to 12 months.</p><p>It becomes the CPI airfare input; field staff move to verification.</p></div>
  <div class="row" style="margin-top:14px">
    <div class="card" style="background:#fffbe6;border-color:#eadb8a"><h3> Public benchmarks already line up</h3><p>Between March 2025 and June 2026, DGCA reported average fares on 72 sectors up 20.5%, and the MoSPI CPI airfare item rose 19.84%. The backtest compares AIRIS with exactly these series.</p></div>
    <div class="card" style="background:#fff"><div class="src"><b>Sources.</b> MoSPI eSankhyiki, CPI airfare item 07.3.3.1.2.01 · DGCA monthly city-pair traffic ·
      Ministry of Civil Aviation reply (July 2026) · MoSPI CPI press release, April 2026 · ILO/IMF/OECD et al. (2004) CPI Manual ·
      Cavallo and Rigobon (2016), J. of Economic Perspectives 30(2) · Collection of Statistics Act, 2008.</div></div>
  </div>
  <div class="band"><span>AIRIS · details · github.com/devvedub07/airis-airfare-price-index</span><span>3 / 3</span></div>
</div>"""

    html = f"<!doctype html><html><head><meta charset='utf-8'><style>{css}</style></head><body>{page1}{page2}{page3}</body></html>"
    tmp = OUT.with_suffix(".html")
    tmp.write_text(html, encoding="utf-8")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.goto(tmp.as_uri())
        pg.wait_for_timeout(600)
        pg.pdf(path=str(OUT), width="297mm", height="210mm", print_background=True)
        b.close()
    tmp.unlink()
    print("wrote", OUT)


if __name__ == "__main__":
    build()
