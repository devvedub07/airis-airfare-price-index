# Official and historical reference files

| File | data_mode | What it is |
|---|---|---|
| `mospi_airfare_cpi.csv` | OFFICIAL | MoSPI eSankhyiki CPI item Airfare `07.3.3.1.2.01`, Rural All-India sample. **Not** flight-level quotes. |
| `dgca_city_pair_passengers.csv` | OFFICIAL | DGCA city-pair passenger counts, August 2024–July 2026 (24 months), for the SIH basket. Compiled from the public DGCA monthly statistics. Rows are passengers, not fares. A route-month that was not published is absent. |
| `dgca_tmu_fare_statements.csv` | OFFICIAL | The published DGCA average-fare statement: about +20.5% on 72 domestic sectors, March 2025 to June 2026. The route table was not released. |
| `historical_daily_fares.csv` | REAL_HISTORICAL | Written at seed time. Dated daily micro-panel for a 35-day June–July 2026 window. Days are **not** copies of the monthly MoSPI average. |

Never load MoSPI or DGCA aggregate rows into `fare_quotes`.
