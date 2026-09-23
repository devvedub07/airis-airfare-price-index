# Demo runbook (2-minute video)

## Before recording
```bash
pip install -r requirements.txt
python -m backend.seed                    # 2-3 min; rebuilds the simulated history
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8833     # terminal 1
cd frontend && npm install && npm run dev                            # terminal 2
```
Open http://127.0.0.1:5173 at 1440x900, browser zoom 100%.

## Say this up front (one sentence)
"The headline series is a simulator that validates the statistical engine; real fare
observations plug in through a provenance-checked import."  Saying it first is what
keeps the rest of the demo credible.

## Shot list
| # | Page | Show | Say |
|---|---|---|---|
| 1 | Overview | 7-day average, the grey daily line, the 95% band, the basis toggle, Download CSV | "A daily index with its uncertainty, in total-fare and base-fare form, exportable for an NSO analyst." |
| 2 | Overview | Contributions table | "Every move is explainable by route." |
| 3 | Lead time | Premium bar chart, elasticity card | "Booking a day out costs about twice a month out; the surface, not a single price." |
| 4 | Sources | Registry: *configured* vs *observed* | "Health is only ever what a collector actually saw. Blocks are detected, never bypassed." |
| 5 | Validation | Recovered vs truth, then the outage stress test | "The engine recovers a known truth; when the priciest source disappears, the matched design barely moves and a plain average does." |
| 6 | Validation | Section 2, "How to add real observations" | "Real data enters here, with provenance. That is the production path." |
| 7 | Terminal | `curl -H "X-API-Key: ..." localhost:8833/api/v1/index/national` | "The same data, as the NSO/RBI API." |

## Optional: show a real "detected, not bypassed" moment
Only on your own machine, once, and only if you accept hitting a public site:
```bash
pip install playwright && playwright install chromium
AIRIS_ENABLE_LIVE_COLLECT=1 python -m uvicorn backend.main:app --port 8833
```
Then use the button on the Sources page. Expect a BLOCKED / date-unverified result.
That *is* the demo: the system classifies the wall and carries on. Do not promise it succeeds.

## Do not claim
- that the index tracks real fares (no real panel is loaded),
- that the live collectors feed the index (quotes are stored as `window_unverified`),
- "real-time" or "AI/ML" (the nowcast is Holt smoothing),
- that the scripted shocks are real events.
