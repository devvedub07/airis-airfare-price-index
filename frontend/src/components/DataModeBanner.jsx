import React from "react";

const LABELS = {
  CONTROLLED: "CONTROLLED simulator — validates the engine, not real fares",
  REAL_HISTORICAL: "REAL_HISTORICAL — real dated panel, loaded with provenance",
  REAL_LIVE: "REAL_LIVE — quotes the collectors observed; date-verified only",
  OFFICIAL: "OFFICIAL MoSPI/DGCA reference — not flight quotes",
  DEMO: "DEMO UI filler",
};

export default function DataModeBanner({ modes = ["CONTROLLED", "REAL_HISTORICAL", "REAL_LIVE", "OFFICIAL"] }) {
  return (
    <div className="mode-banner" role="status">
      <strong>Data modes are never silently mixed.</strong>
      {modes.map((m) => (
        <span key={m} className={`mode-pill ${m}`}>{LABELS[m] || m}</span>
      ))}
    </div>
  );
}
