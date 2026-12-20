# SQL Risk Data Mart and Daily Position Reports

## What it is
A reproducible SQLite risk mart using real Yahoo Finance daily adjusted closing prices with fixed-seed synthetic trades and positions. Raw downloads and source URLs with download dates are saved under data/. The runner reads only local files and never accesses the network.

## Scope / role
Solo implementation of generation, relational schema, SQL reporting, Python reporting and independent verification. Instruments are liquid US stocks and ETFs priced in USD, with long and short positions starting from zero inventory and cash.

## Tech / skills
Python standard library, sqlite3, SQL joins, grouped aggregates, CTEs, LAG, ROW_NUMBER and rolling window functions. No packages installed.

## Impact / metrics
The following values are printed verbatim by the executed runner. Runtime is a single local observation, including query fetching, and varies by machine. The full runtime covers generation, loading, reporting, verification and database backup; documentation writing is excluded.

```json
{
  "run_date": "2026-12-20",
  "data_source": "Yahoo Finance adjusted closes; synthetic trades and positions",
  "dropped_tickers": {},
  "seed": 20261220,
  "sessions": 250,
  "start_date": "2025-01-02",
  "end_date": "2025-12-31",
  "desks": 3,
  "instruments": 20,
  "tables": 5,
  "report_queries": 5,
  "table_rows": {
    "desks": 3,
    "instruments": 20,
    "prices": 5000,
    "trades": 7500,
    "positions": 15000
  },
  "checks_passed": 24754,
  "position_breaks": 0,
  "total_net_pnl_usd": 768160.97,
  "final_gross_exposure_usd": 22762879.73,
  "final_net_exposure_usd": 1029396.93,
  "top_n": 3,
  "final_top_n_gross_weights": {
    "Equity": 0.534962,
    "Macro": 0.490056,
    "RelativeValue": 0.323459
  },
  "query_runtime_ms": {
    "01_daily_pnl": 40.247,
    "02_desk_exposure": 5.718,
    "03_top_concentration": 26.141,
    "04_rolling_pnl": 42.677,
    "05_position_reconciliation": 25.913
  },
  "total_query_runtime_ms": 140.696,
  "build_report_verify_seconds": 0.248716
}
```

## Sources
Yahoo Finance chart API. Exact URLs, download dates and failures: [data/sources.json](data/sources.json). Original response bodies: data/raw/. Download separately with `python3 download_prices.py`; existing attempts are retained.

## Verification
The runner compares every desk and session with an independent cash-plus-inventory ledger, checks inventory, gross and net exposure, concentration ranks and weights, rolling and cumulative P&L, database integrity and foreign keys. An injected position defect must produce adjacent reconciliation breaks and is rolled back before saving. Checks fail with a nonzero exit status.

## Status
Built and verified by executing `python3 run.py` on 2026-12-20. Reproduction command: `python3 run.py` from this project directory. Generated artifacts are replaced on each run, and these notes refresh from the measured output.

## Honest limitations
Real prices, synthetic trades and positions. Simulated results demonstrate SQL and accounting correctness, not trading performance. Sessions come from the saved SPY observations; tickers with incomplete or invalid observations are dropped, never filled. Yahoo adjusted closes incorporate corporate-action adjustments and may be revised by the provider. Trades execute near adjusted closes with simulated adverse slippage and fees. Adjusted prices are not historical executable prices; quantities represent adjusted units. P&L is marked inventory plus cash flow, including execution cost and fees, not a realized/unrealized tax-lot split. No separate dividend cash flows or split quantity adjustments, funding, FX, margin, intraday observations or opening inventory. Corporate-action effects are embedded in adjusted marks. Concentration uses absolute market value within each desk; it does not measure factor risk or net across desks. Rolling windows use available sessions during warmup. SQLite timings are small local batch measurements, not production capacity claims. External backlog and gap-analysis trackers are outside the permitted write scope and are unchanged. No resume was edited.
