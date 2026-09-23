import React from "react";
import { NavLink, Routes, Route, Navigate } from "react-router-dom";
import Overview from "./pages/Overview.jsx";
import RoutesPage from "./pages/RoutesPage.jsx";
import Alerts from "./pages/Alerts.jsx";
import Quality from "./pages/Quality.jsx";
import Methodology from "./pages/Methodology.jsx";
import Sources from "./pages/Sources.jsx";
import Validation from "./pages/Validation.jsx";
import Diagnostics from "./pages/Diagnostics.jsx";

const NAV = [
  { to: "/", idx: "01", label: "Overview", end: true },
  { to: "/diagnostics", idx: "02", label: "Elasticity" },
  { to: "/sources", idx: "03", label: "Sources" },
  { to: "/validation", idx: "04", label: "Validation" },
  { to: "/routes", idx: "05", label: "Route basket" },
  { to: "/alerts", idx: "06", label: "Surge alerts" },
  { to: "/quality", idx: "07", label: "Data quality" },
  { to: "/methodology", idx: "08", label: "Methodology" },
];

export default function App() {
  return (
    <div className="shell">
      <aside className="rail">
        <div>
          <div className="rail-brand">airis</div>
          <div className="rail-subbrand">
            Measurement layer for SIH26056 — airfare observations to official CPI, not a travel app
          </div>
        </div>
        <nav className="rail-nav">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => "rail-link" + (isActive ? " active" : "")}
            >
              <span className="idx">{item.idx}</span>
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="rail-foot">
          <span className="pulse-dot" />
          Jury path: Overview → Elasticity → Sources → Validation
          <br />
          SIH 2026 · MoSPI DIID
        </div>
      </aside>
      <main className="content">
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/diagnostics" element={<Diagnostics />} />
          <Route path="/sources" element={<Sources />} />
          <Route path="/validation" element={<Validation />} />
          <Route path="/routes" element={<RoutesPage />} />
          <Route path="/alerts" element={<Alerts />} />
          <Route path="/quality" element={<Quality />} />
          <Route path="/methodology" element={<Methodology />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}
