import React, { useEffect, useMemo, useState } from "react";
import {
  ResponsiveContainer, LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ReferenceLine, Cell, LabelList,
} from "recharts";
import { api } from "../api.js";
import DataModeBanner from "../components/DataModeBanner.jsx";
import { PageError } from "../components/PageState.jsx";

const WINDOWS = [["W01", "T+1"], ["W07", "T+7"], ["W15", "T+15"], ["W30", "T+30"], ["W45", "T+45"]];
const LINE_COLORS = { W01: "var(--marigold)", W07: "#b5493a", W15: "var(--slate)", W45: "var(--ink-900)" };

const fmtDate = (d) => new Date(d).toLocaleDateString("en-IN", { day: "2-digit", month: "short" });

// warm = dearer than T+30, cool = cheaper; symmetric in log terms around 1.0
function premiumColour(v) {
  if (v == null) return "rgba(0,0,0,0.05)";
  const t = Math.max(-1, Math.min(1, Math.log(v) / Math.log(2.4)));
  return t >= 0 ? `rgba(217, 138, 43, ${0.1 + t * 0.85})` : `rgba(59, 91, 115, ${0.12 - t * 0.9})`;
}
function indexColour(v, lo, hi) {
  if (v == null) return "rgba(0,0,0,0.04)";
  const t = Math.max(0, Math.min(1, (v - lo) / Math.max(1e-6, hi - lo)));
  return `rgba(217, 138, 43, ${0.08 + t * 0.87})`;
}

