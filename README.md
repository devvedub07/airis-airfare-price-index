# airis — Real-Time Airfare Price Index for India

**A daily, statistically defensible price index for Indian domestic airfare — built to augment MoSPI's Consumer Price Index, which currently prices airfare too infrequently to capture its real volatility.**

<p>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white">
  <img alt="React 18" src="https://img.shields.io/badge/UI-React%2018%20%2B%20Vite-61DAFB?logo=react&logoColor=black">
  <img alt="License MIT" src="https://img.shields.io/badge/license-MIT-blue">
  <img alt="SIH26056" src="https://img.shields.io/badge/SIH-26056-orange">
</p>

> Problem statement **SIH26056** · Ministry of Statistics and Programme Implementation · Travel &amp; Tourism

![airis dashboard](docs/screenshot.png)

---

## The problem

Airfare is one of the most volatile items in the CPI basket. It is also one of the most sparsely measured: prices are collected infrequently and published with a lag, so a fare spike during a festival season or a fuel shock is smoothed away long before it reaches a published number.

airis collects fares from airline and OTA portals **every day**, across a stratified sample of routes and booking windows, and turns them into an index number — not an average.

## Why a naive average does not work

An official price index has to survive four problems that a simple mean of scraped prices fails. Each one drives a specific design decision:

| | The failure mode | The fix |
|---|---|---|
| **P1** | **An airfare is not a price, it is a price *surface*** over days-to-departure. Averaging a 1-day fare with a 60-day fare measures your sampling calendar, not inflation. | Stratify into elementary cells of `(date × route × booking window)` — only ever compare like with like. |
| **P2** | **Fare distributions are right-skewed and heavy-tailed.** An arithmetic mean tracks the tail, not the typical consumer. | Use the **geometric mean** as the elementary aggregate. |
| **P3** | **Portals differ in level** — convenience fees, cashback, exclusive fares. Anything built on price *levels* moves when the source mix changes. | Work in **price relatives of the same item** (route × window × *source*). A portal's level cancels in its own ratio, so a source vanishing cannot move the index. |
| **P4** | **Coverage is never complete.** Some scrapes fail. The index must not jump because one route went missing on a Tuesday. | **Renormalise weights** over what was actually observed, and publish coverage alongside the index. |

## How the index is constructed

The same two-tier design the CPI itself uses.

**Tier 1 — elementary aggregation.** The item is `(route × booking_window × source)`. Each item's geometric-mean fare is divided by *its own* base-period price (the first 30 days), and the item relatives are combined by an unweighted geometric mean (Jevons):

```
item_price(t) = exp( mean( ln fare ) )                within one item
relative(t)   = item_price(t) / item_price(base)      same item both sides
cell(t)       = geomean of the item relatives         over sources present
```

This *matched* design is the default. The earlier *pooled* design (all sources merged into one cell first) is kept behind `AIRIS_INDEX_METHOD=pooled` for comparison; the Validation page measures the difference.

**Tier 2 — aggregation with weights.** Booking windows combine by a **weighted geometric mean** (consumer booking-behaviour weights); routes then combine by a **weighted arithmetic mean** — a fixed-weight **Laspeyres** form — using passenger-share weights:

```
route_index    = 100 · exp( Σ wᵢ·ln(relativeᵢ) / Σ wᵢ )     windows,  geometric
national_index = Σ wᵣ · index_r / Σ wᵣ                      routes,   arithmetic (Laspeyres)
```

Geometric across windows because they are the same product bought at different times, so a multiplicative average keeps the index invariant to which window is treated as the reference. Arithmetic across routes because those weights are expenditure-type shares, and the question — *what happened to the average traveller's total airfare bill?* — is additive.

Both tiers divide by `Σ w` rather than by 1.0, so a missing route or window renormalises the basket instead of biasing it.

**Uncertainty:** every national point carries an approximate sampling standard error (shown as a 95% band). **Post-processing:** month-on-month and year-on-year rates, contribution to headline CPI in percentage points, per-route surge detection, a Holt linear-trend nowcast, and classical seasonal adjustment — which is *withheld* until two full years of history exist, because on one year it would only erase real movement.

Full mathematical writeup: **[docs/methodology.md](docs/methodology.md)**.

---

## Quickstart

**Requirements:** Python 3.10+, Node 18+, and about 250 MB of free disk for the generated database.

### 1. Get the code

```bash
git clone https://github.com/devvedub07/airis-airfare-price-index.git
cd airis-airfare-price-index
```

