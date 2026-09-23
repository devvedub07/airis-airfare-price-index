import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { PageError } from "../components/PageState.jsx";

export default function Quality() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.quality(30).then(setData).catch((e) => setError(e.message));
  }, []);

  if (error) {
    return <PageError eyebrow="airis · Pipeline integrity" title="Data quality report" error={error} />;
  }
  if (!data) return <div className="state-msg" role="status">Loading data-quality report…</div>;

  const { summary, by_source, recent_runs } = data;
  const reasonEntries = Object.entries(summary.by_reason || {});

  return (
    <>
      <div className="page-head">
        <div className="page-eyebrow">airis &middot; Pipeline integrity</div>
        <h1 className="page-title">Data quality report</h1>
        <p className="page-dek">
          Nothing scraped is silently dropped. Every quote is flagged, not deleted —
          so the rejection rate itself is a published quality indicator, the way a
          national statistical office would treat non-response.
        </p>
      </div>

      <div className="grid-3">
        <StatCard label="Quotes collected (30d)" value={summary.total.toLocaleString("en-IN")} />
        <StatCard label="Accepted into index" value={summary.accepted.toLocaleString("en-IN")} />
        <StatCard label="Rejection rate" value={`${summary.rejection_rate_pct}%`} accent />
      </div>

      <div className="grid-2">
        <div className="panel">
          <div className="panel-title">Rejection reasons</div>
          <p className="panel-note">out_of_band = parse/plausibility failure &middot; mad_outlier = flagged by robust outlier filter &middot; duplicate = same itinerary seen twice</p>
          <table className="data">
            <thead><tr><th>Reason</th><th>Count</th></tr></thead>
            <tbody>
              {reasonEntries.length === 0 && <tr><td colSpan={2} style={{ color: "var(--ink-500)" }}>No rejections in this window.</td></tr>}
              {reasonEntries.map(([reason, count]) => (
                <tr key={reason}><td><code>{reason}</code></td><td className="num">{count.toLocaleString("en-IN")}</td></tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="panel">
          <div className="panel-title">Source acceptance rate</div>
          <p className="panel-note">Share of each source's scraped quotes that survived cleaning.</p>
          {by_source.map((s) => (
            <div key={s.source} style={{ marginBottom: 12 }}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12.5, marginBottom: 4 }}>
                <span>{s.source}</span>
                <span className="num">{s.accept_rate_pct}% &middot; {s.quotes.toLocaleString("en-IN")} quotes</span>
              </div>
              <div className="quality-meter">
                <div className="track"><div className="fill" style={{ width: `${s.accept_rate_pct}%` }} /></div>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="panel">
        <div className="panel-title">Recent collection runs</div>
        <table className="data">
          <thead>
            <tr><th>Run</th><th>Mode</th><th>Data mode</th><th>Started</th><th>Collected</th><th>Rejected</th><th>Status</th></tr>
          </thead>
          <tbody>
            {recent_runs.map((r) => (
              <tr key={r.id}>
                <td className="num">#{r.id}</td>
                <td><span className="route-code">{r.mode}</span></td>
                <td><span className="route-code">{r.data_mode || "—"}</span></td>
                <td style={{ color: "var(--ink-500)" }}>{r.started_at ? new Date(r.started_at).toLocaleString("en-IN") : "—"}</td>
                <td className="num">{r.collected?.toLocaleString?.("en-IN") ?? "—"}</td>
                <td className="num">{r.rejected?.toLocaleString?.("en-IN") ?? "—"}</td>
                <td>{r.status}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function StatCard({ label, value, accent }) {
  return (
    <div className="panel">
      <div style={{ fontSize: 11.5, color: "var(--ink-500)", marginBottom: 8 }}>{label}</div>
      <div style={{
        fontFamily: "var(--font-display)", fontSize: 34, fontWeight: 600,
        color: accent ? "var(--marigold)" : "var(--ink-900)",
      }}>{value}</div>
    </div>
  );
}
