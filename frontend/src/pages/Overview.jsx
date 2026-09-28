import React, { useEffect, useMemo, useState } from "react";
import {
  ResponsiveContainer, ComposedChart, Line, Area, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ReferenceLine,
} from "recharts";
import { api } from "../api.js";
import DataModeBanner from "../components/DataModeBanner.jsx";
import { PageError } from "../components/PageState.jsx";

const FREQS = [
  { key: "daily", label: "Daily" },
  { key: "weekly", label: "Weekly" },
  { key: "monthly", label: "Monthly" },
];
const BASES = [
  { key: "fare", label: "Total fare" },
  { key: "base_fare", label: "Base fare only" },
];

const fmt = (d, freq) => new Date(d).toLocaleDateString("en-IN",
  freq === "monthly" ? { month: "short", year: "2-digit" } : { day: "2-digit", month: "short", year: "2-digit" });
const signed = (v, dp = 2) => (v == null || Number.isNaN(v) ? "n/a" : `${v >= 0 ? "+" : ""}${v.toFixed(dp)}%`);

export function Seg({ label, options, value, onChange }) {
  return (
    <span>
      {label && <span className="seg-label">{label}</span>}
      <span className="seg" role="group" aria-label={label}>
        {options.map((o) => (
          <button key={o.key} type="button" className={value === o.key ? "on" : ""}
                  aria-pressed={value === o.key} onClick={() => onChange(o.key)}>
            {o.label}
          </button>
        ))}
      </span>
    </span>
  );
}

