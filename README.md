# APIX — Real-Time Airfare Price Index for India

**A daily, statistically defensible price index for Indian domestic airfare — built to augment MoSPI's Consumer Price Index, which currently prices airfare too infrequently to capture its real volatility.**

<p>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white">
  <img alt="React 18" src="https://img.shields.io/badge/UI-React%2018%20%2B%20Vite-61DAFB?logo=react&logoColor=black">
  <img alt="License MIT" src="https://img.shields.io/badge/license-MIT-blue">
  <img alt="SIH26056" src="https://img.shields.io/badge/SIH-26056-orange">
</p>

> Problem statement **SIH26056** · Ministry of Statistics and Programme Implementation · Travel &amp; Tourism

<!--
  TODO: add a screenshot. Run the app, capture the Overview page, save it to
  docs/screenshot.png, then uncomment the line below.

![APIX dashboard](docs/screenshot.png)
-->

---

## The problem

Airfare is one of the most volatile items in the CPI basket. It is also one of the most sparsely measured: prices are collected infrequently and published with a lag, so a fare spike during a festival season or a fuel shock is smoothed away long before it reaches a published number.

APIX collects fares from airline and OTA portals **every day**, across a stratified sample of routes and booking windows, and turns them into an index number — not an average.

## Why a naive average does not work

An official price index has to survive four problems that a simple mean of scraped prices fails. Each one drives a specific design decision:

| | The failure mode | The fix |
|---|---|---|
| **P1** | **An airfare is not a price, it is a price *surface*** over days-to-departure. Averaging a 1-day fare with a 60-day fare measures your sampling calendar, not inflation. | Stratify into elementary cells of `(date × route × booking window)` — only ever compare like with like. |
| **P2** | **Fare distributions are right-skewed and heavy-tailed.** An arithmetic mean tracks the tail, not the typical consumer. | Use the **geometric mean** as the elementary aggregate. |
| **P3** | **Portals differ in level** — convenience fees, cashback, exclusive fares. Anything built on price *levels* moves when the source mix changes. | Work in **price relatives**, not levels. A constant portal bias cancels in the ratio. |
| **P4** | **Coverage is never complete.** Some scrapes fail. The index must not jump because one route went missing on a Tuesday. | **Renormalise weights** over what was actually observed, and publish coverage alongside the index. |

## How the index is constructed

The same two-tier design the CPI itself uses.

**Tier 1 — elementary aggregation.** Within each `(collection_date × route × booking_window)` cell, take the geometric mean of all accepted fares, then form a **Jevons price relative** against the base period (the first 30 days of collection):

```
cell_price(t) = exp( mean( ln fare ) )        within one cell
relative(t)   = cell_price(t) / cell_price(base)
```

**Tier 2 — aggregation with weights.** Booking windows combine by a **weighted geometric mean** (consumer booking-behaviour weights); routes then combine by a **weighted arithmetic mean** — a fixed-weight **Laspeyres** form — using passenger-share weights:

```
route_index    = 100 · exp( Σ wᵢ·ln(relativeᵢ) / Σ wᵢ )     windows,  geometric
national_index = Σ wᵣ · index_r / Σ wᵣ                      routes,   arithmetic (Laspeyres)
```

Geometric across windows because they are the same product bought at different times, so a multiplicative average keeps the index invariant to which window is treated as the reference. Arithmetic across routes because those weights are expenditure-type shares, and the question — *what happened to the average traveller's total airfare bill?* — is additive.

Both tiers divide by `Σ w` rather than by 1.0, so a missing route or window renormalises the basket instead of biasing it.

**Post-processing:** classical multiplicative seasonal adjustment, month-on-month and year-on-year rates on the monthly mean, contribution to headline CPI in percentage points, per-route surge detection, and a Holt linear-trend nowcast.

Full mathematical writeup: **[docs/methodology.md](docs/methodology.md)**.

---

## Quickstart

**Requirements:** Python 3.10+, Node 18+, and about 250 MB of free disk for the generated database.

### 1. Get the code

```bash
git clone https://github.com/<your-username>/apix-airfare-price-index.git
cd apix-airfare-price-index
```

### 2. Backend — install, seed, serve

