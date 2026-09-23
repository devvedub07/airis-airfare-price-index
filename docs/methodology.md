# airis — Methodology

**Construction of a daily airfare price index for India.**
Problem statement SIH26056 · Ministry of Statistics and Programme Implementation.

This document sets out the statistical construction implemented in
`backend/index_engine.py` and `backend/cleaning.py`: the sampling design, the
elementary aggregation, the weighting structure, the post-processing, and the
limitations that a reviewer should hold it to.

---

## 1. Notation

| Symbol | Meaning |
|---|---|
| $t$ | Collection date (the day the fare was observed) |
| $r$ | Route, one of 16 city pairs in the basket |
| $b$ | Booking window, one of five strata by days-to-departure |
| $s$ | Source, one of eight portals (4 OTAs, 4 airline sites) |
| $p_{t,r,b,s,k}$ | The $k$-th observed fare in cell $(t,r,b)$ from source $s$, in INR, all-inclusive |
| $c_{t,r,b}$ | Elementary cell price |
| $R_{t,r,b}$ | Jevons price relative for that cell |
| $w_b$ | Consumer booking-behaviour weight for window $b$, $\sum_b w_b = 1$ |
| $w_r$ | Passenger-share weight for route $r$, $\sum_r w_r = 1$ |
| $I_{t,r}$ | Route-level index |
| $I_t$ | National index |

The **elementary cell** is the triple $(t, r, b)$. It is the finest level at
which the index is defined, and the level at which no weights are available.

---

## 2. Sampling design

### 2.1 The route basket

Sixteen city pairs that together carry the large majority of Indian domestic
scheduled traffic. Each carries a weight $w_r$ equal to its share of domestic
passengers, normalised to sum to one within the basket. These are the
**upper-level Laspeyres weights**.

The weights currently in `backend/config.py` are illustrative and modelled on
publicly reported DGCA domestic traffic patterns. In production they are
replaced by the official DGCA monthly passenger-carried tables. No code change
is required; the basket is data.

### 2.2 Booking-window strata

An airfare is not a single price. The same seat on the same flight has a
different price depending on how far in advance it is bought — the *booking
curve*. Sampling without controlling for this measures the sampling calendar
rather than price change.

The design therefore stratifies by days-to-departure:

| Stratum | Days ahead | Consumer weight $w_b$ | Typical multiplier vs. 30-day fare |
|---|---|---|---|
| W01 | 1 | 0.09 | 1.95 |
| W07 | 7 | 0.18 | 1.38 |
| W15 | 15 | 0.26 | 1.12 |
| W30 | 30 | 0.28 | 1.00 |
| W60 | 60 | 0.19 | 0.92 |

$w_b$ is the share of tickets actually sold in each window, so the aggregate
reflects how consumers really book rather than treating all lead times as
equally important.

### 2.3 Sources

Four online travel aggregators and four airline portals. Portals differ
systematically in level because of convenience fees, cashback and portal-exclusive
fares. This is handled by construction rather than by adjustment — see §4.3.

### 2.4 Sample size

$16 \text{ routes} \times 5 \text{ windows} \times 8 \text{ sources} = 640$
elementary observations targeted per day, each returning two to four itineraries.

---

## 3. Cleaning

Implemented in `backend/cleaning.py`. Scraped fares are dirty in four specific
ways, and each has its own rule.

### 3.1 Plausibility band

Any fare outside $[₹700,\ ₹90{,}000]$ is a parsing error or a wrong product
(business class, multi-city) rather than a fare, and is rejected as
`out_of_band`.

### 3.2 De-duplication

The same itinerary is often listed twice by one portal. Rows duplicated on
$(\text{source}, \text{route}, \text{departure date}, \text{fare})$ are rejected
as `duplicate`, keeping the first.

### 3.3 Outlier rejection

Genuine but unrepresentative fares — the last unsold seat at four times the
going rate — are rejected **within each elementary cell** using the
Iglewicz–Hoaglin modified $z$-score:

