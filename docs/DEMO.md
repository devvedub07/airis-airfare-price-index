# Demo video: script and shot list (about 3 minutes)

## Before recording
```bash
pip install -r requirements.txt
python -m backend.seed                          # about 2.5 minutes; rebuilds the demo history
python -m uvicorn backend.main:app --port 8833  # terminal 1 (warms its caches on start)
cd frontend && npm install && npm run dev       # terminal 2
```
Open http://127.0.0.1:5173 in Chrome at **1920×1080, zoom 100%**, full screen (F11).
Every page opens in under 0.1 s once the API has started. Fonts are bundled, so no internet is needed.

## One sentence to say first
"What you see runs on simulated fares, so we can prove the method against a known answer.
Real fares plug in through a provenance-checked import and are never mixed in."

## Shot list
| # | Screen | Do | Say (plain language) | PS item covered |
|---|---|---|---|---|
| 1 | Overview | Pause on the four cards | "One number for what India pays to fly, every day, with its margin of error." | Daily index, dashboard |
| 2 | Overview | Click **Weekly**, then **Monthly** | "The same index weekly, and monthly: the frequency CPI uses." | Daily, weekly, monthly |
| 3 | Overview | Click **Base fare only**, then **Download CSV** | "With or without taxes, UDF and fees; downloadable for any analyst." | Base fare vs taxes |
| 4 | Route basket | Point at the weights | "16 of the busiest routes, weighted by DGCA passenger traffic. PSD can replace the routes and weights with one file." | DGCA basket, PSD module |
| 5 | Lead time | Booking curve, then scroll to the heatmap | "Booking one day ahead costs about twice booking 30 days ahead, and it differs by route." | Elasticity curves, sector heatmaps |
| 6 | Data quality | The seven checks, then the fare split | "Every fare is checked. Nothing is deleted: sold-out is missing, never zero." | Cleaning, sold-out, fare components |
| 7 | Collection & compliance | The eight cards | "Every scraping requirement in the problem statement, and how we meet it. A CAPTCHA is detected, never solved." | Scraping engine, robots.txt, rate limits |
| 8 | Validation | The KPI row, then the backtest module | "The method recovers a known truth within 0.6 points, and a website going offline does not move it. The backtest module compares the index built from real fares with DGCA and MoSPI every month." | Testing, backtest |
| 9 | API for NSO / RBI | Click **/index/monthly** | "The same numbers, live, for MoSPI and RBI systems." | API for NSO and RBI |

## Do not claim
- that the index tracks real fares today (no real panel is loaded yet);
- that live collected fares are in the charts, or that a backtest result exists (the charts use simulated fares);
- "AI" or "machine learning" (the projection is Holt smoothing);
- that the simulated shocks are real events.

## The two GIFs on slide 6
`docs/deck_assets/gif1_index.gif` and `gif2_leadtime.gif` were recorded from this dashboard.
The portal takes a PDF, which shows only the first frame of each GIF, so both open on a frame that reads as a still.
To use your own: right-click the GIF in PowerPoint → Change Picture → From a File (size and position are kept).