```bash
# (optional but recommended) isolate dependencies
python3 -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate

pip install -r requirements.txt

# Generate ~395 days of history and compute the index. Takes 60–90 seconds
# and writes data/apix.db (~100 MB). Required on a fresh clone.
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
rm -f data/apix.db && python -m backend.seed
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

## The dashboard

Five pages, all served from the same API:

| Page | What it shows |
|---|---|
| **Overview** | Headline national index, seasonally adjusted series, MoM/YoY, CPI contribution, 30-day nowcast |
| **Routes** | Per-route index and 120-day series, ordered by basket weight |
| **Alerts** | Fare-surge and fare-drop detections with their z-scores |
| **Quality** | Rejection rates by reason, accept rate by source, the collection-run log |
| **Methodology** | The four failure modes and the index construction, in-app |

## API

| Endpoint | Returns |
|---|---|
| `GET /api/health` | Liveness probe |
| `GET /api/meta` | Route basket, booking windows, sources, CPI weight |
| `GET /api/index/national` | Daily series, SA series, MoM/YoY, 30-day nowcast, CPI contribution |
| `GET /api/index/routes` | Latest value and 120-day series per route |
| `GET /api/alerts` | Surge and drop alerts from the route-level index |
| `GET /api/quality` | Rejection rates by reason, accept rate by source, recent runs |
| `GET /api/route/{code}/fares` | Raw fare points for one route — **including rejected quotes and the rule that rejected them** |

That last endpoint is deliberate: it is the drill-down that shows the index is not a black box.

---

## Repository layout

```
apix-airfare-price-index/
├── backend/
│   ├── config.py           route basket, weights, booking windows, sources, thresholds
│   ├── db.py               SQLite schema (SQLAlchemy) — 4 tables
│   ├── cleaning.py         plausibility band, dedupe, MAD outlier rejection
│   ├── index_engine.py     the statistical core — Jevons + Laspeyres, SA, alerts, nowcast
│   ├── scrapers/
│   │   ├── base.py         adapter interface, rate limiting, robots.txt
│   │   ├── synthetic.py    structural fare-surface simulator (demo mode)
│   │   └── live.py         real scraping adapters (httpx/BeautifulSoup + Playwright)
│   ├── seed.py             generates a year of history and computes the index
│   └── main.py             FastAPI app — 7 endpoints
├── frontend/               React 18 + Vite + Recharts dashboard (5 pages)
├── docs/methodology.md     full mathematical writeup
└── data/apix.db            SQLite database — generated, git-ignored
```

### Data model

| Table | Holds |
|---|---|
| `routes` | The basket and its passenger-share weights |
| `fare_quotes` | One observed price — the raw statistical unit, **including rejected rows and their reason** |
| `index_values` | Computed points at `level ∈ {NATIONAL, ROUTE, WINDOW}` with SA, MoM, YoY, coverage |
| `scrape_runs` | Audit trail — start, finish, mode, targets, collected, rejected, status |

Nothing is ever deleted during cleaning. Rejected quotes stay in `fare_quotes` with `is_valid = False` and a `reject_reason`, which is what makes the rejection rate itself a publishable quality indicator.

---

## Demo mode vs. live mode

`backend/scrapers/synthetic.py` generates a full year of history from an explicit structural model:

```
fare = base_route_fare
     × lead_time_surcharge     booking curve
     × long_run_trend          ~6% annualised fuel and capacity drift
     × annual_seasonality      May–June holidays, Oct–Dec festive
     × day_of_week             Friday and Sunday departure premiums
     × portal_bias             convenience fee vs. cashback
     × promo_shock             flash sales
     × lognormal_noise         inventory bucket randomness
     × event_shock             ATF price spike, Diwali peak, capacity withdrawal
```

**Why this exists:** a live scraper cannot backfill history. On day one of a real deployment there is one data point and nothing to compare it to. The statistical engine — which is the actual subject of this problem statement — cannot be demonstrated or validated without a year of plausible history behind it.

It is also a genuine validation strategy rather than a shortcut: because the generating model is explicit, the ground truth is known in closed form, and the index engine can be checked for whether it recovers the 6% drift and the three scripted shocks out of the noisy quotes. That check is impossible against live data.

`backend/scrapers/live.py` contains the real collection adapters — httpx + BeautifulSoup for server-rendered pages, Playwright for JavaScript SPA portals — with rate limiting, jitter and robots.txt compliance built into the base class. Switching `mode="synthetic"` to `mode="live"` in `seed.py`, and filling in each portal's current CSS selectors in `SELECTOR_REGISTRY`, points the identical cleaning and index pipeline at real data. **The statistics do not change.** That is the point of the adapter boundary.

To use the Playwright adapters:

```bash
pip install playwright && playwright install chromium
```

They fall back silently to zero quotes if Playwright is absent, so the demo never crashes on a machine without a browser engine.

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

- **Weights are illustrative.** Route weights are modelled on publicly reported DGCA domestic traffic patterns; booking-window weights on typical booking-behaviour shares. Production replaces both with the official DGCA monthly passenger-carried tables. Every weight lives in `backend/config.py`.
- **The CPI airfare weight (0.15%) is a placeholder** and is configurable, so MoSPI can plug in the official basket weight.
- **Seasonal adjustment is classical decomposition**, not X-13ARIMA-SEATS. At 395 days of history the heavier method is not honest; the interface is where it drops in.
- **The nowcast is Holt's linear smoothing**, published as indicative only. For an official statistic, a method a statistician can audit line by line beats a black box.
- **The demo runs on synthetic data**, for the reasons set out above.

## Roadmap

- Swap illustrative weights for official DGCA passenger tables
- Chained index with annual weight updates, rather than a fixed base
- X-13ARIMA-SEATS seasonal adjustment once the series supports it
- Scheduled daily collection with retry and backfill
- Postgres and a proper migration path for multi-year retention

---

## License

MIT — see [LICENSE](LICENSE).
