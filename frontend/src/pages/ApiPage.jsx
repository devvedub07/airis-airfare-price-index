import React, { useEffect, useState } from "react";
import { api } from "../api.js";

const ENDPOINTS = [
  ["/index/national", "Daily index with 95% margin, month-on-month and year-on-year"],
  ["/index/weekly", "Weekly index (Monday to Sunday average)"],
  ["/index/monthly", "Monthly index, the CPI frequency"],
  ["/index/national/export?format=csv", "The daily series as a CSV file"],
  ["/basket", "Routes, weights and who issued them (DGCA or PSD)"],
  ["/lead-time", "Booking-curve premiums and elasticity, by route"],
  ["/quality", "Cleaning funnel and fare split (base, taxes, UDF, fees)"],
  ["/validation", "Engine accuracy and backtest status"],
];

function trim(obj) {
  // keep the preview short enough to read on screen
  const t = JSON.parse(JSON.stringify(obj));
  for (const k of ["series", "heatmap", "routes", "basket", "rows", "daily", "monthly"]) {
    if (Array.isArray(t[k]) && t[k].length > 3) t[k] = [...t[k].slice(-3), `… ${t[k].length - 3} more`];
  }
  if (t.lead_time?.series) t.lead_time.series = `… ${t.lead_time.series.length} points`;
  if (t.engine_recovery?.series) t.engine_recovery.series = `… ${t.engine_recovery.series.length} points`;
  return t;
}

export default function ApiPage() {
  const [sel, setSel] = useState(ENDPOINTS[0][0]);
  const [body, setBody] = useState("");
  const [ms, setMs] = useState(null);

  useEffect(() => {
    const t0 = performance.now();
    setBody("Loading…");
    const csv = sel.includes("format=csv");
    fetch(`/api/v1${sel}`).then((r) => (csv ? r.text() : r.json())).then((d) => {
      setMs(Math.round(performance.now() - t0));
      setBody(csv ? d.split("\n").slice(0, 8).join("\n") + "\n…" : JSON.stringify(trim(d), null, 2));
    }).catch((e) => setBody(String(e)));
  }, [sel]);

  return (
    <>
      <div className="page-head">
        <div className="page-eyebrow">AIRIS · API for NSO and RBI</div>
        <h1 className="page-title">The same numbers, for other systems</h1>
        <p className="page-dek" style={{ maxWidth: "82ch" }}>
          Everything on this dashboard comes from a versioned REST API under <code>/api/v1</code>, so MoSPI,
          RBI or any analyst can pull the index straight into their own tools. When a key is configured, every call
          needs it; the key never reaches the browser.
        </p>
      </div>
      <div className="grid-2" style={{ gridTemplateColumns: "1fr 1.2fr" }}>
        <div className="panel" style={{ marginTop: 0 }}>
          <div className="panel-title">Endpoints (click one to call it live)</div>
          {ENDPOINTS.map(([p, d]) => (
            <div key={p} className={`endpoint ${sel === p ? "sel" : ""}`} onClick={() => setSel(p)}
                 role="button" tabIndex={0} onKeyDown={(e) => e.key === "Enter" && setSel(p)}>
              <span className="m">GET</span>
              <span><span className="p">/api/v1{p.split("?")[0]}</span><br /><span className="d">{d}</span></span>
              <span className="pill ok">200</span>
            </div>
          ))}
        </div>
        <div className="panel" style={{ marginTop: 0 }}>
          <div className="panel-title">Live response {ms != null && <span className="pill info" style={{ marginLeft: 8 }}>{ms} ms</span>}</div>
          <div className="codebox" style={{ marginBottom: 12 }}>
            <span className="kw">curl</span> -H "X-API-Key: $AIRIS_API_KEY" https://&lt;host&gt;/api/v1{sel}
          </div>
          <div className="codebox" data-testid="api-response">{body}</div>
        </div>
      </div>
    </>
  );
}
