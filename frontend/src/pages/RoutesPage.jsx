import React, { useEffect, useMemo, useState } from "react";
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
} from "recharts";
import { api } from "../api.js";
import { PageError } from "../components/PageState.jsx";
import DataModeBanner from "../components/DataModeBanner.jsx";

const PALETTE = ["#12181f", "#d98a2b", "#3b5b73", "#7a5c8a", "#3f7a5d", "#b5493a"];

function fmtDate(d) {
  return new Date(d).toLocaleDateString("en-IN", { day: "2-digit", month: "short" });
}

export default function RoutesPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [selected, setSelected] = useState([]);
  const [basket, setBasket] = useState(null);

  useEffect(() => {
    api.basket().then(setBasket).catch(() => {});
    api.routes(120).then((d) => {
      setData(d);
      setSelected(d.routes.slice(0, 5).map((r) => r.route_code));
    }).catch((e) => setError(e.message));
  }, []);

  const chartData = useMemo(() => {
    if (!data) return [];
    const byDate = {};
    data.routes.forEach((r) => {
      if (!selected.includes(r.route_code)) return;
      r.series.forEach((pt) => {
        byDate[pt.date] = byDate[pt.date] || { date: pt.date };
        byDate[pt.date][r.route_code] = pt.index_value;
      });
    });
    return Object.values(byDate).sort((a, b) => a.date.localeCompare(b.date));
  }, [data, selected]);

  const yDomain = useMemo(() => {
    if (!chartData.length) return [80, 120];
    let min = Infinity, max = -Infinity;
    chartData.forEach((row) => {
      selected.forEach((code) => {
        const v = row[code];
        if (typeof v === "number") {
          if (v < min) min = v;
          if (v > max) max = v;
        }
      });
    });
    if (!isFinite(min) || !isFinite(max)) return [80, 120];
    const pad = Math.max(2, (max - min) * 0.08);
    return [Math.floor(min - pad), Math.ceil(max + pad)];
  }, [chartData, selected]);

  if (error) {
    return <PageError eyebrow="AIRIS · Route basket" title="Which routes, and how much each counts" error={error} />;
  }
  if (!data) return <div className="state-msg" role="status">Loading route basket…</div>;

  const maxWeight = Math.max(...data.routes.map((r) => r.weight || 0));
  const label = Object.fromEntries(data.routes.map((r) => [r.route_code, r.label]));
  const pax = (basket?.basket || []).reduce((a, r) => a + (r.passengers || 0), 0);
  const src = basket?.basket?.[0]?.weight_source;
  const version = basket?.basket?.[0]?.basket_version;

  return (
    <>
      <div className="page-head">
        <div className="page-eyebrow">AIRIS · Route basket (index module)</div>
        <h1 className="page-title">Which routes, and how much each counts</h1>
        <p className="page-dek" style={{ maxWidth: "82ch" }}>
          The index follows a fixed basket of city-pairs, each weighted by how many people fly it, so a fare move
          on Delhi to Mumbai counts for more than one on Delhi to Chandigarh. Today the weights come from DGCA
          passenger traffic; when the Price Statistics Division issues its own routes and weights, a single file
          replaces them.
        </p>
      </div>
      <DataModeBanner />

      <div className="kpis">
        <div className="kpi accent"><span className="k-label">Routes in the basket</span>
          <span className="k-value big">{data.routes.length}</span>
          <span className="k-sub">each measured at 5 booking horizons = {data.routes.length * 5} prices a day per source</span></div>
        <div className="kpi"><span className="k-label">Travellers these routes carry</span>
          <span className="k-value">{pax ? `${(pax / 100000).toFixed(1)} lakh` : "n/a"}</span>
          <span className="k-sub">passengers a month, DGCA average of 24 published months</span></div>
        <div className="kpi"><span className="k-label">Weights issued by</span>
          <span className="k-value" style={{ fontSize: 28 }}>{src === "PSD" ? "PSD, MoSPI" : src === "DGCA" ? "DGCA traffic" : src || "n/a"}</span>
          <span className="k-sub">{version}</span></div>
        <div className="kpi"><span className="k-label">PSD routes and weights</span>
          <span className="k-value" style={{ fontSize: 28 }}>One file</span>
          <span className="k-sub"><code>psd_basket.csv</code> overrides DGCA weights; a malformed file is refused, never ignored</span></div>
      </div>

      <div className="panel">
        <div className="panel-title">Route index comparison, last 120 days</div>
        <p className="panel-note">Click a route in the table to add or remove it from the chart.</p>
        <ResponsiveContainer width="100%" height={340}>
          <LineChart data={chartData} margin={{ top: 10, right: 10, left: -14, bottom: 0 }}>
            <CartesianGrid stroke="var(--paper-line)" vertical={false} />
            <XAxis dataKey="date" tickFormatter={fmtDate} tick={{ fontSize: 11, fill: "var(--ink-500)" }}
                   minTickGap={40} axisLine={{ stroke: "var(--paper-line)" }} tickLine={false} />
            <YAxis domain={yDomain} tick={{ fontSize: 11, fill: "var(--ink-500)" }} axisLine={false} tickLine={false} width={40} />
            <Tooltip labelFormatter={fmtDate} contentStyle={{ fontSize: 12, border: "1px solid var(--paper-line)", borderRadius: 6 }} />
            <Legend wrapperStyle={{ fontSize: 13 }} />
            {selected.map((code, i) => (
              <Line key={code} type="monotone" dataKey={code} name={label[code] || code}
                    stroke={PALETTE[i % PALETTE.length]} strokeWidth={1.6} dot={false} isAnimationActive={false} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>

      <div className="panel">
        <div className="panel-title">Basket composition</div>
        <table className="data">
          <thead>
            <tr>
              <th></th>
              <th>Route</th>
              <th>Passenger weight</th>
              <th>Latest index</th>
                  <th>Change (120d)</th>
                  <th>Why in basket</th>
            </tr>
          </thead>
          <tbody>
            {data.routes.map((r, i) => {
              const active = selected.includes(r.route_code);
              return (
                <tr
                  key={r.route_code}
                  onClick={() => setSelected((s) => active ? s.filter((c) => c !== r.route_code) : [...s, r.route_code])}
                  style={{ cursor: "pointer", opacity: active ? 1 : 0.55 }}
                >
                  <td>
                    <span style={{
                      display: "inline-block", width: 9, height: 9, borderRadius: "50%",
                      background: active ? PALETTE[selected.indexOf(r.route_code) % PALETTE.length] : "var(--ink-300)",
                    }} />
                  </td>
                  <td>
                    <span className="route-code">{r.route_code}</span>{" "}
                    <span style={{ marginLeft: 8 }}>{r.label}</span>
                  </td>
                  <td style={{ width: 160 }}>
                    <div className="weight-bar-track">
                      <div className="weight-bar-fill" style={{ width: `${100 * (r.weight / maxWeight)}%` }} />
                    </div>
                    <span style={{ fontSize: 11.5, color: "var(--ink-500)" }}>{(r.weight * 100).toFixed(1)}%</span>
                  </td>
                  <td className="num">{r.latest_index?.toFixed(1)}</td>
                  <td className="num" style={{ color: r.change_pct >= 0 ? "var(--negative)" : "var(--positive)" }}>
                    {r.change_pct >= 0 ? "+" : ""}{r.change_pct?.toFixed(2)}%
                  </td>
                  <td className="wrap" style={{ maxWidth: 280, fontSize: 12, color: "var(--ink-500)" }}>
                    {r.inclusion_reason?.replace("–", " to ") || ""}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