### 2. Backend — install, seed, serve

```bash
# (optional but recommended) isolate dependencies
python3 -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate

pip install -r requirements.txt

# Generate ~395 days of simulated history and compute the index. Takes 2–3 minutes
# and writes data/airis.db (~100 MB). Required on a fresh clone.
python -m backend.seed

# Serve the API
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8833
```

Leave that running. Check it with `curl http://127.0.0.1:8833/api/health` — you should get `{"status":"ok"}`.
Interactive API docs are at **http://127.0.0.1:8833/docs**.

If `pip install` fails with an "externally-managed-environment" error and you are not using a virtualenv, add `--break-system-packages`.

### 3. Frontend — install and run

In a **second terminal**:

```bash
cd frontend
npm install
npm run dev
```

Open **http://127.0.0.1:5173**.

Vite proxies `/api` to `127.0.0.1:8833`, so the backend must be running first or the dashboard will load with empty charts.

### Shortcut

Two helper scripts do all of the above, and auto-seed if the database is missing:

```bash
chmod +x start_backend.sh start_frontend.sh   # first time only
./start_backend.sh      # terminal 1
./start_frontend.sh     # terminal 2
```

### Rebuilding the data

`backend/seed.py` drops and recreates every table. To regenerate from scratch:

```bash
rm -f data/airis.db && python -m backend.seed
```

### Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `404 — Index not computed yet — run seed.py` | The database is empty. Run `python -m backend.seed`. |
| Dashboard loads but every chart is blank | The backend is not running, or is on a different port. Confirm `http://127.0.0.1:8833/api/health` responds. |
| `Address already in use` on 8833 | Another process holds the port. `lsof -ti:8833 \| xargs kill`, or pass a different `--port` and update `frontend/vite.config.js`. |
| `ModuleNotFoundError: No module named 'backend'` | You are inside `backend/`. Run the module commands from the **repo root**. |
| `npm run dev` fails on an old Node | Vite 5 needs Node 18+. Check with `node -v`. |

---

## Data modes — what is real and what is not

Four labelled modes that are never silently mixed:

| Mode | What it is | Ships with the repo? |
|---|---|---|
| `CONTROLLED` | The structural simulator (below). It validates the *engine*, not real fares. | Generated by `seed` |
| `REAL_HISTORICAL` | A real dated panel, loaded with `python -m backend.ingest` **and a provenance file**. | **No.** Empty until you load one |
| `REAL_LIVE` | Quotes the collectors observed on public pages. Indexed only when the departure date was confirmed on the page. | Accumulates via the daily job |
| `OFFICIAL` | MoSPI CPI and DGCA aggregates, as reference series. Never flight-level quotes. | Yes |

An earlier version labelled a randomly generated panel `REAL_HISTORICAL`. That file is gone. To backtest against MoSPI you need real observations:

```bash
python -m backend.ingest observations.csv --provenance prov.json          # REAL_HISTORICAL
python -m backend.ingest partner_feed.csv --provenance prov.json --mode REAL_LIVE
```

Templates are in `data/templates/`. The ingest step **refuses** a file whose provenance does not name its source, licence, collector, method and period and state `"synthetic": false`. Rows the design cannot use (off-grid booking window, route outside the basket, sold out) are stored and flagged, never dropped. With ≥10 collection days the dashboard compares the real series with MoSPI.

**The route basket.** MoSPI's Price Statistics Division decides the basket. Drop its file at `data/reference/psd_basket.csv` (`route_code,weight[,…]`, template provided) and it overrides the DGCA-derived weights; a malformed file fails loudly rather than falling back silently. Precedence: PSD file > DGCA traffic > labelled fallback.

## The dashboard

Nine screens, in demo order. Fonts are bundled, so the dashboard looks the same offline.

| Page | What it shows |
|---|---|
| **Overview** | Index today, month-on-month, year-on-year and the 95% margin; Daily / Weekly / Monthly and Total / Base-fare switches; CSV and JSON download; what moved the index; how APIx feeds the CPI |
| **Route basket** | The 16 routes, their DGCA passenger weights (20.4 lakh passengers a month), and the one-file PSD override |
| **Lead time** | The booking curve (fare at T+1 … T+45 vs T+30), elasticity, and two sector heatmaps with city names |
| **Data quality** | The seven checks and how many fares each held back; the fare split into base fare, taxes, UDF and convenience fee; fare class; the run log |
| **Collection & compliance** | Every scraping requirement in the PS (JS pages, CAPTCHA, IP rotation, sessions, robots.txt, rate limits) and how the code meets it; source status |
| **Validation** | (1) The engine against a known truth, with a website-outage stress test. (2) The backtest module against DGCA and MoSPI, and the rule that only real fares enter it |
| **API for NSO / RBI** | Every endpoint, called live, with the response on screen |
| **Surge alerts / Methodology** | Route-level surge detection; the construction, in-app |

