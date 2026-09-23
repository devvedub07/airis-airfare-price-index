import React from "react";
import { render, screen, waitFor, cleanup } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import national from "../__fixtures__/national.json";
import diagnostics from "../__fixtures__/diagnostics.json";
import validation from "../__fixtures__/validation.json";
import sources from "../__fixtures__/sources.json";

vi.mock("../api.js", () => ({
  api: {
    national: vi.fn(() => Promise.resolve(national)),
    diagnostics: vi.fn(() => Promise.resolve(diagnostics)),
    validation: vi.fn(() => Promise.resolve(validation)),
    sources: vi.fn(() => Promise.resolve(sources)),
    collectLive: vi.fn(() => Promise.reject({ response: { data: { detail: "Live collection is disabled." } } })),
    meta: vi.fn(() => Promise.resolve({})),
  },
}));

import Overview from "./Overview.jsx";
import Diagnostics from "./Diagnostics.jsx";
import Validation from "./Validation.jsx";
import Sources from "./Sources.jsx";

afterEach(cleanup);
const wrap = (ui) => render(<MemoryRouter>{ui}</MemoryRouter>);

describe("pages render the honest payloads", () => {
  it("Overview shows the sampling band and withholds seasonal adjustment", async () => {
    wrap(<Overview />);
    await waitFor(() => expect(screen.getByText(/95%\)/)).toBeTruthy());
    expect(screen.getByText(/Seasonally adjusted series withheld/)).toBeTruthy();
    expect(screen.getByText(/Total fare/)).toBeTruthy();
  });

  it("Diagnostics shows fare-level premiums, not window-index ratios", async () => {
    wrap(<Diagnostics />);
    await waitFor(() => expect(screen.getByText(/What booking early is worth/)).toBeTruthy());
    expect(screen.getByText(/T\+1 vs T\+30/)).toBeTruthy();
    expect(screen.getByText(/Route × booking-window heatmap/)).toBeTruthy();
    // the old broken card must be gone
    expect(screen.queryByText(/T\+1 \/ T\+45 ratio/)).toBeNull();
  });

  it("Validation separates engine recovery from real-data backtest", async () => {
    wrap(<Validation />);
    // The phrases also appear in the disclaimer, so address the two section headings by role.
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: /recover a known truth/ })).toBeTruthy());
    expect(screen.getByRole("heading", { name: /track real fares/ })).toBeTruthy();
    expect(screen.getAllByText(/No real backtest yet/).length).toBeGreaterThan(0);
    expect(screen.getByText(/Source-outage stress test/)).toBeTruthy();
  });

  it("Sources labels health as configured or observed", async () => {
    wrap(<Sources />);
    await waitFor(() => expect(screen.getByText("Basis")).toBeTruthy());
    expect(screen.getAllByText("configured").length).toBeGreaterThan(0);
  });
});
