# SQL Risk Data Mart and Daily Position Reports

A SQLite risk data mart with SQL reports for daily P&L, exposure, concentration, rolling P&L and position reconciliation across three trading desks, cross-checked against a separate Python ledger.

**Data:** REAL: Yahoo Finance daily adjusted closing prices for 20 US stocks and ETFs (2025-01-02 to 2025-12-31). SYNTHETIC: all trades, positions and fees, generated with a fixed seed starting from zero inventory.

## Results

From `reports/metrics.json` (USD):

| Metric | Value |
|---|---:|
| Sessions / desks / instruments | 250 / 3 / 20 |
| Synthetic trades / position rows | 7,500 / 15,000 |
| Ledger cross-checks passed | 24,754 |
| Position reconciliation breaks | 0 |
| Total net P&L (simulated) | 768,160.97 |
| Final gross exposure | 22,762,879.73 |
| Final net exposure | 1,029,396.93 |
| Build, report and verify time (varies by machine) | 0.25 s |

![Cumulative P&L and gross exposure by desk](outputs/desk_pnl_exposure.png)

## How to run

Python standard library only for the mart; `make_chart.py` also needs matplotlib. From this directory:

```sh
python3 run.py          # offline: builds the database, runs SQL reports, verifies
python3 make_chart.py   # redraws outputs/desk_pnl_exposure.png from reports/*.csv
```

## Limits

- Prices are real but trades and positions are simulated, so the P&L demonstrates SQL and accounting correctness, not trading performance.
- Adjusted closes embed corporate-action effects; simulated executions near them are not historical executable prices.
- No intraday data, separate dividend cash flows, split quantity adjustments, funding, FX, margin or tax-lot accounting.
- Concentration is by absolute market value within a desk; it is not a factor risk measure. The chart shows P&L and exposure, not VaR.

## Details

SQLite risk reporting using real Yahoo Finance daily adjusted closing prices and fixed-seed synthetic trades and positions. Python standard library only; the separate downloader uses system curl with certificate verification. Nothing is installed.

Reproduce fully offline from this directory:

```sh
python3 run.py
```

The runner loads saved observations, builds the database, runs SQL reports and ledger cross-check verification, and writes measured results to `reports/metrics.json` and `Project_Notes.md`. Financial results reproduce exactly; timings vary. Failed checks exit unsuccessfully.

For the separate one-time acquisition, run `python3 download_prices.py`. It requests each ticker once with a browser User-Agent and a pause, saves raw JSON in `data/raw/`, and records URLs, UTC download dates and failures in `data/sources.json`. Existing attempts are retained without refetching. Initial Python certificate-chain failures are preserved in `data/initial_tls_failures.json`; successful downloads use the system curl trust configuration.

The calendar comes from saved SPY observations within the target calendar year. Instruments must have exactly the same sessions and valid adjusted closes throughout; otherwise the entire ticker is dropped and reported in metrics. No price filling or invented observations.

- `run.py`: offline loading, deterministic trade simulation, reporting, verification and measured notes.
- `download_prices.py`: separate market-data acquisition.
- `sql/schema.sql`: relational schema, constraints, index and daily desk P&L view.
- `sql/01_daily_pnl.sql`: holding P&L, execution P&L, fees and net P&L.
- `sql/02_desk_exposure.sql`: long, short, net and gross exposure.
- `sql/03_top_concentration.sql`: ranked names and cumulative desk weights.
- `sql/04_rolling_pnl.sql`: cumulative and trailing session P&L.
- `sql/05_position_reconciliation.sql`: inventory changes versus trades.
- `data/risk_mart.sqlite`: generated mart.
- `reports/`: query CSVs, daily report and measured metrics.
- `Project_Notes.md`: scope, source provenance, measured results and limitations.

Daily P&L is change in marked inventory plus trading cash flow less fees. A separate Python cash ledger (same generated trades and same cash-plus-inventory identity, so a consistency check rather than a fully independent model) verifies every desk/session, exposures, inventory, concentration and rolling P&L. Reconciliation must also detect an injected inventory defect, rolled back before saving.

Prices are adjusted closes, with corporate-action effects embedded. Simulated executions near these marks are not historical executable prices, and quantities represent adjusted units. There are no intraday observations, separate dividend cash flows, split quantity adjustments, funding, FX, margin or tax-lot accounting. Results demonstrate accounting and SQL, not investment performance. See generated notes for the exact run metrics.
