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
import ApiPage from "./pages/ApiPage.jsx";

// Order follows the demo: the number, what it is made of, how it is made, and why to trust it.
const NAV = [
  { to: "/", idx: "01", label: "Overview", end: true },
  { to: "/routes", idx: "02", label: "Route basket" },
  { to: "/diagnostics", idx: "03", label: "Lead time" },
  { to: "/quality", idx: "04", label: "Data quality" },
  { to: "/sources", idx: "05", label: "Collection & compliance" },
  { to: "/validation", idx: "06", label: "Validation" },
  { to: "/nso-api", idx: "07", label: "API for NSO / RBI" },
  { to: "/alerts", idx: "08", label: "Surge alerts" },
  { to: "/methodology", idx: "09", label: "Methodology" },
];

export default function App() {
  return (
    <div className="shell">
      <aside className="rail">
        <div>
          <div className="rail-brand">
            AIRIS
            <span className="tag">AIRFARE PRICE INDEX</span>
          </div>
          <div className="rail-subbrand">
            A daily airfare index for India, built to augment the CPI. SIH26056 · MoSPI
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
          Demo data: simulated fares
          <br />
          Team Alter Tides · SIH 2026
        </div>
      </aside>
      <main className="content">
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/routes" element={<RoutesPage />} />
          <Route path="/diagnostics" element={<Diagnostics />} />
          <Route path="/quality" element={<Quality />} />
          <Route path="/sources" element={<Sources />} />
          <Route path="/validation" element={<Validation />} />
          <Route path="/nso-api" element={<ApiPage />} />
          <Route path="/alerts" element={<Alerts />} />
          <Route path="/methodology" element={<Methodology />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}
