import React, { useEffect, useMemo, useState } from "react";
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
} from "recharts";
import { api } from "../api.js";
import DataModeBanner from "../components/DataModeBanner.jsx";
import { PageError } from "../components/PageState.jsx";

function fmtDate(d) {
  return new Date(d).toLocaleDateString("en-IN", { day: "2-digit", month: "short" });
}

export default function Diagnostics() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.diagnostics("CONTROLLED").then(setData).catch((e) => setError(e.message));
  }, []);

  const elasticityChart = useMemo(() => {
    if (!data?.windows) return [];
    const w01 = data.windows.W01 || [];
    const w45 = data.windows.W45 || [];
    const by = {};
    w01.forEach((p) => { by[p.date] = { date: p.date, T1: p.index_value }; });
    w45.forEach((p) => { by[p.date] = by[p.date] || { date: p.date }; by[p.date].T45 = p.index_value; });
    return Object.values(by).sort((a, b) => a.date.localeCompare(b.date)).slice(-90);
  }, [data]);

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
    const dateList = [...dates].sort().slice(-14);
    const routeList = [...routes].sort();
    return { dates: dateList, routes: routeList, map };
  }, [data]);

  if (error) {
    return (
      <PageError
        eyebrow="airis · Lead-time elasticity"
        title="T+1 vs T+45 price surface"
        error={error}
      />
    );
  }
  if (!data) return <div className="state-msg" role="status">Loading elasticity…</div>;
  const e = data.elasticity;

  return (
    <>
      <div className="page-head">
        <div className="page-eyebrow">airis · Lead-time elasticity</div>
        <h1 className="page-title">T+1 vs T+45 price surface</h1>
        <p className="page-dek">
          An airfare is not one price. The same basket bought tomorrow vs 45 days out
          is a different product. This curve is what the problem statement asks the dashboard to show.
        </p>
      </div>
      <DataModeBanner />

      {e && (
        <div className="grid-3">
          <div className="panel"><div className="hero-label">T+1 window index</div><div className="stat-value">{e.t_plus_1.toFixed(1)}</div></div>
          <div className="panel"><div className="hero-label">T+45 window index</div><div className="stat-value">{e.t_plus_45.toFixed(1)}</div></div>
          <div className="panel"><div className="hero-label">T+1 / T+45 ratio</div><div className="stat-value">{e.ratio.toFixed(2)}×</div></div>
        </div>
      )}

      <div className="panel">
        <div className="panel-title">Window indices — last 90 days</div>
        <ResponsiveContainer width="100%" height={300}>
          <LineChart data={elasticityChart} margin={{ top: 10, right: 10, left: -14, bottom: 0 }}>
            <CartesianGrid stroke="var(--paper-line)" vertical={false} />
            <XAxis dataKey="date" tickFormatter={fmtDate} tick={{ fontSize: 11, fill: "var(--ink-500)" }} minTickGap={40} axisLine={{ stroke: "var(--paper-line)" }} tickLine={false} />
            <YAxis tick={{ fontSize: 11, fill: "var(--ink-500)" }} axisLine={false} tickLine={false} width={40} />
            <Tooltip labelFormatter={fmtDate} />
            <Legend />
            <Line type="monotone" dataKey="T1" name="T+1" stroke="var(--marigold)" strokeWidth={1.7} dot={false} isAnimationActive={false} />
            <Line type="monotone" dataKey="T45" name="T+45" stroke="var(--ink-900)" strokeWidth={1.7} dot={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <div className="panel">
        <div className="panel-title">Route × day heatmap (recent)</div>
        <p className="panel-note">Sector-wise movement of the route index. Darker = higher index.</p>
        <div className="heatmap">
          <div className="heatmap-row header">
            <span className="heatmap-lab" />
            {heat.dates.map((d) => (
              <span key={d} className="heatmap-cell lab">{d.slice(5)}</span>
            ))}
          </div>
          {heat.routes.map((r) => (
            <div className="heatmap-row" key={r}>
              <span className="heatmap-lab"><code>{r}</code></span>
              {heat.dates.map((d) => {
                const v = heat.map[`${d}|${r}`];
                const t = v == null ? 0.15 : Math.min(1, Math.max(0, (v - 90) / 40));
                return (
                  <span key={d} className="heatmap-cell" title={`${r} ${d}: ${v?.toFixed?.(1)}`}
                        style={{ background: `rgba(217, 138, 43, ${0.15 + t * 0.75})` }} />
                );
              })}
            </div>
          ))}
        </div>
      </div>
    </>
  );
}
