import React, { useEffect, useState } from "react";
import { api } from "../api.js";

export default function Methodology() {
  const [meta, setMeta] = useState(null);

  useEffect(() => {
    api.meta().then(setMeta);
  }, []);

  return (
    <>
      <div className="page-head">
        <div className="page-eyebrow">APIX &middot; How the number is built</div>
        <h1 className="page-title">Methodology</h1>
        <p className="page-dek">
          An airfare is a price surface, not a price. This is the four-stage
          pipeline that turns scraped listings into a defensible national index —
          the same two-tier design (elementary aggregates, then weighted
          aggregation) the CPI itself uses.
        </p>
      </div>

      <div className="panel">
        <div className="method-step">
          <div className="tier">01</div>
          <div>
            <h4>Collect</h4>
            <p>
              Adapter-pattern scrapers query each source for every (route × booking
              window) cell daily: 1, 7, 15, 30 and 60 days before departure, economy
              cabin. Static-HTML pages use httpx + BeautifulSoup; JS-rendered SPA
              portals use a headless-browser adapter. robots.txt is checked before
              the first request to a host, and requests are rate-limited with jitter.
            </p>
          </div>
        </div>
        <div className="method-step">
          <div className="tier">02</div>
          <div>
            <h4>Clean</h4>
            <p>
              Every quote is flagged, never silently dropped: a plausibility band
              catches parse errors, duplicate itineraries are removed, and a
              Median-Absolute-Deviation filter rejects statistical outliers within
              each (date × route × booking-window) cell — robust to the single
              last-seat fare that would distort a mean-based filter.
            </p>
          </div>
        </div>
        <div className="method-step">
          <div className="tier">03</div>
          <div>
            <h4>Aggregate — Tier 1 (elementary)</h4>
            <p>
              Within each cell, take the <strong>geometric mean</strong> of surviving
              fares, then compute a <strong>Jevons price relative</strong> against
              that cell's base-period price. Geometric mean is robust to the
              right-skewed fare distribution; working in relatives rather than
              price levels makes the index immune to constant portal-level bias
              (convenience fees, cashback).
            </p>
            <div className="formula">{`cell_price(date, route, window) = exp( mean( ln(fare) ) )
relative = cell_price / base_period_price`}</div>
          </div>
        </div>
        <div className="method-step">
          <div className="tier">04</div>
          <div>
            <h4>Aggregate — Tier 2 (weighted)</h4>
            <p>
              Booking windows combine by a <strong>weighted geometric mean</strong>{" "}
              using consumer booking-behaviour weights (India's booking curve — more
              travellers book 15–30 days out than 1 day out). Routes then combine by
              a <strong>passenger-traffic-weighted arithmetic mean</strong> (fixed-weight
              Laspeyres), renormalised over whichever routes were actually observed
              that day so one failed scrape can't move the national number.
            </p>
            <div className="formula">{`route_index  = 100 · exp( Σ w_window · ln(relative_window) / Σ w_window )
national_idx =       Σ w_route  · route_index        / Σ w_route   (renormalised)`}</div>
          </div>
        </div>
        <div className="method-step">
          <div className="tier">05</div>
          <div>
            <h4>Publish</h4>
            <p>
              The daily series is seasonally adjusted (classical multiplicative
              decomposition — a 31-day trend, monthly seasonal factors), MoM/YoY
              growth is computed on monthly averages, and the same route-level
              index feeds a rolling z-score surge detector and a Holt linear-trend
              30-day nowcast.
            </p>
          </div>
        </div>
      </div>

      {meta && (
        <div className="grid-2">
          <div className="panel">
            <div className="panel-title">Booking-window weights</div>
            <p className="panel-note">Share of Indian domestic tickets booked in each window before departure.</p>
            <table className="data">
              <thead><tr><th>Window</th><th>Days ahead</th><th>Consumer weight</th><th>Surcharge vs. 30-day</th></tr></thead>
              <tbody>
                {meta.booking_windows.map((w) => (
                  <tr key={w.label}>
                    <td><span className="route-code">{w.label}</span></td>
                    <td className="num">{w.days_ahead}</td>
                    <td className="num">{(w.consumer_weight * 100).toFixed(0)}%</td>
                    <td className="num">{w.surcharge_multiplier.toFixed(2)}×</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="panel">
            <div className="panel-title">Data sources</div>
            <p className="panel-note">4 OTAs + 4 airline portals, so no single seller's pricing quirks dominate.</p>
            <table className="data">
              <thead><tr><th>Source</th><th>Kind</th></tr></thead>
              <tbody>
                {meta.sources.map((s) => (
                  <tr key={s.code}>
                    <td>{s.name}</td>
                    <td><span className="route-code">{s.kind}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="panel">
        <div className="panel-title">Why this survives the four failure modes of naive scraping</div>
        <table className="data">
          <thead><tr><th>Failure mode</th><th>What breaks a naive average</th><th>How APIX handles it</th></tr></thead>
          <tbody>
            <tr>
              <td>Price surface, not a price</td>
              <td>Mixing a 1-day and a 60-day fare measures the scraping calendar</td>
              <td>Elementary cells are defined per booking window; windows recombined with fixed weights</td>
            </tr>
            <tr>
              <td>Skewed, heavy-tailed fares</td>
              <td>Arithmetic mean tracks the last unsold seat, not the typical fare</td>
              <td>Geometric mean at the elementary level</td>
            </tr>
            <tr>
              <td>Portal-level bias</td>
              <td>Index level shifts when the source mix shifts, even with zero inflation</td>
              <td>Index works on price relatives, never on raw levels</td>
            </tr>
            <tr>
              <td>Incomplete coverage</td>
              <td>A single failed scrape swings the whole national number</td>
              <td>Route weights renormalised over routes actually observed that day</td>
            </tr>
          </tbody>
        </table>
      </div>
    </>
  );
}
