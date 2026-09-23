import React, { useEffect, useState } from "react";
import {
  ResponsiveContainer, ComposedChart, Line, Area, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ReferenceLine,
} from "recharts";
import { api } from "../api.js";
import DataModeBanner from "../components/DataModeBanner.jsx";
import { PageError } from "../components/PageState.jsx";

function fmtDate(d) {
  return new Date(d).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "2-digit" });
}

function ChangeChip({ value, label }) {
  if (value === null || value === undefined) return null;
  const dir = value >= 0 ? "up" : "down";
  const arrow = value >= 0 ? "\u2191" : "\u2193";
  return (
    <span className={`chip ${dir}`}>
      {arrow} {Math.abs(value).toFixed(2)}% <span style={{ color: "var(--ink-500)" }}>{label}</span>
    </span>
  );
}

export default function Overview() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [basis, setBasis] = useState("fare");

  useEffect(() => {
    setData(null);
    api.national(395, "CONTROLLED", basis).then(setData).catch((e) => setError(e.message));
  }, [basis]);

  if (error) return <PageError eyebrow="airis · National headline" title="Airfare Price Index" error={error} />;
  if (!data) return <div className="state-msg" role="status">Loading national index…</div>;

  const merged = data.series.map((s) => ({
    date: s.date,
    index_value: s.index_value,
    index_7d: s.index_7d,
    index_sa: s.index_sa,
    band: s.ci_low != null && s.ci_high != null ? [s.ci_low, s.ci_high] : null,
    forecast: null,
  }));
  const saAvailable = data.seasonal_adjustment?.available;
  const lastActualDate = merged.length ? merged[merged.length - 1].date : null;
  const forecastPoints = data.forecast.map((f) => ({
    date: f.date, index_value: null, index_sa: null, forecast: f.index_value,
  }));
  // bridge the two series so the forecast line connects to the last actual point
  if (merged.length) {
    forecastPoints.unshift({
      date: merged[merged.length - 1].date,
      forecast: merged[merged.length - 1].index_value,
    });
  }
  const chartData = [...merged, ...forecastPoints];

  const cpi = data.cpi_contribution;

  return (
    <>
      <PageHead />
      <DataModeBanner />

      <div className="panel">
        <div className="hero-row">
          <div>
            <div className="hero-number">{data.latest.index_value.toFixed(1)}</div>
            <div className="hero-label">airis National &middot; base period = 100</div>
          </div>
          <div className="chip-row">
            <ChangeChip value={data.latest.mom_pct} label="MoM" />
            <ChangeChip value={data.latest.yoy_pct} label="YoY" />
            {data.latest.std_error != null && (
              <span className="chip" title="Approximate sampling standard error">
                ± {(1.96 * data.latest.std_error).toFixed(2)} pts (95%)
              </span>
            )}
            <span className="chip">
              {data.latest.coverage_pct?.toFixed(0)}% basket coverage · {fmtDate(data.latest.date)} · {data.latest.data_mode}
            </span>
          </div>
        </div>

        <div className="chip-row" style={{ marginBottom: 8 }}>
          <button type="button" className="text-btn" disabled={basis === "fare"}
                  onClick={() => setBasis("fare")}>Total fare (what the traveller pays)</button>
          <button type="button" className="text-btn" disabled={basis === "base_fare"}
                  onClick={() => setBasis("base_fare")}>Base fare (ex taxes, UDF, convenience fee)</button>
        </div>
        <div className="chip-row" style={{ marginBottom: 8 }}>
          <a className="text-btn" href={`/api/index/national/export?format=csv&basis=${basis}`}>
            Download CSV
          </a>
          <a className="text-btn" href={`/api/index/national/export?format=json&basis=${basis}`}>
            Download JSON
          </a>
        </div>
        <ResponsiveContainer width="100%" height={340}>
          <ComposedChart data={chartData} margin={{ top: 10, right: 10, left: -14, bottom: 0 }}>
            <CartesianGrid stroke="var(--paper-line)" vertical={false} />
            <XAxis
              dataKey="date"
              tickFormatter={fmtDate}
              tick={{ fontSize: 11, fill: "var(--ink-500)" }}
              minTickGap={48}
              axisLine={{ stroke: "var(--paper-line)" }}
              tickLine={false}
            />
            <YAxis
              domain={["auto", "auto"]}
              tick={{ fontSize: 11, fill: "var(--ink-500)" }}
              axisLine={false}
              tickLine={false}
              width={40}
            />
            <Tooltip
              labelFormatter={fmtDate}
              formatter={(v, name) => [v?.toFixed?.(2), name]}
              contentStyle={{ fontSize: 12.5, border: "1px solid var(--paper-line)", borderRadius: 6 }}
            />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            <ReferenceLine y={100} stroke="var(--ink-300)" strokeDasharray="3 3" />
            <Area
              type="monotone" dataKey="band" name="95% sampling band"
              stroke="none" fill="var(--slate)" fillOpacity={0.16} isAnimationActive={false}
            />
            <Line
              type="monotone" dataKey="index_value" name="Daily index"
              stroke="var(--ink-300)" strokeWidth={1} dot={false} isAnimationActive={false}
            />
            <Line
              type="monotone" dataKey="index_7d" name="7-day average"
              stroke="var(--ink-900)" strokeWidth={2.2} dot={false} isAnimationActive={false}
            />
            {saAvailable && (
              <Line
                type="monotone" dataKey="index_sa" name="Seasonally adjusted"
                stroke="var(--slate)" strokeWidth={1.8} dot={false} isAnimationActive={false}
              />
            )}
            <Line
              type="monotone" dataKey="forecast" name="30-day nowcast"
              stroke="var(--marigold)" strokeWidth={1.8} strokeDasharray="5 4" dot={false} isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
        {!saAvailable && (
          <p className="panel-note" style={{ marginTop: 8 }}>
            Seasonally adjusted series withheld: {data.seasonal_adjustment?.reason}
          </p>
        )}
        <p className="panel-note" style={{ marginTop: 4 }}>
          The daily line carries a weekly cycle from departure-weekday premiums; the 7-day average is the readable headline. Method: <code>{data.method}</code> · basis: <code>{data.basis}</code>. The shaded band is
          an approximate sampling error (within-cell dispersion and base-period noise); it does
          not cover weight or coverage uncertainty.
        </p>
      </div>

      {data.contributions?.length > 0 && (
        <div className="panel">
          <div className="panel-title">Why the national number moved (latest day)</div>
          <p className="panel-note">Weighted route contributions to the day-on-day national change. This is explainability, not a black-box average.</p>
          <table className="data">
            <thead><tr><th>Route</th><th>Weight</th><th>Contribution</th></tr></thead>
            <tbody>
              {data.contributions.map((c) => (
                <tr key={c.route_code}>
                  <td><code>{c.route_code}</code> {c.label}</td>
                  <td className="num">{(c.weight * 100).toFixed(1)}%</td>
                  <td className="num">{c.contribution >= 0 ? "+" : ""}{c.contribution.toFixed(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="grid-2">
        <div className="panel">
          <div className="panel-title">Contribution to headline CPI</div>
          <p className="panel-note">
            Airfare's estimated weight inside the CPI basket is small, but its volatility
            means it can move the transport sub-index sharply within a single month.
          </p>
          <table className="data">
            <tbody>
              <tr>
                <td>Illustrative airfare weight in CPI basket</td>
                <td className="num">{cpi.weight_pct}%</td>
              </tr>
              <tr>
                <td>Latest YoY airfare inflation (airis)</td>
                <td className="num">{cpi.yoy_pct !== null ? `${cpi.yoy_pct}%` : "—"}</td>
              </tr>
              <tr>
                <td>Estimated contribution to headline CPI (YoY)</td>
                <td className="num">{cpi.contribution_pp !== null ? `${cpi.contribution_pp} pp` : "—"}</td>
              </tr>
              <tr>
                <td>Estimated contribution to headline CPI (MoM)</td>
                <td className="num">{cpi.mom_contribution_pp !== null ? `${cpi.mom_contribution_pp} pp` : "—"}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div className="panel">
          <div className="panel-title">Reading this chart</div>
          <p className="panel-note" style={{ marginBottom: 12 }}>
            The <strong>daily index</strong> (black) is the raw two-tier aggregate.
            The <strong>seasonally adjusted</strong> line (slate) removes the recurring
            May–June and festive-season bumps so month-to-month change reflects
            genuine price movement. The <strong>nowcast</strong> (amber, dashed) is a
            Holt linear-trend projection — indicative only.
          </p>
          <p className="panel-note" style={{ marginBottom: 0 }}>
            Base period = first 30 days of collection, index = 100.
          </p>
        </div>
      </div>
    </>
  );
}

function PageHead() {
  return (
    <div className="page-head">
      <div className="page-eyebrow">airis &middot; National headline</div>
      <h1 className="page-title">Airfare Price Index</h1>
      <p className="page-dek">
        Daily airfare index for SIH26056. CPI airfare is lagged; this series is a
        price surface with coverage, not a mean. The headline chart is the CONTROLLED
        simulator, which validates the engine. Open Validation for the engine-recovery test and,
        once real observations are loaded, the comparison with MoSPI.
      </p>
    </div>
  );
}