export default function Overview() {
  const [daily, setDaily] = useState(null);
  const [agg, setAgg] = useState(null);
  const [error, setError] = useState(null);
  const [basis, setBasis] = useState("fare");
  const [freq, setFreq] = useState("daily");

  useEffect(() => {
    setError(null);
    api.national(395, "CONTROLLED", basis).then(setDaily).catch((e) => setError(e.message));
  }, [basis]);

  useEffect(() => {
    if (freq === "daily") { setAgg(null); return; }
    const call = freq === "weekly" ? api.weekly : api.monthly;
    call("CONTROLLED", basis).then(setAgg).catch((e) => setError(e.message));
  }, [freq, basis]);

  const chart = useMemo(() => {
    if (!daily) return [];
    if (freq === "daily") {
      const rows = daily.series.map((s) => ({
        date: s.date, index_value: s.index_value, index_7d: s.index_7d,
        band: s.ci_low != null && s.ci_high != null ? [s.ci_low, s.ci_high] : null,
      }));
      daily.forecast.forEach((f) => rows.push({ date: f.date, forecast: f.index_value }));
      if (rows.length && daily.forecast.length) {
        const i = daily.series.length - 1;
        rows[i] = { ...rows[i], forecast: daily.series[i].index_7d ?? daily.series[i].index_value };
      }
      return rows;
    }
    return (agg?.series || []).map((s) => ({ date: s.date, index_value: s.index_value, change_pct: s.change_pct }));
  }, [daily, agg, freq]);

  if (error) {
    return <PageError eyebrow="AIRIS · Overview" title="Airfare Price Index (APIx)" error={error} />;
  }
  if (!daily) return <div className="state-msg" role="status">Loading the index…</div>;

  const L = daily.latest;
  const last = daily.series[daily.series.length - 1];
  const aggLast = agg?.series?.[agg.series.length - 1];
  const aggPrev = agg?.series?.[agg.series.length - 2];
  const moves = daily.contributions || [];
  const maxMove = Math.max(0.001, ...moves.map((c) => Math.abs(c.contribution)));

  return (
    <>
      <div className="page-head">
        <div className="page-eyebrow">AIRIS · National headline</div>
        <h1 className="page-title">Airfare Price Index (APIx)</h1>
        <p className="page-dek" style={{ maxWidth: "78ch" }}>
          One number for what India pays to fly, updated every day. It follows 16 of the busiest
          domestic routes at 5 booking horizons (1 to 45 days ahead), weighted by how many people fly
          each route. Base period = 100.
        </p>
      </div>
      <DataModeBanner />

      <div className="kpis">
        <div className="kpi accent">
          <span className="k-label">APIx today ({fmt(L.date)})</span>
          <span className="k-value big">{L.index_value.toFixed(1)}</span>
          <span className="k-sub">7-day average {last.index_7d?.toFixed(1) ?? "n/a"} · base period = 100</span>
        </div>
        <div className="kpi">
          <span className="k-label">Month on month</span>
          <span className={`k-value ${L.mom_pct >= 0 ? "up" : "down"}`}>{signed(L.mom_pct)}</span>
          <span className="k-sub">this month's average so far vs last month</span>
        </div>
        <div className="kpi">
          <span className="k-label">Year on year</span>
          <span className={`k-value ${L.yoy_pct >= 0 ? "up" : "down"}`}>{signed(L.yoy_pct)}</span>
          <span className="k-sub">monthly average vs the same month last year</span>
        </div>
        <div className="kpi">
          <span className="k-label">Margin of error (95%)</span>
          <span className="k-value">± {L.std_error != null ? (1.96 * L.std_error).toFixed(2) : "n/a"}</span>
          <span className="k-sub">index points · {L.coverage_pct?.toFixed(0)}% of the route basket observed today</span>
        </div>
      </div>

      <div className="panel">
        <div className="toolbar">
          <Seg label="Frequency" options={FREQS} value={freq} onChange={setFreq} />
          <Seg label="Price" options={BASES} value={basis} onChange={setBasis} />
          <span className="spacer" />
          <a className="btn" href={`/api/index/national/export?format=csv&basis=${basis}`}>Download CSV</a>
          <a className="btn" href={`/api/index/national/export?format=json&basis=${basis}`}>Download JSON</a>
        </div>
        {freq !== "daily" && aggLast && (
          <p className="panel-note" style={{ marginTop: -4 }}>
            Latest {freq === "weekly" ? "week" : "month"} ({fmt(aggLast.date, freq)}{" "}
            {aggLast.date >= (agg.latest_complete || "").slice(0, 7) ? "so far" : ""}):{" "}
            <strong>{aggLast.index_value.toFixed(1)}</strong>, {signed(aggLast.change_pct)} vs the previous {freq === "weekly" ? "week" : "month"}
            {aggPrev ? ` (${aggPrev.index_value.toFixed(1)})` : ""}.
          </p>
        )}
        <ResponsiveContainer width="100%" height={380}>
          <ComposedChart data={chart} margin={{ top: 8, right: 16, left: -8, bottom: 0 }}>
            <CartesianGrid stroke="var(--paper-line)" vertical={false} />
            <XAxis dataKey="date" tickFormatter={(d) => fmt(d, freq)} minTickGap={48}
                   tick={{ fontSize: 12, fill: "var(--ink-500)" }} axisLine={{ stroke: "var(--paper-line)" }} tickLine={false} />
            <YAxis domain={["auto", "auto"]} tick={{ fontSize: 12, fill: "var(--ink-500)" }} axisLine={false} tickLine={false} width={48} />
            <Tooltip labelFormatter={(d) => fmt(d, freq)}
                     formatter={(v, n) => [Array.isArray(v) ? v.map((x) => x.toFixed(1)).join(" to ") : v?.toFixed?.(2), n]} />
            <Legend wrapperStyle={{ fontSize: 13 }} />
            <ReferenceLine y={100} stroke="var(--ink-300)" strokeDasharray="3 3" />
            {freq === "daily" ? (
              <>
                <Area type="monotone" dataKey="band" name="95% margin of error" stroke="none"
                      fill="var(--slate)" fillOpacity={0.16} isAnimationActive={false} />
                <Line type="monotone" dataKey="index_value" name="Daily APIx" stroke="var(--ink-300)"
                      strokeWidth={1} dot={false} isAnimationActive={false} />
                <Line type="monotone" dataKey="index_7d" name="7-day average" stroke="var(--ink-900)"
                      strokeWidth={2.4} dot={false} isAnimationActive={false} />
                <Line type="monotone" dataKey="forecast" name="30-day projection" stroke="var(--marigold)"
                      strokeWidth={2} strokeDasharray="6 4" dot={false} isAnimationActive={false} />
              </>
            ) : (
              <>
                <Bar dataKey="index_value" name={freq === "weekly" ? "Weekly APIx" : "Monthly APIx (CPI frequency)"}
                     fill="var(--slate)" radius={[3, 3, 0, 0]} isAnimationActive={false} />
                <Line type="monotone" dataKey="index_value" name="trend" stroke="var(--ink-900)" strokeWidth={1.6}
                      dot={false} legendType="none" isAnimationActive={false} />
              </>
            )}
          </ComposedChart>
        </ResponsiveContainer>
        <p className="panel-note" style={{ marginTop: 10, marginBottom: 0 }}>
          {freq === "daily"
            ? "The grey daily line has a weekly rhythm (Friday and Sunday flights cost more); the black 7-day average is the readable trend. The shaded band is the sampling margin of error."
            : `${freq === "weekly" ? "Weekly" : "Monthly"} APIx is the average of the daily index over the ${freq === "weekly" ? "Monday to Sunday week" : "calendar month, the frequency at which CPI is published"}.`}
          {basis === "base_fare" && " Base fare excludes taxes, the airport user-development fee (UDF) and convenience fees."}
        </p>
      </div>

      <div className="grid-2">
        {moves.length > 0 && (
          <div className="panel">
            <div className="panel-title">What moved the index today</div>
            <p className="panel-note">Each route's share of the day-on-day change, in index points. Every movement traces back to routes and fares.</p>
            {moves.slice(0, 7).map((c) => (
              <div className="hbar" key={c.route_code}>
                <span>{c.label}<span className="sub">{(c.weight * 100).toFixed(1)}% of travellers in the basket</span></span>
                <span className="track">
                  <span className="fill" style={{
                    left: c.contribution >= 0 ? "50%" : `${50 - (50 * Math.abs(c.contribution)) / maxMove}%`,
                    width: `${(50 * Math.abs(c.contribution)) / maxMove}%`,
                    background: c.contribution >= 0 ? "var(--negative)" : "var(--positive)",
                  }} />
                </span>
                <span className="val">{c.contribution >= 0 ? "+" : ""}{c.contribution.toFixed(2)}</span>
              </div>
            ))}
          </div>
        )}
        <div className="panel">
          <div className="panel-title">How APIx feeds the CPI</div>
          <p className="panel-note">
            The monthly APIx is a drop-in price relative for the CPI item <code>07.3.3.1.2.01 Airfare</code>.
            Its effect on headline inflation is the item weight times the airfare change.
          </p>
          <table className="data">
            <tbody>
              <tr><td>APIx year-on-year change</td><td className="num">{signed(daily.cpi_contribution?.yoy_pct ?? null)}</td></tr>
              <tr><td>Airfare weight in CPI (set by MoSPI; demo value)</td><td className="num">{daily.cpi_contribution?.weight_pct}%</td></tr>
              <tr><td>Contribution to headline CPI, year on year</td><td className="num">{daily.cpi_contribution?.contribution_pp ?? "n/a"} pp</td></tr>
            </tbody>
          </table>
          <p className="panel-note" style={{ marginTop: 12, marginBottom: 0 }}>
            The 30-day projection (dashed) is a Holt trend line: indicative, not a forecast of record.
          </p>
        </div>
      </div>
    </>
  );
}
