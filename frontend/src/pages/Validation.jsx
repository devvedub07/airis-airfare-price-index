import React, { useEffect, useMemo, useState } from "react";
import {
  ResponsiveContainer, ComposedChart, Line, Area, XAxis, YAxis, CartesianGrid,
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

  const recoverySeries = useMemo(() => (data?.engine_recovery?.series || []).map((r) => ({
    date: r.date, recovered: r.recovered, truth: r.truth,
    band: r.std_error != null ? [r.recovered - 1.96 * r.std_error, r.recovered + 1.96 * r.std_error] : null,
  })), [data]);

  if (error) {
    return <PageError eyebrow="airis · Validation" title="Does the number hold up?" error={error} />;
  }
  if (!data) return <div className="state-msg" role="status">Loading validation…</div>;

  const rec = data.engine_recovery;
  const real = data.real_data;

  return (
    <>
      <div className="page-head">
        <div className="page-eyebrow">airis · Validation</div>
        <h1 className="page-title">Does the number hold up?</h1>
        <p className="page-dek">{data.disclaimer}</p>
      </div>
      <DataModeBanner modes={["CONTROLLED", "REAL_HISTORICAL", "REAL_LIVE", "OFFICIAL"]} />

      <h2 className="page-title" style={{ fontSize: 20 }}>1 · Does the engine recover a known truth?</h2>
      {rec ? <Recovery rec={rec} series={recoverySeries} /> : (
        <div className="panel"><p className="panel-note">
          No recovery report yet. Run <code>python -m backend.seed</code>.</p></div>
      )}

      <h2 className="page-title" style={{ fontSize: 20 }}>2 · Does the index track real fares?</h2>
      <RealPanels real={real} />

      {data.dgca && <DgcaPanel dgca={data.dgca} />}
      <p className="panel-note">{data.official?.note}</p>
    </>
  );
}

function Recovery({ rec, series }) {
  const m = rec.matched || {};
  const p = rec.pooled || {};
  const st = rec.outage_stress;
  return (
    <>
      <div className="grid-3">
        <Stat label="RMSE (index points)" value={m.rmse} />
        <Stat label="Correlation with truth" value={m.correlation} />
        <Stat label="95% band coverage" value={m.ci95_coverage_pct != null ? `${m.ci95_coverage_pct}%` : "—"} />
      </div>
      <div className="panel">
        <div className="panel-title">Recovered index vs noise-free truth</div>
        <p className="panel-note">{rec.what} {rec.truth_definition}</p>
        <ResponsiveContainer width="100%" height={300}>
          <ComposedChart data={series} margin={{ top: 10, right: 10, left: -14, bottom: 0 }}>
            <CartesianGrid stroke="var(--paper-line)" vertical={false} />
            <XAxis dataKey="date" tickFormatter={fmtDate} tick={{ fontSize: 11, fill: "var(--ink-500)" }} minTickGap={48} axisLine={{ stroke: "var(--paper-line)" }} tickLine={false} />
            <YAxis domain={["auto", "auto"]} tick={{ fontSize: 11, fill: "var(--ink-500)" }} axisLine={false} tickLine={false} width={40} />
            <Tooltip labelFormatter={fmtDate} formatter={(v) => (Array.isArray(v) ? v.map((x) => x.toFixed(2)).join(" – ") : v?.toFixed?.(2))} />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            <Area type="monotone" dataKey="band" name="95% sampling band" stroke="none" fill="var(--slate)" fillOpacity={0.16} isAnimationActive={false} />
            <Line type="monotone" dataKey="recovered" name="Recovered from noisy quotes" stroke="var(--ink-900)" strokeWidth={1.5} dot={false} isAnimationActive={false} />
            <Line type="monotone" dataKey="truth" name="Structural truth" stroke="var(--marigold)" strokeWidth={1.6} strokeDasharray="6 4" dot={false} isAnimationActive={false} />
          </ComposedChart>
        </ResponsiveContainer>
        <p className="panel-note" style={{ marginTop: 8 }}>
          Bias {m.bias}, MAE {m.mae}, worst day {m.max_abs_error} points over {m.n_days} days. The band
          covers the truth on {m.ci95_coverage_pct}% of days against a nominal 95%: it is an
          approximation that ignores weight and coverage uncertainty, and it is shown as measured.
        </p>
      </div>
      {st && (
        <div className="panel">
          <div className="panel-title">Source-outage stress test</div>
          <p className="panel-note">{st.scenario}. Any error is the design mistaking a change in
            <em> which sources are present</em> for a change in price.</p>
          <table className="data">
            <thead><tr><th>Design</th><th>Mean error after outage</th><th>Worst day</th><th>Overall RMSE</th></tr></thead>
            <tbody>
              <tr><td><strong>Matched</strong> (default)</td>
                <td className="num">{st.matched.mean_error_after_outage}</td>
                <td className="num">{st.matched.max_abs_error_after_outage}</td>
                <td className="num">{m.rmse}</td></tr>
              <tr><td>Pooled (legacy)</td>
                <td className="num">{st.pooled.mean_error_after_outage}</td>
                <td className="num">{st.pooled.max_abs_error_after_outage}</td>
                <td className="num">{p.rmse}</td></tr>
            </tbody>
          </table>
          <p className="panel-note" style={{ marginBottom: 0 }}>
            With stable coverage the two designs are equally accurate; the matched design's advantage
            is robustness when the source mix changes, which real collection guarantees will happen.
          </p>
        </div>
      )}
    </>
  );
}

