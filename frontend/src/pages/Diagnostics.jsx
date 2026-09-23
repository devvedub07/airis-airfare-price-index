import React, { useEffect, useMemo, useState } from "react";
import {
  ResponsiveContainer, LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ReferenceLine, Cell,
} from "recharts";
import { api } from "../api.js";
import DataModeBanner from "../components/DataModeBanner.jsx";
import { PageError } from "../components/PageState.jsx";

const WINDOW_ORDER = ["W01", "W07", "W15", "W30", "W45"];
const SERIES_COLORS = {
  W01: "var(--marigold)", W07: "var(--slate)", W15: "var(--ink-500)", W45: "var(--ink-900)",
};

function fmtDate(d) {
  return new Date(d).toLocaleDateString("en-IN", { day: "2-digit", month: "short" });
}

function premiumColour(v) {
  // <1 cheaper than T+30 (cool), >1 dearer (warm), centred on 1.0
  if (v == null) return "rgba(0,0,0,0.05)";
  const t = Math.max(-1, Math.min(1, Math.log(v) / Math.log(2.2)));
  return t >= 0 ? `rgba(217, 138, 43, ${0.12 + t * 0.8})` : `rgba(70, 110, 140, ${0.12 - t * 0.6})`;
}

export default function Diagnostics() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.diagnostics("CONTROLLED").then(setData).catch((e) => setError(e.message));
  }, []);

  const lt = data?.lead_time;

  const curve = useMemo(() => (lt?.windows || []).map((w) => ({
    window: `T+${w.days_ahead}`, premium: w.premium_vs_ref,
  })), [lt]);

  const series = useMemo(() => {
    if (!lt?.series) return [];
    const by = {};
    lt.series.forEach((p) => {
      by[p.date] = by[p.date] || { date: p.date };
      by[p.date][p.window] = p.premium_vs_ref;
    });
    return Object.values(by).sort((a, b) => a.date.localeCompare(b.date));
  }, [lt]);

  const routeRows = useMemo(() => Object.entries(lt?.by_route || {}).sort(), [lt]);

  const heat = useMemo(() => {
    if (!data?.heatmap) return { dates: [], routes: [], map: {} };
    const map = {};
    const dates = new Set();
    const routes = new Set();
    data.heatmap.forEach((h) => {
      dates.add(h.date);
      routes.add(h.route_code);
      map[`${h.date}|${h.route_code}`] = h.index_value;
    });
    return { dates: [...dates].sort().slice(-14), routes: [...routes].sort(), map };
  }, [data]);

  if (error) {
    return <PageError eyebrow="airis · Lead-time" title="What booking early is worth" error={error} />;
  }
  if (!data) return <div className="state-msg" role="status">Loading lead-time surface…</div>;
  if (!lt || !lt.windows) {
    return <div className="state-msg" role="status">No quotes for this data mode yet.</div>;
  }

  const w = Object.fromEntries(lt.windows.map((x) => [x.window, x.premium_vs_ref]));

  return (
    <>
      <div className="page-head">
        <div className="page-eyebrow">airis · Lead-time elasticity</div>
        <h1 className="page-title">What booking early is worth</h1>
        <p className="page-dek">
          The same seat costs a different amount depending on how far ahead it is bought. This is the
          fare-level premium of each booking window over T+30, matched by route and source so a
          portal's price level cancels out. It is measured on fare levels, not on window indices
          (each of which is rebased to 100 and so cannot show the gap).
        </p>
      </div>
      <DataModeBanner modes={["CONTROLLED"]} />

      <div className="grid-3">
        <div className="panel"><div className="hero-label">T+1 vs T+30</div>
          <div className="stat-value">{w.W01?.toFixed(2)}×</div></div>
        <div className="panel"><div className="hero-label">T+45 vs T+30</div>
          <div className="stat-value">{w.W45?.toFixed(2)}×</div></div>
        <div className="panel"><div className="hero-label">Lead-time elasticity</div>
          <div className="stat-value">{lt.elasticity?.toFixed(3)}</div>
          <p className="panel-note" style={{ margin: 0 }}>
            % change in fare per 1% longer horizon · R² {lt.elasticity_r2?.toFixed(3)}
          </p></div>
      </div>

      <div className="panel">
        <div className="panel-title">Premium over T+30 by booking window</div>
        <p className="panel-note">
          Look-back {lt.period.start} → {lt.period.end}. Above 1.0 is dearer than buying 30 days out.
        </p>
        <ResponsiveContainer width="100%" height={260}>
          <BarChart data={curve} margin={{ top: 10, right: 10, left: -14, bottom: 0 }}>
            <CartesianGrid stroke="var(--paper-line)" vertical={false} />
            <XAxis dataKey="window" tick={{ fontSize: 11, fill: "var(--ink-500)" }} axisLine={{ stroke: "var(--paper-line)" }} tickLine={false} />
            <YAxis domain={[0, 2.5]} ticks={[0, 0.5, 1, 1.5, 2, 2.5]} tickFormatter={(v) => `${v}×`} tick={{ fontSize: 11, fill: "var(--ink-500)" }} axisLine={false} tickLine={false} width={44} />
            <Tooltip formatter={(v) => [`${v.toFixed(3)}×`, "premium"]} />
            <ReferenceLine y={1} stroke="var(--ink-300)" strokeDasharray="3 3" />
            <Bar dataKey="premium" isAnimationActive={false}>
              {curve.map((c) => (
                <Cell key={c.window} fill={c.premium >= 1 ? "var(--marigold)" : "var(--slate)"} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="panel">
        <div className="panel-title">Premium over time (last 90 days)</div>
        <ResponsiveContainer width="100%" height={300}>
          <LineChart data={series} margin={{ top: 10, right: 10, left: -14, bottom: 0 }}>
            <CartesianGrid stroke="var(--paper-line)" vertical={false} />
            <XAxis dataKey="date" tickFormatter={fmtDate} tick={{ fontSize: 11, fill: "var(--ink-500)" }} minTickGap={40} axisLine={{ stroke: "var(--paper-line)" }} tickLine={false} />
            <YAxis tick={{ fontSize: 11, fill: "var(--ink-500)" }} axisLine={false} tickLine={false} width={40} />
            <Tooltip labelFormatter={fmtDate} formatter={(v, n) => [`${v?.toFixed?.(3)}×`, n]} />
            <Legend />
            <ReferenceLine y={1} stroke="var(--ink-300)" strokeDasharray="3 3" />
            {["W01", "W07", "W15", "W45"].map((k) => (
              <Line key={k} type="monotone" dataKey={k} name={`T+${k.slice(1).replace(/^0/, "")}`}
                    stroke={SERIES_COLORS[k]} strokeWidth={1.6} dot={false} isAnimationActive={false} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>

      <div className="panel">
        <div className="panel-title">Route × booking-window heatmap</div>
        <p className="panel-note">
          Premium of each window over T+30, by sector. Warm = dearer than T+30, cool = cheaper.
          The simulator applies one booking curve to every route, so the rows look alike here;
          real observations are what will differentiate sectors.
        </p>
        <div className="heatmap">
          <div className="heatmap-row header">
            <span className="heatmap-lab" />
            {WINDOW_ORDER.map((k) => (
              <span key={k} className="heatmap-cell lab" style={{ width: 54 }}>{k}</span>
            ))}
          </div>
          {routeRows.map(([code, vals]) => (
            <div className="heatmap-row" key={code}>
              <span className="heatmap-lab"><code>{code}</code></span>
              {WINDOW_ORDER.map((k) => (
                <span key={k} className="heatmap-cell" title={`${code} ${k}: ${vals[k]?.toFixed?.(3)}×`}
                      style={{ width: 54, background: premiumColour(vals[k]), color: "var(--ink-900)", fontSize: 10, textAlign: "center" }}>
                  {vals[k]?.toFixed?.(2)}
                </span>
              ))}
            </div>
          ))}
        </div>
      </div>

      <div className="panel">
        <div className="panel-title">Route × day heatmap (index, recent)</div>
        <p className="panel-note">Sector-wise movement of the route index. Darker = higher index.</p>
        <div className="heatmap">
          <div className="heatmap-row header">
            <span className="heatmap-lab" />
            {heat.dates.map((d) => (<span key={d} className="heatmap-cell lab">{d.slice(5)}</span>))}
          </div>
          {heat.routes.map((r) => (
            <div className="heatmap-row" key={r}>
              <span className="heatmap-lab"><code>{r}</code></span>
              {heat.dates.map((d) => {
                const v = heat.map[`${d}|${r}`];
                const t = v == null ? 0.15 : Math.min(1, Math.max(0, (v - 80) / 50));
                return (
                  <span key={d} className="heatmap-cell" title={`${r} ${d}: ${v?.toFixed?.(1)}`}
                        style={{ background: `rgba(217, 138, 43, ${0.15 + t * 0.75})` }} />
                );
              })}
            </div>
          ))}
        </div>
      </div>
      <p className="panel-note">{lt.note} Departure dates differ by window, so day-of-week and season are averaged over the look-back rather than removed.</p>
    </>
  );
}
