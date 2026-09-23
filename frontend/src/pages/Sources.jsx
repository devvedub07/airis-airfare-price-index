import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import DataModeBanner from "../components/DataModeBanner.jsx";
import { PageError } from "../components/PageState.jsx";

export default function Sources() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [live, setLive] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.sources().then(setData).catch((e) => setError(e.message));
  }, []);

  async function ping() {
    setBusy(true);
    try {
      const r = await api.collectLive();
      setLive(r);
      const next = await api.sources();
      setData(next);
    } catch (e) {
      const why = e.response?.data?.detail || e.message;
      setLive({ health: "NOT_RUN", detail: why, quotes: 0 });
    } finally {
      setBusy(false);
    }
  }

  if (error) {
    return <PageError eyebrow="airis · Access constraints" title="Source health & policy" error={error} />;
  }
  if (!data) return <div className="state-msg" role="status">Loading source registry…</div>;

  return (
    <>
      <div className="page-head">
        <div className="page-eyebrow">airis · Access constraints</div>
        <h1 className="page-title">Source health &amp; policy</h1>
        <p className="page-dek">{data.principle}</p>
      </div>
      <DataModeBanner />
      <div className="panel">
        <button type="button" className="text-btn" onClick={ping} disabled={busy}>
          {busy ? "Requesting…" : "Collect Akasa public fare sheet (DEL-BOM)"}
        </button>
        {live && (
          <p className="panel-note">
            Last live attempt: <code>{live.health}</code> — {live.detail} ({live.quotes} quotes
            {live.data_mode ? `, ${live.data_mode}` : ""}
            {live.fares?.length ? `, ₹${live.fares.join(" / ₹")}` : ""}).
            {live.date_verified_quotes === 0 && live.quotes > 0
              ? " None of these quotes had a confirmed departure date, so none are indexed."
              : ""}
            {live.health === "JS_REQUIRED"
              ? " Install Playwright so the JS fare page can be rendered."
              : ""}
            {live.health === "BLOCKED"
              ? " The source served a block/WAF page; no wall was bypassed."
              : ""}
          </p>
        )}
      </div>
      <div className="panel">
        <div className="panel-title">What we exclude, and why</div>
        <ul className="panel-note">
          {(data.exclusions || []).map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
        {data.collection_ops && (
          <p className="panel-note">
            Collector egress: <code>{data.collection_ops.egress}</code>
            {" "}({data.collection_ops.proxies_configured} owned proxies configured).
            {data.collection_ops.note}
          </p>
        )}
      </div>
      <div className="panel">
        <div className="panel-title">Registry</div>
        <table className="data">
          <thead>
            <tr><th>Source</th><th>Kind</th><th>Health</th><th>Basis</th><th>Policy</th><th>Why</th></tr>
          </thead>
          <tbody>
            {data.sources.map((s) => (
              <tr key={s.code}>
                <td><code>{s.code}</code> {s.name}</td>
                <td>{s.kind}</td>
                <td><span className={`health ${s.health}`}>{s.health}</span></td>
                <td title="configured = a policy decision; observed = seen by a collector">{s.health_basis}</td>
                <td>{s.policy_status}</td>
                <td className="wrap">{s.policy_note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