$$
z_i = \frac{0.6745\,(x_i - \tilde{x})}{\mathrm{MAD}}, \qquad
\mathrm{MAD} = \mathrm{median}\big(|x_i - \tilde{x}|\big)
$$

where $\tilde{x}$ is the cell median. An observation is rejected as
`mad_outlier` when $|z_i| > 3.5$. Cells with fewer than four observations are
left untouched, and a degenerate cell (all fares identical, $\mathrm{MAD}=0$)
rejects nothing.

The MAD is used rather than the standard deviation because it is robust: a
single extreme fare inflates the standard deviation enough to hide itself
inside a $3.5\sigma$ band, but barely moves the MAD. The constant $0.6745$ is
the inverse of the 75th percentile of the standard normal, and rescales the
MAD so that $z$ is comparable to a conventional $z$-score under normality.

### 3.4 Flag, never delete

Rejected rows are **retained** in `fare_quotes` with `is_valid = False` and a
`reject_reason`. Nothing is dropped from the database.

This matters for two reasons. First, the rejection rate — overall, by reason,
and by source — becomes a **published data-quality indicator** rather than an
invisible internal step. Second, an official statistic must be reproducible
from its inputs: a reviewer can recompute the index from the raw table and
confirm that exactly the flagged rows were excluded.

---

## 4. Tier 1 — elementary aggregation

### 4.1 The cell price

Within each elementary cell $(t, r, b)$, over all accepted fares from all
sources:

$$
c_{t,r,b} \;=\; \exp\!\left( \frac{1}{n_{t,r,b}} \sum_{k=1}^{n_{t,r,b}} \ln p_{t,r,b,k} \right)
$$

the **geometric mean**.

**Why not the arithmetic mean?** Fare distributions are right-skewed and
heavy-tailed, so the arithmetic mean tracks the tail rather than the typical
consumer. Concretely: a cell in which half the fares double and half halve has
an *unchanged* geometric mean — correct, since the typical traveller is no
better or worse off — but a 25% higher arithmetic mean.

**Why not the median?** The geometric mean uses every observation, so it is
substantially less jumpy on the small samples a single route-day yields.
The median discards most of the information in a cell of six to twelve fares.

**Why not a unit value?** A unit value (total revenue ÷ total seats) would be
preferable if transaction data existed, but it is not observable from public
portals, and it is not what a consumer faces at the point of search.

### 4.2 The base period

The base period is the **first 30 days of collection**. For each cell, the base
price is the geometric mean of that cell's daily prices across those 30 days:

$$
c^{\,0}_{r,b} \;=\; \exp\!\left( \frac{1}{|T_0|} \sum_{t \in T_0} \ln c_{t,r,b} \right)
$$

A 30-day base rather than a single day, so that day-of-week and short-run
promotional noise do not become permanently embedded in every subsequent
relative.

### 4.3 The Jevons relative

$$
R_{t,r,b} \;=\; \frac{c_{t,r,b}}{c^{\,0}_{r,b}}
$$

This is the **Jevons index** form. Everything downstream operates on relatives,
never on levels, and this is what makes the index immune to systematic portal
bias: if a portal's fares are uniformly $\beta$ times the market level, then
$\beta$ appears in both numerator and denominator and cancels exactly.

The practical consequence: **the index does not move when the source mix
changes.** A day on which an expensive portal fails to respond does not
register as deflation. An index built on price levels has no such protection.

---

## 5. Tier 2 — aggregation

### 5.1 Booking windows → route index

$$
I_{t,r} \;=\; 100 \cdot \exp\!\left( \frac{\sum_{b \in B_t} w_b \ln R_{t,r,b}}{\sum_{b \in B_t} w_b} \right)
$$

a **weighted geometric mean**, where $B_t$ is the set of windows actually
observed on day $t$.

Geometric at this tier because the five windows are the *same product bought at
different times*. A multiplicative average keeps the index invariant to which
window is treated as the reference point — an important property, since the
choice of W30 as the reference is a convention, not a finding.

### 5.2 Routes → national index

