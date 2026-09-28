import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { PageError } from "../components/PageState.jsx";

const GROUPS = [
  ["AIRLINE", "Airlines named in the problem statement"],
  ["OTA", "Online travel aggregators named in the problem statement"],
  ["OFFICIAL", "Official reference data"],
  ["FILE", "Licensed feeds and real panels"],
];

function status(s) {
  if (s.health_basis === "observed") {
    const ok = s.health === "AVAILABLE";
    return [ok ? "ok" : "wait", `Last run: ${s.health.replaceAll("_", " ").toLowerCase()}`];
  }
  if (s.kind === "OFFICIAL") return ["ok", "Loaded"];
  if (s.kind === "FILE") return ["ok", "Ready for import"];
  if (s.kind === "OTA") return ["wait", "Via data-sharing agreement"];
  if (s.enabled) return ["info", "Collector built"];
  return ["off", "Terms review pending"];
}

// One plain line per source for the table; the full policy note stays in the API.
const SHORT = {
  INDIGO: "robots.txt allows the booking page; rendered with Playwright. Indexed once the date is confirmed on the page.",
  AKASA: "robots.txt allows collection; public fare sheet read. Indexed once the date is confirmed on the page.",
  AIRINDIA: "Search needs a login session: awaiting a permitted API or data-sharing route.",
  AIRINDIAEX: "robots.txt and terms of service under review.",
  SPICEJET: "robots.txt and terms of service under review.",
  MOSPI: "CPI airfare series (eSankhyiki): the monthly benchmark.",
  DGCA: "City-pair passenger traffic: the route weights.",
  INGEST: "Airline or OTA data shared under the Collection of Statistics Act, 2008, or a dated real panel. Refused without provenance.",
};
const OTA_NOTE = "Terms restrict automated collection, so fares come through a data-sharing agreement instead.";

export default function Sources() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [live, setLive] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => { api.sources().then(setData).catch((e) => setError(e.message)); }, []);

  async function tryLive() {
    setBusy(true);
    try {
      setLive(await api.collectLive());
      setData(await api.sources());
    } catch (e) {
      setLive({ health: "NOT RUN", detail: e.response?.data?.detail || e.message, quotes: 0 });
    } finally { setBusy(false); }
  }

  if (error) return <PageError eyebrow="AIRIS · Collection" title="Collection & compliance" error={error} />;
  if (!data) return <div className="state-msg" role="status">Loading the source registry…</div>;

  const shown = data.sources.filter((s) => s.kind !== "CONTROLLED");
  return (
    <>
      <div className="page-head">
        <div className="page-eyebrow">AIRIS · Collection &amp; compliance</div>
        <h1 className="page-title">Collected the way a public agency should</h1>
        <p className="page-dek" style={{ maxWidth: "82ch" }}>
          AIRIS reads public fare pages like a careful visitor: it follows each website's rules, identifies
          itself, goes slowly, and stops when a site says no. A CAPTCHA is detected and logged, never solved.
          One source failing never stops the index.
        </p>
      </div>

      <div className="section-title"><span className="n">01</span>Every scraping requirement in SIH26056, and how it is met</div>
      <div className="cards">
        {data.safeguards.map((g) => (
          <div className="card" key={g.need}>
            <div className="c-need">{g.need}</div>
            <div className="c-how">{g.how}</div>
            <div className="c-val">{g.value}</div>
          </div>
        ))}
      </div>

      <div className="section-title"><span className="n">02</span>Where fares come from</div>
      <div className="grid-2" style={{ gridTemplateColumns: "1fr 1fr" }}>
        {GROUPS.map(([kind, title]) => {
          const rows = shown.filter((s) => s.kind === kind);
          if (!rows.length) return null;
          return (
            <div className="panel" key={kind} style={{ marginTop: 0 }}>
              <div className="panel-title">{title}</div>
              <table className="data">
                <tbody>
                  {rows.map((s) => {
                    const [cls, text] = status(s);
                    return (
                      <tr key={s.code}>
                        <td style={{ width: "34%" }}><strong>{s.name.replace(/ eSankhyiki.*| city-pair.*/, "")}</strong></td>
                        <td style={{ width: "30%" }}><span className={`pill ${cls}`}>{text}</span></td>
                        <td style={{ fontSize: 12.5, color: "var(--ink-500)" }}>{s.kind === "OTA" ? OTA_NOTE : SHORT[s.code] || s.policy_note}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          );
        })}
      </div>

      <div className="panel">
        <div className="panel-title">Try one live collection</div>
        <p className="panel-note">
          One polite request to Akasa Air's public fare page for Delhi to Mumbai. Switched off unless the server
          enables it (<code>AIRIS_ENABLE_LIVE_COLLECT=1</code>). Whatever happens, the result is classified and logged.
        </p>
        <button type="button" className="btn dark" onClick={tryLive} disabled={busy}>
          {busy ? "Requesting…" : "Run one live collection"}
        </button>
        {live && (
          <p className="panel-note" style={{ marginTop: 12, marginBottom: 0 }}>
            Result: <span className="pill info">{live.health}</span> {live.detail}
            {live.quotes ? ` · ${live.quotes} fares seen, ${live.date_verified_quotes ?? 0} with a confirmed date` : ""}
          </p>
        )}
      </div>
    </>
  );
}
