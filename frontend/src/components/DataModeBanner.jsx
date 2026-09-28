import React from "react";

/**
 * One honest line about what the page is showing. Simulated, real and live
 * series are separate data modes and are never mixed in one chart.
 */
const TEXT = {
  CONTROLLED: (
    <>
      <strong>Demo data.</strong> These are simulated fares, used to test the index engine against a known truth.
      Real fares are loaded separately, with their source recorded, and are never mixed in.
    </>
  ),
  REAL: (
    <>
      <strong>Real observations.</strong> Loaded with a provenance record; kept apart from simulated data.
    </>
  ),
};

export default function DataModeBanner({ mode = "CONTROLLED", children }) {
  return (
    <div className="notice" role="note">
      <span className="dot" />
      <span>{children || TEXT[mode] || TEXT.CONTROLLED}</span>
    </div>
  );
}
