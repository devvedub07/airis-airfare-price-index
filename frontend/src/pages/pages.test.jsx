import React from "react";
import { render, screen, waitFor, cleanup, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import national from "../__fixtures__/national.json";
import diagnostics from "../__fixtures__/diagnostics.json";
import validation from "../__fixtures__/validation.json";
import sources from "../__fixtures__/sources.json";
import quality from "../__fixtures__/quality.json";
import basket from "../__fixtures__/basket.json";
import routes from "../__fixtures__/routes.json";
import monthly from "../__fixtures__/monthly.json";

vi.mock("../api.js", () => ({
  api: {
    national: vi.fn(() => Promise.resolve(national)),
    weekly: vi.fn(() => Promise.resolve(monthly)),
    monthly: vi.fn(() => Promise.resolve(monthly)),
    diagnostics: vi.fn(() => Promise.resolve(diagnostics)),
    validation: vi.fn(() => Promise.resolve(validation)),
    sources: vi.fn(() => Promise.resolve(sources)),
    quality: vi.fn(() => Promise.resolve(quality)),
    basket: vi.fn(() => Promise.resolve(basket)),
    routes: vi.fn(() => Promise.resolve(routes)),
    collectLive: vi.fn(() => Promise.reject({ response: { data: { detail: "Live collection is disabled." } } })),
  },
}));

import Overview from "./Overview.jsx";
import Diagnostics from "./Diagnostics.jsx";
import Validation from "./Validation.jsx";
import Sources from "./Sources.jsx";
import Quality from "./Quality.jsx";
import RoutesPage from "./RoutesPage.jsx";
import { api } from "../api.js";

afterEach(cleanup);
const wrap = (ui) => render(<MemoryRouter>{ui}</MemoryRouter>);

describe("demo pages render real API payloads", () => {
  it("Overview: headline, margin of error, and a working frequency switch", async () => {
    wrap(<Overview />);
    await waitFor(() => expect(screen.getByText(/APIx today/)).toBeTruthy());
    expect(screen.getByText(/Margin of error/)).toBeTruthy();
    const daily = screen.getByRole("button", { name: "Daily" });
    expect(daily.getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "Monthly" }));
    await waitFor(() => expect(api.monthly).toHaveBeenCalled());
    expect(screen.getByRole("button", { name: "Monthly" }).getAttribute("aria-pressed")).toBe("true");
  });

  it("Lead time: booking curve and a named-route sector heatmap", async () => {
    wrap(<Diagnostics />);
    await waitFor(() => expect(screen.getByText(/What booking early is worth/)).toBeTruthy());
    expect(screen.getByText(/Buying 1 day ahead/)).toBeTruthy();
    await waitFor(() => expect(screen.getAllByText(/Delhi → Mumbai/).length).toBeGreaterThan(0));
  });

  it("Data quality: seven-check funnel and the fare split", async () => {
    wrap(<Quality />);
    await waitFor(() => expect(screen.getByText(/What a fare is made of/)).toBeTruthy());
    expect(screen.getAllByText(/User development fee/).length).toBeGreaterThan(0);
    expect(screen.getByText("Duplicate listing")).toBeTruthy();
  });

  it("Validation: known-truth test, outage test and backtest pipeline", async () => {
    wrap(<Validation />);
    await waitFor(() => expect(screen.getByText(/Does the method recover a known truth/)).toBeTruthy());
    expect(screen.getByText(/Stress test: a website disappears/)).toBeTruthy();
    expect(screen.getAllByText(/30-day backtest against DGCA and MoSPI/).length).toBeGreaterThan(0);
    expect(screen.getByText(/Needs 30 days of real fares/)).toBeTruthy();
  });

  it("Collection: every PS scraping requirement is listed", async () => {
    wrap(<Sources />);
    await waitFor(() => expect(screen.getByText(/Every scraping requirement/)).toBeTruthy());
    for (const need of ["IP rotation", "Session management", "Dynamic CAPTCHAs and anti-bot"]) {
      expect(screen.getByText(need)).toBeTruthy();
    }
  });

  it("Route basket: DGCA weights and the PSD override", async () => {
    wrap(<RoutesPage />);
    await waitFor(() => expect(screen.getByText(/Which routes, and how much each counts/)).toBeTruthy());
    expect(screen.getByText(/DGCA traffic/)).toBeTruthy();
  });
});