$$
I_t \;=\; \frac{\sum_{r \in \mathcal{R}_t} w_r \, I_{t,r}}{\sum_{r \in \mathcal{R}_t} w_r}
$$

a **weighted arithmetic mean** — a fixed-weight **Laspeyres** form — where
$\mathcal{R}_t$ is the set of routes observed on day $t$.

Arithmetic at this tier because these weights are expenditure-type shares. The
question being asked has changed: it is now *what happened to the total airfare
bill of the average traveller*, which is an additive question. This is exactly
the asymmetry the CPI itself uses — geometric elementary aggregates under a
weighted arithmetic upper level.

### 5.3 Renormalisation and coverage

Both tiers divide by $\sum w$ over the **observed** set rather than by 1.0.

Without this, a missing route would contribute zero to the numerator while
still occupying its weight in the denominator, and the index would fall by
exactly that route's weight — a pure artefact of a failed scrape. Renormalising
means a missing route is *imputed at the basket average*, which is the standard
national-statistical-office treatment for a temporarily unavailable item.

Coverage is then published rather than hidden:

$$
\text{coverage}_t \;=\; 100 \cdot \frac{\sum_{r \in \mathcal{R}_t} w_r}{\sum_{r} w_r}
$$

the share of the **weighted** basket observed. A weighted rather than a count
measure, because losing DEL–BOM matters more than losing DEL–IXC.

---

## 6. Post-processing

### 6.1 Seasonal adjustment

Classical multiplicative decomposition, $I_t = T_t \times S_t \times \varepsilon_t$:

1. **Trend** $T_t$ — a 31-day centred moving average, which annihilates both the
   weekly cycle and within-month noise.
2. **Seasonal factor** $S_m$ — the mean of $I_t / T_t$ by calendar month,
   normalised so that $\overline{S} = 1$, which makes the adjustment unbiased
   over a full year.
3. **Adjusted series** $I^{SA}_t = I_t / S_{m(t)}$.

Applied only when the series exceeds 60 observations; below that the raw series
is returned unchanged rather than adjusted on evidence that does not exist.

**Limitation.** With a longer series MoSPI would use X-13ARIMA-SEATS, which
handles trading-day effects, moving holidays (Diwali moves ~20 days year to
year, which matters enormously here), outlier detection and revision policy.
The implementation here is the same decomposition idea in fifteen auditable
lines, and is labelled indicative in the interface.

### 6.2 Growth rates

Month-on-month and year-on-year rates are computed on the **monthly mean** of
the daily index, not day-on-day:

$$
\pi^{MoM}_m = \frac{\bar{I}_m}{\bar{I}_{m-1}} - 1, \qquad
\pi^{YoY}_m = \frac{\bar{I}_m}{\bar{I}_{m-12}} - 1
$$

A day-on-day year-on-year rate is dominated by which weekday each date fell on.
CPI is published monthly, so the monthly mean is also the comparable object.

### 6.3 Contribution to headline CPI

$$
\text{contribution (pp)} \;=\; \frac{\omega_{\text{airfare}}}{100} \times \pi^{YoY}
$$

where $\omega_{\text{airfare}}$ is the airfare weight in the all-India CPI
basket, configurable and currently set to an illustrative 0.15%.

At that weight, a 20% year-on-year airfare increase contributes approximately
**0.03 percentage points** to headline CPI.

That number is small, and the argument is not that this changes the headline.
It is that the 0.03 pp is *currently estimated from a lagged, sparsely collected
sample*, and this system replaces the estimate with a daily, near-census
measurement of the same quantity — while producing a same-day surge signal as a
by-product.

### 6.4 Surge detection

Operating on the route-level index, for each route independently:

$$
\ell_t = \ln I_{t,r} - \ln I_{t-1,r}, \qquad
z_t = \frac{\ell_t - \mu_t}{\sigma_t}
$$

where $\mu_t$ and $\sigma_t$ are the rolling mean and standard deviation of
$\ell$ over a trailing 14-day window (minimum 7 observations). A route-day is
flagged when $|z_t| > 2.5$, signed as a spike or a drop.