## API

Every route is registered once and mounted at both `/api` (dashboard) and `/api/v1` (NSO/RBI surface), so they cannot drift.

| Endpoint | Returns |
|---|---|
| `GET /health` | Liveness probe (always open) |
| `GET /meta` | Basket, windows, sources, index method, data modes |
| `GET /index/national?basis=fare\|base_fare&data_mode=` | Daily series with `std_error`, `ci_low`/`ci_high`, MoM/YoY, nowcast, CPI contribution |
| `GET /index/weekly`, `/index/monthly`, `/index/routes` | Aggregated and per-route series |
| `GET /basket` | Routes, weights, and who issued them (PSD / DGCA / fallback) |
| `GET /lead-time` | Premium by booking window and route, elasticity |
| `GET /validation` | Engine recovery + real-data panels + official reference |
| `GET /diagnostics`, `/alerts`, `/quality`, `/sources` | Supporting views |
| `GET /route/{code}/fares` | Raw fare points, **including rejected quotes and the rule that rejected them** |
| `POST /collect/live` | One polite live sample. **Off by default** (see below) |

### Security

| Setting | Effect |
|---|---|
| `AIRIS_API_KEY` | When set, every `/api` and `/api/v1` route except `/health` needs `X-API-Key` (constant-time compare). The Vite dev proxy adds the key server-side, so it never enters the browser bundle. |
| `AIRIS_CORS_ORIGINS` | Comma-separated allowed origins (default: the local Vite dev server) |
| `AIRIS_ENABLE_LIVE_COLLECT=1` | Enables `POST /collect/live`. Even then it needs the key, or a loopback caller if no key is set; runs one at a time; 60 s cooldown |
| `AIRIS_CONTACT_URL` | Contact URL in the collector's User-Agent |
| `AIRIS_STATE_DIR` | Where the database, live log and real panels live (tests use a temp dir) |

---

## Repository layout

```
airis-airfare-price-index/
├── backend/
│   ├── config.py            basket, windows, sources, thresholds, method + security knobs
│   ├── db.py                SQLite schema (SQLAlchemy)
│   ├── cleaning.py          band, itinerary-aware dedupe, MAD outliers, structural rejections
│   ├── index_engine.py      matched/pooled Jevons + Laspeyres, standard errors, lead-time surface
│   ├── ingest.py            the only door for real data; requires provenance
│   ├── persist.py           shared persistence helpers
│   ├── seed.py              simulator history, basket, official series, re-ingest of real data
│   ├── timeutil.py          timezone-safe UTC clock
│   ├── main.py              FastAPI app (one router, mounted at /api and /api/v1)
│   ├── scrapers/            adapter base + the structural simulator
│   ├── sources/             basket (PSD), registry, IndiGo/Akasa collectors, date verification, DGCA/MoSPI loaders
│   ├── jobs/                daily full-basket collection + the scheduled entry point
│   └── validation/          engine recovery, MoSPI metrics, DGCA statement check
├── frontend/                React 18 + Vite + Recharts (9 screens) with vitest render tests
├── data/
│   ├── reference/           MoSPI, DGCA (read-only inputs); optional psd_basket.csv
│   ├── templates/           ingest and PSD basket templates
│   ├── panels/              real panels + provenance (yours)
│   └── live/observations.csv   append-only collection log the database is rebuilt from
├── docs/methodology.md      the mathematical writeup
├── docs/build_diagrams.py   draws the deck diagrams (workflow, architecture, stack, risks, viability)
├── docs/build_deck.py       builds the SIH idea deck on the official template
├── docs/build_details.py    the 'More details' PDF · docs/build_report.py the monthly report PDF
├── docs/DEMO.md             the demo-video script, shot by shot
└── tests/                   pytest (engine, cleaning, ingest, security, jobs, registry, ...)
```

---

## Simulator (CONTROLLED mode)

`backend/scrapers/synthetic.py` generates a year of history from an explicit structural model:

