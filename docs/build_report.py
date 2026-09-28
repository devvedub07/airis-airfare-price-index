"""Generate the monthly Airfare Price Index report as a designed PDF.

    python docs/build_report.py            # -> docs/reports/AIRIS_monthly_report_sample.pdf

Every number is read from the running index (through the same API the
dashboard uses), so the report cannot drift from the published series.
The bundled database holds simulated demo fares; the report says so.
"""

from __future__ import annotations

import sys
import warnings
from datetime import date
from pathlib import Path

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from backend.main import app  # noqa: E402

OUT = ROOT / "docs" / "reports" / "AIRIS_monthly_report_sample.pdf"


def svg_line(points, w=720, h=210, color="#1f3a6e", band=None, base=100):
    ys = [p for p in points if p is not None]
    if band:
        ys += [b for pair in band for b in pair if b is not None]
    lo, hi = min(ys) - 2, max(ys) + 2
    X = lambda i: 40 + i * (w - 50) / max(1, len(points) - 1)  # noqa: E731
    Y = lambda v: 10 + (hi - v) * (h - 40) / (hi - lo)  # noqa: E731
    out = [f'<svg viewBox="0 0 {w} {h}" width="100%"><g font-size="10" fill="#666">']
    for t in range(int(lo // 10 * 10), int(hi) + 1, 10):
        if lo <= t <= hi:
            out.append(f'<line x1="40" x2="{w-10}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" stroke="#e6e6e6"/>'
                       f'<text x="4" y="{Y(t)+3:.1f}">{t}</text>')
    out.append("</g>")
    if lo <= base <= hi:
        out.append(f'<line x1="40" x2="{w-10}" y1="{Y(base):.1f}" y2="{Y(base):.1f}" stroke="#999" stroke-dasharray="4 3"/>')
    if band:
        up = " ".join(f"{X(i):.1f},{Y(b[1]):.1f}" for i, b in enumerate(band) if b[1] is not None)
        dn = " ".join(f"{X(i):.1f},{Y(b[0]):.1f}" for i, b in reversed(list(enumerate(band))) if b[0] is not None)
        out.append(f'<polygon points="{up} {dn}" fill="#3b5b73" opacity=".15"/>')
    pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(points) if v is not None)
    out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.2"/></svg>')
    return "".join(out)


def build():
    c = TestClient(app)
    nat = c.get("/api/index/national").json()
    mon = c.get("/api/index/monthly").json()["series"]
    lt = c.get("/api/lead-time").json()
    q = c.get("/api/quality").json()
    basket = {r["code"]: f'{r["origin_city"]} → {r["destination_city"]}' for r in c.get("/api/basket").json()["basket"]}

    L = nat["latest"]
    last90 = nat["series"][-90:]
    seven = [s.get("index_7d") for s in last90]
    band = [(s.get("ci_low"), s.get("ci_high")) for s in last90]
    months = mon[-13:]
    mrows = "".join(
        f"<tr><td>{date.fromisoformat(m['date']).strftime('%b %Y')}</td><td class=n>{m['index_value']:.1f}</td>"
        f"<td class=n>{'' if m['change_pct'] is None else f'{m['change_pct']:+.2f}%'}</td>"
        f"<td class=n>{'' if m.get('yoy_pct') is None else f'{m['yoy_pct']:+.2f}%'}</td></tr>" for m in months)
    moves = "".join(
        f"<tr><td>{c_['label']}</td><td class=n>{c_['weight']*100:.1f}%</td>"
        f"<td class=n style='color:{'#b43a2e' if c_['contribution']>0 else '#2e7d4f'}'>{c_['contribution']:+.2f}</td></tr>"
        for c_ in nat["contributions"][:8])
    wins = "".join(
        f"<div class=bar><span>T+{w['days_ahead']}</span><i style='width:{min(100, w['premium_vs_ref']/2.4*100):.0f}%;"
        f"background:{'#d98a2b' if w['premium_vs_ref']>1.001 else '#3b5b73'}'></i><b>{w['premium_vs_ref']:.2f}×</b></div>"
        for w in lt["windows"])
    steep = sorted(lt["by_route"].items(), key=lambda kv: -kv[1]["W01"])
    steep_rows = "".join(f"<tr><td>{basket.get(k, k)}</td><td class=n>{v['W01']:.2f}×</td><td class=n>{v['W07']:.2f}×</td></tr>"
                         for k, v in steep[:5])
    f = q["funnel"]
    funnel = "".join(f"<tr><td>{s['label']}</td><td class=n>{s['count']:,}</td></tr>" for s in f["steps"])
    comp = next((r for r in q["components"]["rows"] if r["channel"] == "All sources"), None)
    split = ""
    if comp:
        parts = [("Base fare", comp["base_fare"], "#1f3a6e"), ("Taxes", comp["taxes"], "#3b5b73"),
                 ("UDF", comp["udf_fee"], "#d98a2b"), ("Convenience fee", comp["convenience_fee"], "#b43a2e")]
        split = "<div class=stack>" + "".join(
            f"<span style='width:{100*v/comp['total']:.1f}%;background:{col}'>{'₹'+format(round(v),',') if v/comp['total']>0.08 else ''}</span>"
            for _, v, col in parts) + "</div><div class=leg>" + "".join(
            f"<span><i style='background:{col}'></i>{n} ₹{round(v):,}</span>" for n, v, col in parts) + "</div>"

    month_name = date.fromisoformat(L["date"]).strftime("%B %Y")
    html = f"""<!doctype html><html><head><meta charset=utf-8><style>
@page {{ size: A4; margin: 14mm 13mm; }}
body {{ font-family: 'IBM Plex Sans', Arial, sans-serif; color:#1a1a1a; font-size:11.5px; }}
.top {{ display:flex; justify-content:space-between; align-items:flex-end; border-bottom:3px solid #1f3a6e; padding-bottom:8px; }}
h1 {{ font-size:25px; margin:0; color:#1f3a6e; }} .sub {{ color:#555; font-size:12px; }}
.tag {{ background:#fdf1dc; color:#8a5a15; padding:3px 9px; border-radius:10px; font-size:10.5px; font-weight:600; }}
.kpis {{ display:grid; grid-template-columns:repeat(4,1fr); gap:10px; margin:14px 0; }}
.k {{ border:1px solid #d6dde6; border-radius:8px; padding:10px 12px; background:#f6f8fb; }}
.k b {{ display:block; font-size:23px; color:#1f3a6e; }} .k span {{ color:#555; font-size:10.5px; }}
h2 {{ font-size:14.5px; color:#1f3a6e; margin:16px 0 6px; }} h2 em {{ font-style:normal; margin-right:6px; }}
.grid {{ display:grid; grid-template-columns:1fr 1fr; gap:16px; }}
table {{ width:100%; border-collapse:collapse; }} td,th {{ padding:4px 6px; border-bottom:1px solid #eee; text-align:left; }}
th {{ background:#1f3a6e; color:#fff; font-size:10.5px; }} .n {{ text-align:right; font-variant-numeric:tabular-nums; }}
.bar {{ display:grid; grid-template-columns:44px 1fr 48px; align-items:center; gap:8px; margin:4px 0; }}
.bar i {{ display:block; height:13px; border-radius:6px; }} .bar b {{ text-align:right; }}
.stack {{ display:flex; height:24px; border-radius:6px; overflow:hidden; margin-top:6px; }}
.stack span {{ color:#fff; font-size:10px; font-weight:600; display:flex; align-items:center; justify-content:center; }}
.leg {{ display:flex; flex-wrap:wrap; gap:10px; margin-top:5px; font-size:10px; color:#444; }}
.leg i {{ display:inline-block; width:9px; height:9px; border-radius:2px; margin-right:4px; }}
.note {{ color:#666; font-size:9.5px; margin-top:4px; }} .foot {{ margin-top:14px; border-top:1px solid #ddd; padding-top:6px; color:#777; font-size:9.5px; }}
.page2 {{ page-break-before: always; }}
</style></head><body>
<div class=top><div><h1>✈️ Airfare Price Index: monthly report</h1>
<div class=sub>{month_name} · AIRIS · generated automatically from the published index</div></div>
<span class=tag>Demo report · simulated fares</span></div>
<div class=kpis>
<div class=k><span>Index on {date.fromisoformat(L['date']).strftime('%d %b %Y')}</span><b>{L['index_value']:.1f}</b><span>base period = 100</span></div>
<div class=k><span>Month on month</span><b>{L['mom_pct']:+.2f}%</b><span>month's average so far vs last month</span></div>
<div class=k><span>Year on year</span><b>{L['yoy_pct']:+.2f}%</b><span>vs the same month last year</span></div>
<div class=k><span>Margin of error (95%)</span><b>± {1.96*L['std_error']:.2f}</b><span>index points · {L['coverage_pct']:.0f}% basket coverage</span></div></div>
<h2><em>📈</em>Last 90 days: 7-day average with its 95% margin</h2>{svg_line(seven, band=band)}
<div class=grid><div><h2><em>📅</em>Monthly index (the CPI frequency)</h2>
<table><tr><th>Month</th><th class=n>Index</th><th class=n>vs previous</th><th class=n>vs a year ago</th></tr>{mrows}</table></div>
<div><h2><em>🧭</em>What moved the index on the latest day</h2>
<table><tr><th>Route</th><th class=n>Traveller weight</th><th class=n>Points</th></tr>{moves}</table>
<p class=note>Contribution = route weight × route index change. Every movement traces back to routes and fares.</p></div></div>
<div class="page2"></div>
<div class=grid><div><h2><em>⏱️</em>The booking curve: fare vs buying 30 days ahead</h2>{wins}
<p class=note>Look-back {lt['period']['start']} to {lt['period']['end']}. Elasticity {lt['elasticity']:.3f} (R² {lt['elasticity_r2']:.3f}).</p>
<h2><em>🗺️</em>Routes where booking late costs most (T+1)</h2>
<table><tr><th>Route</th><th class=n>T+1 vs T+30</th><th class=n>T+7 vs T+30</th></tr>{steep_rows}</table></div>
<div><h2><em>🧹</em>Data quality: every fare checked, none deleted</h2>
<table><tr><th>Held back because</th><th class=n>Fares</th></tr>{funnel}
<tr><td><b>Used in the index</b></td><td class=n><b>{f['accepted']:,} of {f['collected']:,}</b></td></tr></table>
<h2><em>🎫</em>What an average ticket is made of</h2>{split}</div></div>
<div class=foot>Method: Jevons price relatives per route, booking horizon and source against each item's own base period; Laspeyres aggregation with DGCA passenger weights (PSD weights when issued).
Generated by docs/build_report.py from the AIRIS API. This sample uses the prototype's simulated demo fares.</div>
</body></html>"""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".html")
    tmp.write_text(html, encoding="utf-8")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.goto(tmp.as_uri())
        pg.wait_for_timeout(400)
        pg.pdf(path=str(OUT), format="A4", print_background=True)
        b.close()
    tmp.unlink()
    print("wrote", OUT)


if __name__ == "__main__":
    build()
