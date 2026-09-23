import React, { useEffect, useMemo, useState } from "react";
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
} from "recharts";
import { api } from "../api.js";
import { PageError } from "../components/PageState.jsx";

const PALETTE = ["#12181f", "#d98a2b", "#3b5b73", "#7a5c8a", "#3f7a5d", "#b5493a"];

function fmtDate(d) {
  return new Date(d).toLocaleDateString("en-IN", { day: "2-digit", month: "short" });
}

export default function RoutesPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [selected, setSelected] = useState([]);

  useEffect(() => {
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
    return <PageError eyebrow="airis · Route basket" title="16-route domestic basket" error={error} />;
  }
  if (!data) return <div className="state-msg" role="status">Loading route basket…</div>;

  const maxWeight = Math.max(...data.routes.map((r) => r.weight || 0));

  return (
    <>
      <div className="page-head">
        <div className="page-eyebrow">airis &middot; Route basket</div>
        <h1 className="page-title">16-route domestic basket</h1>
        <p className="page-dek">
          Routes are weighted by their share of DGCA-reported domestic passenger
          traffic, so a fare move on Delhi–Mumbai counts for more in the national
          number than one on Delhi–Chandigarh. Toggle routes below to compare their
          index paths.
        </p>
      </div>

      <div className="panel">
        <div className="panel-title">Route index comparison — last 120 days</div>
        <p className="panel-note">Click a route in the table to add or remove it from the chart.</p>
        <ResponsiveContainer width="100%" height={320}>
          <LineChart data={chartData} margin={{ top: 10, right: 10, left: -14, bottom: 0 }}>
            <CartesianGrid stroke="var(--paper-line)" vertical={false} />
            <XAxis dataKey="date" tickFormatter={fmtDate} tick={{ fontSize: 11, fill: "var(--ink-500)" }}
                   minTickGap={40} axisLine={{ stroke: "var(--paper-line)" }} tickLine={false} />
            <YAxis domain={yDomain} tick={{ fontSize: 11, fill: "var(--ink-500)" }} axisLine={false} tickLine={false} width={40} />
            <Tooltip labelFormatter={fmtDate} contentStyle={{ fontSize: 12, border: "1px solid var(--paper-line)", borderRadius: 6 }} />
            {selected.map((code, i) => (
              <Line key={code} type="monotone" dataKey={code} name={code}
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
                    {r.inclusion_reason || "—"}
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
