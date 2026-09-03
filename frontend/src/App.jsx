import React from "react";
import { NavLink, Routes, Route, Navigate } from "react-router-dom";
import Overview from "./pages/Overview.jsx";
import RoutesPage from "./pages/RoutesPage.jsx";
import Alerts from "./pages/Alerts.jsx";
import Quality from "./pages/Quality.jsx";
import Methodology from "./pages/Methodology.jsx";

const NAV = [
  { to: "/", idx: "01", label: "Overview", end: true },
  { to: "/routes", idx: "02", label: "Route basket" },
  { to: "/alerts", idx: "03", label: "Surge alerts" },
  { to: "/quality", idx: "04", label: "Data quality" },
  { to: "/methodology", idx: "05", label: "Methodology" },
];

export default function App() {
  return (
    <div className="shell">
      <aside className="rail">
        <div>
          <div className="rail-brand">airis</div>
          <div className="rail-subbrand">
            Real-Time Airfare Price Index for India — SIH26056 prototype, for
            augmentation of the CPI Transport &amp; Communication sub-group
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
          Synthetic demo pipeline &middot; 16-route basket &middot; 8 sources
          <br />
          Built for Smart India Hackathon 2026
        </div>
      </aside>
      <main className="content">
        <Routes>
          <Route path="/" element={<Overview />} />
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
