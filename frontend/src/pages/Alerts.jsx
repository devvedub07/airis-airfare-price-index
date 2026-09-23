import React, { useEffect, useState } from "react";
import { api } from "../api.js";

function fmtDate(d) {
  return new Date(d).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "2-digit" });
}

export default function Alerts() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.alerts(150).then(setData).catch((e) => setError(e.message));
  }, []);

  return (
    <>
      <div className="page-head">
        <div className="page-eyebrow">airis &middot; Anomaly detection</div>
        <h1 className="page-title">Fare surge &amp; drop alerts</h1>
        <p className="page-dek">
          Each route's own daily index is compared against its trailing 14-day
          behaviour. A move beyond 2.5 robust standard deviations — measured on
          log price relatives, so it isn't skewed by an already-expensive route — is
          flagged here. This is the same pipeline that produces the price index;
          the alert is a by-product, not a separate system.
        </p>
      </div>

      <div className="panel">
        <div className="panel-title">Recent flagged movements</div>
        {error && (
          <div className="state-msg" role="alert">
            Could not load alerts. The API should be running on port 8833.
            <br />
            <span className="state-error">{error}</span>
          </div>
        )}
        {!data && !error && <div className="state-msg" role="status">Loading alerts…</div>}
        {data && data.alerts.length === 0 && (
          <div className="state-msg">No anomalies flagged in the selected window.</div>
        )}
        {data && data.alerts.map((a, i) => (
          <div className="alert-row" key={i}>
            <span className={`alert-badge ${a.direction}`}>
              {a.direction === "spike" ? "SURGE" : "DROP"}
            </span>
            <span className="route-code">{a.route_code}</span>
            <span style={{ flex: 1 }}>{a.label}</span>
            <span className="num" style={{ color: "var(--ink-500)", fontSize: 12.5 }}>
              index {a.index_value.toFixed(1)}
            </span>
            <span className="num" style={{ width: 70, textAlign: "right" }}>
              z = {a.zscore}
            </span>
            <span style={{ width: 90, textAlign: "right", color: "var(--ink-500)", fontSize: 12.5 }}>
              {fmtDate(a.date)}
            </span>
          </div>
        ))}
      </div>
    </>
  );
}
