import React, { useEffect, useMemo, useState } from "react";
import {
  ResponsiveContainer, ComposedChart, Line, Area, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
} from "recharts";
import { api } from "../api.js";
import DataModeBanner from "../components/DataModeBanner.jsx";
import { PageError } from "../components/PageState.jsx";

const fmtDate = (d) => new Date(d).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "2-digit" });

export default function Validation() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => { api.validation().then(setData).catch((e) => setError(e.message)); }, []);

  const series = useMemo(() => (data?.engine_recovery?.series || []).map((r) => ({
    date: r.date, recovered: r.recovered, truth: r.truth,
    band: r.std_error != null ? [r.recovered - 1.96 * r.std_error, r.recovered + 1.96 * r.std_error] : null,
  })), [data]);

  if (error) return <PageError eyebrow="AIRIS · Validation" title="Can the number be trusted?" error={error} />;
  if (!data) return <div className="state-msg" role="status">Loading validation…</div>;

  const rec = data.engine_recovery || {};
  const m = rec.matched || {};
  const st = rec.outage_stress;
  const real = data.real_data;
  const bench = data.dgca?.average_fare?.statements?.[0];
  const mospi = bench?.mospi_same_span;
  const hasReal = real?.has_real_backtest;

  const STEPS = [
    ["Collect daily", "80 route × horizon prices per source, every morning", "ok", "Built · tested"],
    ["Clean & index", "Seven checks, then the two-tier index with its margin of error", "ok", "Built · tested"],
    ["Average to months", "Daily APIx averaged to the calendar month DGCA and CPI use", "ok", "Built · tested"],
    ["Compare with benchmarks", "DGCA average fare and MoSPI CPI airfare, same months", "ok", "Benchmarks loaded"],
    ["30-day backtest report", "Error, correlation and direction agreement after 30 real days", hasReal ? "ok" : "wait",
      hasReal ? "Available" : "Needs 30 days of real fares"],
  ];

  return (
    <>
      <div className="page-head">
        <div className="page-eyebrow">AIRIS · Validation</div>
        <h1 className="page-title">Can the number be trusted?</h1>
        <p className="page-dek" style={{ maxWidth: "84ch" }}>
          Two separate questions. First: does the method recover the right answer when we know what it is?
          That is tested below on simulated fares with a known truth. Second: does APIx track real fares?
          That is the 30-day backtest against DGCA and MoSPI, which runs on real collected fares only.
        </p>
      </div>
      <DataModeBanner />

      <div className="section-title"><span className="n">01</span>Does the method recover a known truth?</div>
      <div className="kpis">
        <div className="kpi accent"><span className="k-label">Typical error (RMSE)</span>
          <span className="k-value big">{m.rmse?.toFixed(2)}</span>
          <span className="k-sub">index points on a base of 100, over {m.n_days} days</span></div>
        <div className="kpi"><span className="k-label">Correlation with the truth</span>
          <span className="k-value">{m.correlation?.toFixed(4)}</span>
          <span className="k-sub">1.0 would be a perfect match</span></div>
        <div className="kpi"><span className="k-label">Margin of error covers the truth</span>
          <span className="k-value">{m.ci95_coverage_pct}%</span>
          <span className="k-sub">of days, against a nominal 95%: reported as measured</span></div>
        <div className="kpi"><span className="k-label">A whole website goes offline</span>
          <span className="k-value">{st?.matched?.outage_shift != null ? `${st.matched.outage_shift >= 0 ? "+" : ""}${st.matched.outage_shift.toFixed(2)}` : "n/a"}</span>
          <span className="k-sub">points of index shift (a plain average shifts {st?.pooled?.outage_shift?.toFixed(2)})</span></div>
      </div>

      <div className="grid-2" style={{ gridTemplateColumns: "1.6fr 1fr" }}>
        <div className="panel" style={{ marginTop: 0 }}>
          <div className="panel-title">Index recovered from noisy fares vs the known truth</div>
          <p className="panel-note">The truth is the same calculation on noise-free prices. The two lines overlap.</p>
          <ResponsiveContainer width="100%" height={300}>
            <ComposedChart data={series} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
              <CartesianGrid stroke="var(--paper-line)" vertical={false} />
              <XAxis dataKey="date" tickFormatter={fmtDate} minTickGap={56} tick={{ fontSize: 12, fill: "var(--ink-500)" }} axisLine={{ stroke: "var(--paper-line)" }} tickLine={false} />
              <YAxis domain={["auto", "auto"]} tick={{ fontSize: 12, fill: "var(--ink-500)" }} axisLine={false} tickLine={false} width={44} />
              <Tooltip labelFormatter={fmtDate} formatter={(v, n) => [Array.isArray(v) ? v.map((x) => x.toFixed(1)).join(" to ") : v?.toFixed?.(2), n]} />
              <Legend wrapperStyle={{ fontSize: 13 }} />
              <Area type="monotone" dataKey="band" name="95% margin of error" stroke="none" fill="var(--slate)" fillOpacity={0.16} isAnimationActive={false} />
              <Line type="monotone" dataKey="recovered" name="AIRIS, from noisy fares" stroke="var(--ink-900)" strokeWidth={1.6} dot={false} isAnimationActive={false} />
              <Line type="monotone" dataKey="truth" name="Known truth" stroke="var(--marigold)" strokeWidth={1.8} strokeDasharray="6 4" dot={false} isAnimationActive={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        {st && (
          <div className="panel" style={{ marginTop: 0 }}>
            <div className="panel-title">Stress test: a website disappears</div>
            <p className="panel-note">
              The priciest source stops responding halfway through. Real prices did not change, so the index
              should not move either.
            </p>
            <table className="data">
              <thead><tr><th>Design</th><th className="num">Shift caused by the outage</th><th className="num">Worst day</th></tr></thead>
              <tbody>
                <tr><td><strong>AIRIS (matched)</strong></td>
                  <td className="num"><strong>{st.matched.outage_shift?.toFixed(2)}</strong></td>
                  <td className="num">{st.matched.max_abs_error_after_outage?.toFixed(2)}</td></tr>
                <tr><td>Plain average</td>
                  <td className="num">{st.pooled.outage_shift?.toFixed(2)}</td>
                  <td className="num">{st.pooled.max_abs_error_after_outage?.toFixed(2)}</td></tr>
              </tbody>
            </table>
            <p className="panel-note" style={{ marginTop: 12, marginBottom: 0 }}>
              AIRIS compares each website only with itself, so losing one changes coverage, not the price level.
            </p>
          </div>
        )}
      </div>

      <div className="section-title"><span className="n">02</span>30-day backtest against DGCA and MoSPI</div>
      <div className="flow">
        {STEPS.map(([h, p, cls, lab], i) => (
          <div className="step" key={h}>
            <span className={`pill ${cls}`}>{lab}</span>
            <h5>{i + 1}. {h}</h5>
            <p>{p}</p>
          </div>
        ))}
      </div>

      <div className="grid-2" style={{ gridTemplateColumns: "1fr 1fr", marginTop: 20 }}>
        {bench && mospi && (
          <div className="panel" style={{ marginTop: 0 }}>
            <div className="panel-title">The public benchmarks already agree with each other</div>
            <p className="panel-note">Same period, March 2025 to June 2026. These are the series the backtest compares APIx against.</p>
            <div className="kpis" style={{ gridTemplateColumns: "1fr 1fr", marginBottom: 8 }}>
              <div className="kpi"><span className="k-label">DGCA average airfare, 72 sectors</span>
                <span className="k-value up">+{bench.change_pct}%</span>
                <span className="k-sub">Ministry of Civil Aviation, Rajya Sabha reply</span></div>
              <div className="kpi"><span className="k-label">MoSPI CPI airfare item</span>
                <span className="k-value up">+{mospi.change_pct}%</span>
                <span className="k-sub">index {mospi.start_index} to {mospi.end_index} (eSankhyiki)</span></div>
            </div>
            <p className="panel-note" style={{ marginBottom: 0 }}>DGCA has not published its route table, so the backtest uses the 72-sector aggregate and the monthly CPI item.</p>
          </div>
        )}
        <div className="panel" style={{ marginTop: 0 }}>
          <div className="panel-title">Real fares so far</div>
          {real.panels.map((p) => (
            <div key={p.mode} className="hbar" style={{ gridTemplateColumns: "180px 1fr auto" }}>
              <span>{p.mode === "REAL_LIVE" ? "Live collection" : "Imported real panel"}</span>
              <span className="d" style={{ fontSize: 12.5, color: "var(--ink-500)" }}>{p.status === "available" ? `${p.n_days} days` : p.detail}</span>
              <span className={`pill ${p.status === "available" ? "ok" : "wait"}`}>{p.status === "available" ? "Backtest ready" : `0 of ${real.min_days >= 30 ? real.min_days : 30} days`}</span>
            </div>
          ))}
          <p className="panel-note" style={{ marginTop: 12, marginBottom: 0 }}>
            Real fares only enter with a provenance record (source, licence, collector, method, period) that
            states they are not simulated. Anything else is refused.
          </p>
        </div>
      </div>
    </>
  );
}