export default function Diagnostics() {
  const [data, setData] = useState(null);
  const [names, setNames] = useState({});
  const [error, setError] = useState(null);

  useEffect(() => {
    api.diagnostics("CONTROLLED").then(setData).catch((e) => setError(e.message));
    api.basket().then((b) => setNames(Object.fromEntries(
      b.basket.map((r) => [r.code, `${r.origin_city} → ${r.destination_city}`])))).catch(() => {});
  }, []);

  const lt = data?.lead_time;
  const curve = useMemo(() => (lt?.windows || []).map((w) => ({
    window: `T+${w.days_ahead}`, premium: w.premium_vs_ref,
  })), [lt]);

  const series = useMemo(() => {
    if (!lt?.series) return [];
    const by = {};
    lt.series.forEach((p) => { by[p.date] = by[p.date] || { date: p.date }; by[p.date][p.window] = p.premium_vs_ref; });
    return Object.values(by).sort((a, b) => a.date.localeCompare(b.date));
  }, [lt]);

  // routes sorted by how hard they punish last-minute buyers
  const routeRows = useMemo(() => Object.entries(lt?.by_route || {})
    .sort((a, b) => (b[1].W01 || 0) - (a[1].W01 || 0)), [lt]);

  const heat = useMemo(() => {
    if (!data?.heatmap) return { dates: [], routes: [], map: {}, lo: 90, hi: 120 };
    const map = {}; const dates = new Set(); const routes = new Set();
    data.heatmap.forEach((h) => { dates.add(h.date); routes.add(h.route_code); map[`${h.date}|${h.route_code}`] = h.index_value; });
    const ds = [...dates].sort().slice(-21);
    const vals = ds.flatMap((d) => [...routes].map((r) => map[`${d}|${r}`])).filter((v) => v != null);
    return { dates: ds, routes: [...routes].sort(), map,
             lo: Math.min(...vals), hi: Math.max(...vals) };
  }, [data]);

  if (error) return <PageError eyebrow="AIRIS · Lead time" title="What booking early is worth" error={error} />;
  if (!data) return <div className="state-msg" role="status">Loading the lead-time curve…</div>;
  if (!lt || !lt.windows) return <div className="state-msg" role="status">No quotes for this data mode yet.</div>;

  const w = Object.fromEntries(lt.windows.map((x) => [x.window, x.premium_vs_ref]));
  const steep = routeRows[0]; const flat = routeRows[routeRows.length - 1];

  return (
    <>
      <div className="page-head">
        <div className="page-eyebrow">AIRIS · Lead-time elasticity</div>
        <h1 className="page-title">What booking early is worth</h1>
        <p className="page-dek" style={{ maxWidth: "80ch" }}>
          The same seat costs a different amount depending on how far ahead it is bought. AIRIS measures the
          fare at 5 booking horizons and compares each with buying 30 days ahead, on the same route and the
          same website, so only the timing differs.
        </p>
      </div>
      <DataModeBanner />

      <div className="kpis">
        <div className="kpi accent">
          <span className="k-label">Buying 1 day ahead</span>
          <span className="k-value big">{w.W01?.toFixed(2)}×</span>
          <span className="k-sub">the fare of buying 30 days ahead</span>
        </div>
        <div className="kpi">
          <span className="k-label">Buying 45 days ahead</span>
          <span className="k-value">{w.W45?.toFixed(2)}×</span>
          <span className="k-sub">the 30-day fare</span>
        </div>
        <div className="kpi">
          <span className="k-label">Lead-time elasticity</span>
          <span className="k-value">{lt.elasticity?.toFixed(3)}</span>
          <span className="k-sub">% change in fare per 1% longer horizon · fit R² {lt.elasticity_r2?.toFixed(3)}</span>
        </div>
        <div className="kpi">
          <span className="k-label">Steepest vs flattest sector (T+1)</span>
          <span className="k-value" style={{ fontSize: 26 }}>{steep?.[1].W01?.toFixed(2)}× vs {flat?.[1].W01?.toFixed(2)}×</span>
          <span className="k-sub">{names[steep?.[0]] || steep?.[0]} vs {names[flat?.[0]] || flat?.[0]}</span>
        </div>
      </div>

      <div className="grid-2" style={{ gridTemplateColumns: "1fr 1.35fr" }}>
        <div className="panel">
          <div className="panel-title">The booking curve</div>
          <p className="panel-note">Fare at each horizon ÷ fare 30 days ahead, all routes. Look-back {lt.period.start} to {lt.period.end}.</p>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={curve} margin={{ top: 22, right: 8, left: -8, bottom: 0 }}>
              <CartesianGrid stroke="var(--paper-line)" vertical={false} />
              <XAxis dataKey="window" tick={{ fontSize: 13, fill: "var(--ink-700)" }} axisLine={{ stroke: "var(--paper-line)" }} tickLine={false} />
              <YAxis domain={[0, 2.5]} ticks={[0, 0.5, 1, 1.5, 2, 2.5]} tickFormatter={(v) => `${v}×`}
                     tick={{ fontSize: 12, fill: "var(--ink-500)" }} axisLine={false} tickLine={false} width={44} />
              <Tooltip formatter={(v) => [`${v.toFixed(3)}×`, "vs T+30"]} />
              <ReferenceLine y={1} stroke="var(--ink-500)" strokeDasharray="3 3" />
              <Bar dataKey="premium" radius={[4, 4, 0, 0]} isAnimationActive={false}>
                {curve.map((c) => <Cell key={c.window} fill={c.premium >= 1.001 ? "var(--marigold)" : "var(--slate)"} />)}
                <LabelList dataKey="premium" position="top" formatter={(v) => `${v.toFixed(2)}×`}
                           style={{ fontSize: 13, fontWeight: 600, fill: "var(--ink-900)" }} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="panel">
          <div className="panel-title">The curve over time (last 90 days)</div>
          <p className="panel-note">A widening gap means late buyers are paying relatively more.</p>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={series} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
              <CartesianGrid stroke="var(--paper-line)" vertical={false} />
              <XAxis dataKey="date" tickFormatter={fmtDate} minTickGap={50} tick={{ fontSize: 12, fill: "var(--ink-500)" }} axisLine={{ stroke: "var(--paper-line)" }} tickLine={false} />
              <YAxis domain={[0.5, "auto"]} tickFormatter={(v) => `${v.toFixed(1)}×`} tick={{ fontSize: 12, fill: "var(--ink-500)" }} axisLine={false} tickLine={false} width={44} />
              <Tooltip labelFormatter={fmtDate} formatter={(v, n) => [`${v?.toFixed?.(2)}×`, n]} />
              <Legend wrapperStyle={{ fontSize: 13 }} />
              <ReferenceLine y={1} stroke="var(--ink-500)" strokeDasharray="3 3" />
              {["W01", "W07", "W15", "W45"].map((k) => (
                <Line key={k} type="monotone" dataKey={k} name={`T+${parseInt(k.slice(1), 10)}`}
                      stroke={LINE_COLORS[k]} strokeWidth={1.8} dot={false} isAnimationActive={false} />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="panel">
        <div className="panel-title">Sector heatmap: price of booking late, by route</div>
        <p className="panel-note">Each cell is the fare at that horizon ÷ the fare 30 days ahead. Sorted by the last-minute premium.</p>
        <div className="hm" style={{ gridTemplateColumns: `220px repeat(${WINDOWS.length}, minmax(0, 1fr))` }}>
          <span />
          {WINDOWS.map(([, lab]) => <span key={lab} className="h">{lab}</span>)}
          {routeRows.map(([code, vals]) => (
            <React.Fragment key={code}>
              <span className="r" title={code}>{names[code] || code}</span>
              {WINDOWS.map(([k]) => (
                <span key={k} className="c" style={{ background: premiumColour(vals[k]), fontWeight: k === "W01" ? 600 : 400 }}
                      title={`${names[code] || code}, ${k}: ${vals[k]?.toFixed?.(3)}×`}>
                  {vals[k]?.toFixed?.(2)}×
                </span>
              ))}
            </React.Fragment>
          ))}
        </div>
        <div className="hm-legend">
          <span>cheaper than T+30</span>
          <span className="ramp" style={{ background: "linear-gradient(90deg, rgba(59,91,115,.55), rgba(0,0,0,.03), rgba(217,138,43,.95))" }} />
          <span>dearer than T+30</span>
        </div>
      </div>

      <div className="panel">
        <div className="panel-title">Sector heatmap: route index, last {heat.dates.length} days</div>
        <p className="panel-note">Each route's own index (base period = 100). Darker = higher. Range {heat.lo?.toFixed(0)} to {heat.hi?.toFixed(0)}.</p>
        <div className="hm" style={{ gridTemplateColumns: `220px repeat(${heat.dates.length}, minmax(0, 1fr))` }}>
          <span />
          {heat.dates.map((d) => <span key={d} className="h">{d.slice(8)}</span>)}
          {heat.routes.map((r) => (
            <React.Fragment key={r}>
              <span className="r" title={r}>{names[r] || r}</span>
              {heat.dates.map((d) => {
                const v = heat.map[`${d}|${r}`];
                return <span key={d} className="c" style={{ background: indexColour(v, heat.lo, heat.hi), height: 22 }}
                             title={`${names[r] || r}, ${d}: ${v?.toFixed?.(1)}`} />;
              })}
            </React.Fragment>
          ))}
        </div>
        <div className="hm-legend">
          <span>{heat.lo?.toFixed(0)}</span>
          <span className="ramp" style={{ background: "linear-gradient(90deg, rgba(217,138,43,.08), rgba(217,138,43,.95))" }} />
          <span>{heat.hi?.toFixed(0)}</span>
          <span style={{ marginLeft: 16 }}>day of month shown on top</span>
        </div>
      </div>
    </>
  );
}
