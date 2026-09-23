import React from "react";

const LABELS = {
  CONTROLLED: "CONTROLLED methodology harness — not official validation",
  REAL_HISTORICAL: "REAL_HISTORICAL dated micro-panel — 30-day backtest",
  REAL_LIVE: "REAL_LIVE collection overlay — not spliced into history",
  OFFICIAL: "OFFICIAL MoSPI/DGCA reference — not flight quotes",
  DEMO: "DEMO UI filler",
};

export default function DataModeBanner({ modes = ["CONTROLLED", "REAL_HISTORICAL", "OFFICIAL"] }) {
  return (
    <div className="mode-banner" role="status">
      <strong>Data modes are never silently mixed.</strong>
      {modes.map((m) => (
        <span key={m} className={`mode-pill ${m}`}>{LABELS[m] || m}</span>
      ))}
    </div>
  );
}