Log differences rather than percentage changes, so that a +50% move and a −33%
move — which are the same move in opposite directions — receive symmetric
treatment. The reference distribution is the route's **own** recent behaviour,
so a structurally volatile route (DEL–SXR, $\sigma = 0.46$) is not permanently
flagged relative to a stable one (DEL–IXC, $\sigma = 0.25$).

This is the operational output: the same pipeline that measures inflation gives
a regulator a same-day tariff-spike alert on a named route.

### 6.5 Nowcast

Holt's linear (double) exponential smoothing, $\alpha = 0.25$, $\beta = 0.08$:

$$
\begin{aligned}
\ell_t &= \alpha y_t + (1-\alpha)(\ell_{t-1} + b_{t-1}) \\
b_t &= \beta(\ell_t - \ell_{t-1}) + (1-\beta) b_{t-1} \\
\hat{y}_{t+h} &= \ell_t + h\,b_t
\end{aligned}
$$

published for a 30-day horizon.

Deliberately simple. A statistical agency publishing a forward-looking number
must be able to explain how it was produced to a legislature, and a method that
can be audited line by line is worth more in that setting than a marginal gain
in out-of-sample error from a black box. Published as indicative only.

---

## 7. Validation

The synthetic generator in `backend/scrapers/synthetic.py` is an **explicit
structural model**:

$$
p = P_r \cdot \lambda_b \cdot e^{0.06t/365} \cdot \Sigma(d) \cdot D(d) \cdot \beta_s \cdot \Phi \cdot e^{\eta} \cdot E(t)
$$

with terms for the route base fare, booking-curve surcharge, a 6% annualised
trend, annual seasonality, day-of-week departure premium, portal bias,
promotional shocks, lognormal inventory noise, and three scripted events (an
ATF price spike, a Diwali demand peak, a capacity withdrawal).

Because the generating process is known in closed form, the index engine can be
tested against ground truth: does the computed index recover the 6% drift, the
seasonal shape, and the three shocks from noisy, incompletely observed quotes?
That test is available for synthetic data and **structurally unavailable for
live data**, where no ground truth exists. This is the second and less obvious
reason the simulator is part of the design rather than a stand-in for it.

The generator also injects realistic failure — 90% source success per cell and
1.5% of scrapes failing outright — so the renormalisation path of §5.3 is
exercised rather than assumed.

---

## 8. Known limitations

1. **Weights are illustrative.** Both route and booking-window weights need
   replacing with official DGCA and booking-behaviour data before any published
   use.
2. **Fixed base, not chained.** The index is fixed-base Laspeyres against the
   first 30 days. A production index would chain annually with updated weights
   to avoid substitution bias accumulating.
3. **No quality adjustment.** A non-stop and a one-stop itinerary on the same
   route are not the same product. The current design records `stops` but does
   not hedonically adjust for it.
4. **Economy cabin only.** Business and premium economy are out of scope.
5. **Seasonal adjustment is classical**, not X-13ARIMA-SEATS — see §6.1.
6. **Moving holidays are not modelled.** Diwali shifts by roughly twenty days
   year to year; a calendar-month seasonal factor smears that shift.
7. **Demo data is synthetic**, for the reasons set out in §7 and in the README.

---

## 9. References

The construction follows standard national-statistical-office practice as set
out in:

- ILO/IMF/OECD/UNECE/Eurostat/World Bank, *Consumer Price Index Manual:
  Concepts and Methods* — elementary aggregate formulae (Jevons, Dutot,
  Carli) and their axiomatic properties; two-tier index construction.
- Iglewicz, B. and Hoaglin, D. C. (1993), *How to Detect and Handle Outliers* —
  the modified $z$-score used in §3.3.
- Holt, C. C. (1957), *Forecasting Seasonals and Trends by Exponentially
  Weighted Moving Averages* — the nowcast in §6.5.
- Ministry of Statistics and Programme Implementation, *Consumer Price Index
  (Base 2012=100)* — basket structure and the placement of air fare within
  Transport &amp; Communication.
