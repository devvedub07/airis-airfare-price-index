import React, { useEffect, useState } from "react";
import { api } from "../api.js";

export default function Methodology() {
  const [meta, setMeta] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.meta().then(setMeta).catch((e) => setError(e.message));
  }, []);

  return (
    <>
      <div className="page-head">
        <div className="page-eyebrow">airis · How the number is built</div>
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
              Adapter-pattern collectors query each permitted source for every (route × booking
              window) cell: T+1, T+7, T+15, T+30 and T+45, economy cabin. robots.txt is checked
              first and fails closed. CAPTCHA/401/429 are classified and logged — never bypassed.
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

      {error && (
        <div className="panel" role="alert">
          <div className="state-msg">
            Live weights and the source list could not be loaded. The method above still stands.
            <br />
            <span className="state-error">{error}</span>
          </div>
        </div>
      )}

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
            <p className="panel-note">Named SIH26056 airlines and OTAs plus official MoSPI/DGCA adapters. Health is independent of the index.</p>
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
          <thead><tr><th>Failure mode</th><th>What breaks a naive average</th><th>How airis handles it</th></tr></thead>
          <tbody>
            <tr>
              <td>Price surface, not a price</td>
              <td>Mixing a 1-day and a 45-day fare measures the scraping calendar</td>
              <td>Elementary cells are defined per booking window (T+1 … T+45); windows recombined with fixed weights</td>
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

      <div className="panel">
        <div className="panel-title">How to read the bulletin</div>
        <ol className="ppt-notes">
          <li>CPI airfare is manual and lagged; airis measures the online price surface.</li>
          <li>The number is a Jevons cell aggregate, weighted by DGCA passenger shares and renormalised for coverage.</li>
          <li>T+1 and T+45 are different products, shown on the elasticity page.</li>
          <li>A blocked source is published as blocked. The index still publishes.</li>
          <li>Validation compares the daily historical index with the MoSPI monthly series held as a step.</li>
          <li>The data-mode banner keeps the controlled harness, historical backtest, and live quotes separate.</li>
        </ol>
      </div>
    </>
  );
}
