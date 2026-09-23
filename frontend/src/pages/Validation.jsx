import React, { useEffect, useMemo, useState } from "react";
import {
  ResponsiveContainer, ComposedChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend,
} from "recharts";
import { api } from "../api.js";
import DataModeBanner from "../components/DataModeBanner.jsx";
import { PageError } from "../components/PageState.jsx";

function fmtDate(d) {
  return new Date(d).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "2-digit" });
}

export default function Validation() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.validation().then(setData).catch((e) => setError(e.message));
  }, []);

  const chart = useMemo(() => {
    if (!data) return [];
    const step = Object.fromEntries((data.official_step || []).map((s) => [s.date, s.official_monthly_held]));
    const live = Object.fromEntries((data.live_overlay || []).map((s) => [s.date, s.apx]));
    return (data.historical_daily || []).map((r) => ({
      date: r.date,
      apx_historical: r.apx,
      official_monthly_held: step[r.date] ?? null,
      apx_live: live[r.date] ?? null,
    }));
  }, [data]);

  if (error) {
    return (
      <PageError
        eyebrow="airis · Official comparison"
        title="airis vs the official monthly series"
        error={error}
      />
    );
  }
  if (!data) return <div className="state-msg" role="status">Loading validation overlay…</div>;
  const m = data.metrics || {};

  return (
    <>
      <div className="page-head">
        <div className="page-eyebrow">airis · Official comparison</div>
        <h1 className="page-title">airis vs the official monthly series</h1>
        <p className="page-dek">{data.disclaimer}</p>
      </div>
      <DataModeBanner modes={["REAL_HISTORICAL", "OFFICIAL", "REAL_LIVE"]} />

      <div className="grid-3">
        <Stat label="Historical days" value={data.span?.n_days} />
        <Stat label="Overlap months" value={m.n_months} />
        <Stat label="MoM RMSE (pp)" value={m.rmse ?? "—"} />
      </div>
      <div className="grid-3">
        <Stat label="MAE (MoM pp)" value={m.mae ?? "—"} />
        <Stat label="Correlation" value={m.correlation ?? "need ≥3 months"} />
        <Stat label="Tracking error" value={m.tracking_error ?? "—"} />
      </div>

      <div className="panel">
        <div className="panel-title">Daily historical index vs MoSPI monthly held as a step</div>
        <p className="panel-note">
          Window {data.span?.start} → {data.span?.end}. Amber dashed line is official monthly
          (held across days of the month). Live overlay is separate when present.
        </p>
        <ResponsiveContainer width="100%" height={320}>
          <ComposedChart data={chart} margin={{ top: 10, right: 10, left: -14, bottom: 0 }}>
            <CartesianGrid stroke="var(--paper-line)" vertical={false} />
            <XAxis dataKey="date" tickFormatter={fmtDate} tick={{ fontSize: 11, fill: "var(--ink-500)" }}
                   minTickGap={40} axisLine={{ stroke: "var(--paper-line)" }} tickLine={false} />
            <YAxis tick={{ fontSize: 11, fill: "var(--ink-500)" }} axisLine={false} tickLine={false} width={40} />
            <Tooltip labelFormatter={fmtDate} contentStyle={{ fontSize: 12, border: "1px solid var(--paper-line)", borderRadius: 6 }} />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            <Line type="monotone" dataKey="apx_historical" name="airis historical"
                  stroke="var(--ink-900)" strokeWidth={1.6} dot={false} isAnimationActive={false} />
            <Line type="monotone" dataKey="official_monthly_held" name="MoSPI monthly (held)"
                  stroke="var(--marigold)" strokeWidth={1.6} strokeDasharray="6 4" dot={false} isAnimationActive={false} connectNulls />
            <Line type="monotone" dataKey="apx_live" name="airis live"
                  stroke="var(--slate)" strokeWidth={2} dot isAnimationActive={false} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <p className="panel-note">{m.method}</p>

      {data.dgca && <DgcaPanel dgca={data.dgca} />}
    </>
  );
}

function DgcaPanel({ dgca }) {
  const traffic = dgca.traffic || {};
  const fare = dgca.average_fare || {};
  const statement = (fare.statements || [])[0];
  const mospi = statement?.mospi_same_span;
  return (
    <div className="panel">
      <div className="panel-title">DGCA monthly datasets</div>
      <p className="panel-note">{fare.method}</p>
      <div className="grid-3">
        <Stat label="Passenger months" value={traffic.n_months ?? "—"} />
        <Stat label="Routes with traffic" value={traffic.n_routes ?? "—"} />
        <Stat label="Window" value={traffic.start && traffic.end ? `${traffic.start} → ${traffic.end}` : "—"} />
      </div>
      {statement && (
        <table className="data">
          <thead>
            <tr><th>Series</th><th>Span</th><th>Change</th><th>What was published</th></tr>
          </thead>
          <tbody>
            <tr>
              <td>DGCA average airfare</td>
              <td>{statement.start} → {statement.end}</td>
              <td className="num">+{statement.change_pct}%</td>
              <td className="wrap">{statement.scope}. Route table not released.</td>
            </tr>
            {mospi && (
              <tr>
                <td>{mospi.series}</td>
                <td>{mospi.start} → {mospi.end}</td>
                <td className="num">{mospi.change_pct}%</td>
                <td className="wrap">
                  Index {mospi.start_index} to {mospi.end_index}. National CPI item, not the 72-sector average fare.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      )}
      {traffic.routes?.length > 0 && (
        <table className="data">
          <thead>
            <tr><th>Route</th><th>Published months</th><th>Mean passengers</th></tr>
          </thead>
          <tbody>
            {traffic.routes.map((r) => (
              <tr key={r.code}>
                <td><code>{r.code}</code></td>
                <td className="num">{r.n_months}</td>
                <td className="num">{r.mean_passengers.toLocaleString("en-IN")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <p className="panel-note" style={{ marginTop: 12, marginBottom: 0 }}>
        Source: {traffic.source}
      </p>
    </div>
  );
}

function Stat({ label, value }) {
  return (
    <div className="panel">
      <div className="hero-label">{label}</div>
      <div className="stat-value">{value}</div>
    </div>
  );
}