```
fare = base_route_fare × lead_time_surcharge × long_run_trend (~6%/yr) × annual_seasonality
     × day_of_week × portal_bias × promo_shock × lognormal_noise × event_shock
```

Routes differ the way they do in practice: business trunk routes punish late booking harder, leisure routes (Goa, Srinagar) swing more with the seasons. The simulator also injects the defects a real scrape produces (duplicate listings, cancellations, unreadable prices, ₹99 banner prices, broken fare splits) so every cleaning rule is exercised, and records a fare class (Saver or Flexi). It adds, for simulated quotes only, fare components (base, taxes, UDF, and an OTA convenience fee that airlines selling direct do not charge). Real sources are never given components they did not publish.

**What it is for.** Because the generating model is explicit, the noise-free truth can be computed with the *same* index arithmetic and the engine graded against it (`backend/validation/recovery.py`). On the bundled run the index recovers that truth with RMSE ≈ 0.60 points (base 100) and correlation 0.9985. When the highest-priced source is removed for half the series, the matched design's index shifts by about 0.00 points, against about −0.65 for the pooled design. The seed is deterministic across processes (it once depended on Python's randomised `hash()`).

**What it is not.** Evidence the index tracks real fares. The simulator and the estimator share assumptions; only real observations can answer that, which is why the two questions are separate on the Validation page.

## Collection

`python -m backend.jobs.daily` searches **the whole basket every day**: 16 routes × 5 booking windows = 80 searches per source, one at a time, at most one every 2.5 seconds (about 3.5 minutes per airline). If a source asks for less, `--budget N` turns this into a rotating panel that still covers the basket every `80 / N` days. Every observation is appended to `data/live/observations.csv` (the durable record; the workflow commits it), then the REAL_LIVE index is rebuilt from that log.

- A quote is indexed only if the collector **confirmed the departure date on the page**; otherwise it is stored and flagged `window_unverified`.
- Published tariff bands are reference data (`reference_band`), never transaction prices.
- Source health is written only from what a collector actually saw. A wall (robots, CAPTCHA, WAF, auth, rate limit) stops that source for the day.
- Exit codes: `0` collected or expected policy wall, `1` crash, `3` no quotes and a technical failure.

```bash
pip install playwright && playwright install chromium     # JS-rendered pages
```

---

## Compliance posture

Relevant because the intended operator is a government statistical agency:

- **robots.txt is checked and honoured** before the first request to any host, and the check **fails closed** — a host whose robots.txt cannot be read is not scraped.
- **Rate limited** to one request every two seconds per host, with jitter. No parallel hammering.
- **Only publicly displayed, non-personal price data is retained.** No passenger data, no booking data, no PII of any kind.
- **Every collection run is logged** in `scrape_runs` with counts and status, for auditability.
- The intended **production path is a formal data-sharing arrangement** with the airlines and OTAs under the **Collection of Statistics Act, 2008**. Scraping is the bootstrap and the fallback, not the destination.

---

## Calibration and limitations

Stated plainly, because an official statistic is judged on what it admits:

- **The demo series is simulated**, so the engine can be graded against a known answer. The backtest module compares the index built from real fares with DGCA and MoSPI (see *Data modes*).
- **Route weights are passenger shares** (mean of 24 published DGCA city-pair months) unless the PSD supplies its own. Passenger shares are not expenditure shares; booking-window weights remain illustrative.
- **The CPI airfare weight (0.15%) is a placeholder**, configurable so MoSPI can supply the official value.
- **Standard errors are approximate.** They omit weight and coverage uncertainty; in simulation the nominal 95% band covers the truth on about 90% of days.
- **Seasonal adjustment needs two years** and is withheld before then. Even then it is classical decomposition, not X-13ARIMA-SEATS.
- **No chained rebase**: a source that appears after the base period is not matched until the index is rebased.
- **The nowcast is Holt's linear smoothing**, indicative only.
- **The bundled MoSPI series is the Rural All-India sample**; use the Combined series for headline comparisons.

## Roadmap

- Pilot: 30 days of daily live collection on the 16-route basket, then the published DGCA / MoSPI backtest
- Calendar automation in each airline collector (dates are already verified on the page before indexing)
- A licensed data-sharing feed under the Collection of Statistics Act, 2008 (the `ingest` path is ready for it)
- Chained index with annual weight updates and source-entry rebasing
- Expenditure-based route weights
- X-13ARIMA-SEATS seasonal adjustment once the series supports it
- Postgres and a proper migration path for multi-year retention

---

## License

MIT — see [LICENSE](LICENSE).
