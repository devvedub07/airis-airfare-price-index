import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import DataModeBanner from "../components/DataModeBanner.jsx";
import { PageError } from "../components/PageState.jsx";

const PARTS = [
  ["base_fare", "Base fare", "var(--ink-900)"],
  ["taxes", "Taxes (GST, airport charges)", "var(--slate)"],
  ["udf_fee", "User development fee (UDF)", "var(--marigold)"],
  ["convenience_fee", "Convenience fee", "#b5493a"],
];
const inr = (v) => `₹${Math.round(v).toLocaleString("en-IN")}`;

export default function Quality() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => { api.quality(30).then(setData).catch((e) => setError(e.message)); }, []);

  if (error) return <PageError eyebrow="AIRIS · Data quality" title="Every fare checked, nothing deleted" error={error} />;
  if (!data) return <div className="state-msg" role="status">Loading the data-quality report…</div>;

  const { summary, by_source, recent_runs, funnel, components, fare_class } = data;
  const rejected = summary.total - summary.accepted;
  const maxStep = Math.max(1, ...(funnel?.steps || []).map((s) => s.count));
  const classes = Object.entries(fare_class || {});
  const classTotal = classes.reduce((a, [, v]) => a + v, 0) || 1;

  return (
    <>
      <div className="page-head">
        <div className="page-eyebrow">AIRIS · Data quality</div>
        <h1 className="page-title">Every fare checked, nothing deleted</h1>
        <p className="page-dek" style={{ maxWidth: "80ch" }}>
          Before a fare can move the index it passes seven checks. A fare that fails is kept, with the reason,
          so the rejection rate is itself a published quality indicator, the way a statistics office treats
          non-response. Last 30 days shown.
        </p>
      </div>
      <DataModeBanner />

      <div className="kpis">
        <div className="kpi"><span className="k-label">Fares collected</span>
          <span className="k-value">{summary.total.toLocaleString("en-IN")}</span>
          <span className="k-sub">every quote, including sold-out and failed reads</span></div>
        <div className="kpi accent"><span className="k-label">Used in the index</span>
          <span className="k-value">{summary.accepted.toLocaleString("en-IN")}</span>
          <span className="k-sub">{(100 - summary.rejection_rate_pct).toFixed(1)}% passed every check</span></div>
        <div className="kpi"><span className="k-label">Held back, with a reason</span>
          <span className="k-value">{rejected.toLocaleString("en-IN")}</span>
          <span className="k-sub">{summary.rejection_rate_pct}% · stored, never silently dropped</span></div>
        <div className="kpi"><span className="k-label">Fare class recorded</span>
          <span className="k-value" style={{ fontSize: 26 }}>
            {classes.map(([k, v]) => `${k.charAt(0)}${k.slice(1).toLowerCase()} ${Math.round((100 * v) / classTotal)}%`).join(" · ") || "n/a"}
          </span>
          <span className="k-sub">stored with origin, destination, carrier, horizon and price split</span></div>
      </div>

      <div className="grid-2" style={{ gridTemplateColumns: "1.25fr 1fr" }}>
        <div className="panel">
          <div className="panel-title">The seven checks: what was held back, and why</div>
          <p className="panel-note">{funnel.collected.toLocaleString("en-IN")} fares in, {funnel.accepted.toLocaleString("en-IN")} used. No price is ever recorded as ₹0.</p>
          {funnel.steps.map((s) => (
            <div className="hbar" key={s.reason} style={{ gridTemplateColumns: "250px minmax(0,1fr) 70px" }}>
              <span>{s.label}<span className="sub">{s.explain}</span></span>
              <span className="track"><span className="fill" style={{ left: 0, width: `${(100 * s.count) / maxStep}%`, background: "var(--marigold)" }} /></span>
              <span className="val">{s.count.toLocaleString("en-IN")}</span>
            </div>
          ))}
        </div>

        <div className="panel">
          <div className="panel-title">What a fare is made of</div>
          <p className="panel-note">Average ticket split into base fare, taxes, UDF and convenience fee, by where it was sold. The index can follow the total or the base fare alone.</p>
          {components?.available ? components.rows.map((r) => (
            <div key={r.channel} style={{ marginBottom: 14 }}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13.5 }}>
                <strong>{r.channel}</strong>
                <span className="num">{inr(r.total)} average · {r.quotes.toLocaleString("en-IN")} fares</span>
              </div>
              <div className="stack">
                {PARTS.map(([k, lab, col]) => r[k] > 0 && (
                  <span key={k} title={`${lab}: ${inr(r[k])}`} style={{ width: `${(100 * r[k]) / r.total}%`, background: col }}>
                    {(100 * r[k]) / r.total > 7 ? inr(r[k]) : ""}
                  </span>
                ))}
              </div>
              <div style={{ fontSize: 12, color: "var(--ink-500)" }}>
                Taxes {inr(r.taxes)} · UDF {inr(r.udf_fee)} · Convenience fee {inr(r.convenience_fee)}
              </div>
            </div>
          )) : <p className="panel-note">No fare components available for this data.</p>}
          <div className="legend">{PARTS.map(([k, lab, col]) => <span key={k}><i style={{ background: col }} />{lab}</span>)}</div>
        </div>
      </div>

      <div className="grid-2" style={{ gridTemplateColumns: "1fr 1.25fr" }}>
        <div className="panel">
          <div className="panel-title">Share of each source's fares that passed</div>
          <p className="panel-note">Demo sources simulate airline and OTA sales channels.</p>
          {by_source.map((s) => (
            <div className="hbar" key={s.source} style={{ gridTemplateColumns: "120px minmax(0,1fr) 120px" }}>
              <code>{s.source}</code>
              <span className="track"><span className="fill" style={{ left: 0, width: `${s.accept_rate_pct}%`, background: "var(--positive)" }} /></span>
              <span className="val">{s.accept_rate_pct}%<span className="sub">{s.quotes.toLocaleString("en-IN")} fares</span></span>
            </div>
          ))}
        </div>
        <div className="panel">
          <div className="panel-title">Collection runs (audit log)</div>
          <table className="data">
            <thead><tr><th>Run</th><th>Type</th><th>Started</th><th className="num">Collected</th><th className="num">Held back</th><th>Status</th></tr></thead>
            <tbody>
              {recent_runs.map((r) => (
                <tr key={r.id}>
                  <td>#{r.id}</td>
                  <td>{r.mode === "synthetic" ? "Simulated history" : r.mode === "live" ? "Live collection" : "Import"}</td>
                  <td>{r.started_at ? new Date(r.started_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }) : "n/a"}</td>
                  <td className="num">{r.collected?.toLocaleString("en-IN")}</td>
                  <td className="num">{r.rejected?.toLocaleString("en-IN")}</td>
                  <td><span className={`pill ${r.status === "complete" ? "ok" : "wait"}`}>{r.status}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}