function RealPanels({ real }) {
  const step = (p) => Object.fromEntries((p.official_step || []).map((s) => [s.date, s.official_monthly_held]));
  return (
    <>
      {real.panels.map((p) => (
        <div className="panel" key={p.mode}>
          <div className="panel-title">{p.mode}</div>
          {p.status !== "available" ? (
            <p className="panel-note">
              <strong>No real backtest yet.</strong> {p.detail}
            </p>
          ) : (
            <>
              <div className="grid-3">
                <Stat label="Collection days" value={p.n_days} />
                <Stat label="Overlap months" value={p.metrics?.n_months} />
                <Stat label="Direction agreement" value={p.metrics?.direction_agreement_pct != null ? `${p.metrics.direction_agreement_pct}%` : "need ≥2 MoM points"} />
              </div>
              <ResponsiveContainer width="100%" height={280}>
                <ComposedChart data={p.daily.map((r) => ({ date: r.date, apx: r.apx, official: step(p)[r.date] ?? null }))}
                               margin={{ top: 10, right: 10, left: -14, bottom: 0 }}>
                  <CartesianGrid stroke="var(--paper-line)" vertical={false} />
                  <XAxis dataKey="date" tickFormatter={fmtDate} tick={{ fontSize: 11, fill: "var(--ink-500)" }} minTickGap={40} axisLine={{ stroke: "var(--paper-line)" }} tickLine={false} />
                  <YAxis domain={["auto", "auto"]} tick={{ fontSize: 11, fill: "var(--ink-500)" }} axisLine={false} tickLine={false} width={40} />
                  <Tooltip labelFormatter={fmtDate} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Line type="monotone" dataKey="apx" name="airis (real observations)" stroke="var(--ink-900)" strokeWidth={1.6} dot={false} isAnimationActive={false} />
                  <Line type="monotone" dataKey="official" name="MoSPI monthly (held)" stroke="var(--marigold)" strokeWidth={1.6} strokeDasharray="6 4" dot={false} isAnimationActive={false} connectNulls />
                </ComposedChart>
              </ResponsiveContainer>
              <p className="panel-note">{p.metrics?.method}</p>
            </>
          )}
        </div>
      ))}
      {!real.has_real_backtest && (
        <div className="panel">
          <div className="panel-title">How to add real observations</div>
          <p className="panel-note"><code>{real.how_to_add}</code></p>
          <p className="panel-note" style={{ marginBottom: 0 }}>
            An index needs at least {real.min_days} collection days. The daily collection job
            appends to an audit log that seeding re-ingests, so a real series accumulates without
            anyone editing a database.
          </p>
        </div>
      )}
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
          <thead><tr><th>Series</th><th>Span</th><th>Change</th><th>What was published</th></tr></thead>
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
                <td className="wrap">Index {mospi.start_index} to {mospi.end_index}. CPI item, not the 72-sector average fare.</td>
              </tr>
            )}
          </tbody>
        </table>
      )}
      {traffic.routes?.length > 0 && (
        <table className="data">
          <thead><tr><th>Route</th><th>Published months</th><th>Mean passengers</th></tr></thead>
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
      <p className="panel-note" style={{ marginTop: 12, marginBottom: 0 }}>Source: {traffic.source}</p>
    </div>
  );
}

function Stat({ label, value }) {
  return (
    <div className="panel">
      <div className="hero-label">{label}</div>
      <div className="stat-value">{value ?? "—"}</div>
    </div>
  );
}
