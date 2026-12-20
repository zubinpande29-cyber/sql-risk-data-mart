"""Build and independently verify a risk mart with real adjusted closes and synthetic trades. Standard library only."""
import csv
import datetime as dt
import json
import math
from pathlib import Path
import random
import sqlite3
import time

ROOT = Path(__file__).resolve().parent
SEED = 20261220
TOP_N = 3
DESKS = ('Equity', 'Macro', 'RelativeValue')
SYMBOLS = ()


def load_prices():
    manifest = json.loads((ROOT/'data/sources.json').read_text())
    series, dropped = {}, {}
    for source in manifest['sources']:
        symbol = source['ticker']
        if source['status'] != 'downloaded':
            dropped[symbol] = source.get('error', 'download failed')
            continue
        try:
            chart = json.loads((ROOT/source['raw_file']).read_text())['chart']['result'][0]
            timestamps = chart['timestamp']
            adjusted = chart['indicators']['adjclose'][0]['adjclose']
            if len(timestamps) != len(adjusted):
                raise ValueError('timestamp and adjusted close lengths differ')
            observations = {}
            for timestamp, price in zip(timestamps, adjusted):
                date = dt.datetime.fromtimestamp(timestamp, dt.timezone.utc).date().isoformat()
                if not date.startswith('2025-'):
                    continue
                if price is None or not math.isfinite(price) or price <= 0:
                    raise ValueError('missing or invalid adjusted close')
                if date in observations:
                    raise ValueError('duplicate session')
                observations[date] = price
            if not observations:
                raise ValueError('no calendar-year observations')
            series[symbol] = observations
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            dropped[symbol] = str(exc)
    if 'SPY' not in series:
        raise ValueError('SPY reference calendar unavailable; cannot verify trading sessions')
    days = sorted(series['SPY'])
    if days[0] > '2025-01-03' or days[-1] < '2025-12-30':
        raise ValueError('reference calendar does not cover the year')
    for symbol in list(series):
        if sorted(series[symbol]) != days:
            dropped[symbol] = 'session coverage differs from saved SPY calendar; entire ticker excluded'
            del series[symbol]
    if len(series) < TOP_N:
        raise ValueError('insufficient complete instruments')
    return days, series, dropped


def generate():
    global SYMBOLS
    days, series, dropped = load_prices()
    SYMBOLS = tuple(sorted(series))
    rng = random.Random(SEED)
    quantities = {(d, s): 0 for d in DESKS for s in SYMBOLS}
    prices, trades, positions = [], [], []
    for date in days:
        marks = {symbol: series[symbol][date] for symbol in SYMBOLS}
        prices.extend((date, symbol, marks[symbol]) for symbol in SYMBOLS)
        for _ in range(30):
            desk, symbol = rng.choice(DESKS), rng.choice(SYMBOLS)
            qty = rng.choice((-1, 1)) * rng.randint(1, 20) * 10
            execution = round(marks[symbol] * (1 + (1 if qty > 0 else -1) * rng.uniform(0, 0.001)), 4)
            fee = round(abs(qty) * 0.005, 4)
            trades.append((len(trades)+1, date, desk, symbol, qty, execution, fee))
            quantities[desk, symbol] += qty
        positions.extend((date, d, s, quantities[d, s]) for d in DESKS for s in SYMBOLS)
    return days, prices, trades, positions, dropped


def verify(conn, days, prices, trades, positions, results):
    """Independent cash plus marked inventory oracle, without the SQL P&L formula."""
    checks = 0
    def check(condition, message):
        nonlocal checks
        if not condition:
            raise AssertionError(message)
        checks += 1
    def close(actual, expected, message):
        check(math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-7), message)
    check(conn.execute('PRAGMA integrity_check').fetchone()[0] == 'ok', 'integrity')
    check(not conn.execute('PRAGMA foreign_key_check').fetchall(), 'foreign keys')
    check(not results['05_position_reconciliation'], 'position reconciliation')
    marks = {(date,s): px for date,s,px in prices}
    by_date = {date: [] for date in days}
    for trade in trades:
        by_date[trade[1]].append(trade)
    quantities = {(d,s): 0 for d in DESKS for s in SYMBOLS}
    cash = dict.fromkeys(DESKS, 0.0)
    previous = dict.fromkeys(DESKS, 0.0)
    histories = {d: [] for d in DESKS}
    pnl_rows = {(r['report_date'],r['desk_id']): r for r in results['01_daily_pnl']}
    exposure_rows = {(r['report_date'],r['desk_id']): r for r in results['02_desk_exposure']}
    rolling_rows = {(r['report_date'],r['desk_id']): r for r in results['04_rolling_pnl']}
    concentration = {}
    for r in results['03_top_concentration']:
        concentration.setdefault((r['report_date'],r['desk_id']), []).append(r)
    snapshots = {(date,d,s): q for date,d,s,q in positions}
    for date in days:
        for _,_,d,s,q,px,fee in by_date[date]:
            quantities[d,s] += q
            cash[d] -= q*px + fee
        for d in DESKS:
            values = {s: quantities[d,s]*marks[date,s] for s in SYMBOLS}
            for s in SYMBOLS:
                check(snapshots[date,d,s] == quantities[d,s], 'inventory oracle')
            equity = cash[d] + sum(values.values())
            pnl = equity - previous[d]
            previous[d] = equity
            histories[d].append(pnl)
            close(pnl_rows[date,d]['net_pnl'], pnl, 'cash ledger pnl')
            gross = sum(abs(v) for v in values.values())
            exp = exposure_rows[date,d]
            close(exp['gross_exposure'], gross, 'gross exposure')
            close(exp['net_exposure'], sum(values.values()), 'net exposure')
            close(exp['long_exposure']-exp['short_exposure'], exp['net_exposure'], 'long short identity')
            roll = rolling_rows[date,d]
            close(roll['cumulative_pnl'], equity, 'cumulative pnl')
            close(roll['rolling_20_session_pnl'], sum(histories[d][-20:]), 'rolling pnl')
            expected = sorted(SYMBOLS, key=lambda s: (-abs(values[s]),s))[:TOP_N]
            rows = concentration[date,d]
            check([r['symbol'] for r in rows] == expected, 'top symbols')
            cumulative = 0.0
            for row in rows:
                weight = abs(values[row['symbol']])/gross if gross else None
                if weight is None:
                    check(row['gross_weight'] is None, 'zero gross weight')
                else:
                    cumulative += weight
                    close(row['gross_weight'], weight, 'concentration weight')
                    close(row['cumulative_weight'], cumulative, 'cumulative weight')
    # Prove the reconciliation query detects an intentional inventory defect; rollback restores the mart.
    conn.execute('SAVEPOINT defect')
    conn.execute('UPDATE positions SET quantity=quantity+1 WHERE position_date=? AND desk_id=? AND symbol=?',
                 (days[10], DESKS[0], SYMBOLS[0]))
    defects = conn.execute((ROOT/'sql/05_position_reconciliation.sql').read_text()).fetchall()
    check(len(defects) == 2, 'injected defect must break both adjacent inventory transitions')
    conn.execute('ROLLBACK TO defect')
    conn.execute('RELEASE defect')
    return checks


def main():
    start = time.perf_counter()
    for name in ('data','reports'):
        (ROOT/name).mkdir(exist_ok=True)
    days, prices, trades, positions, dropped = generate()
    # Build in memory, then atomically replace the generated database after verification.
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.executescript((ROOT/'sql/schema.sql').read_text())
    conn.executemany('INSERT INTO desks VALUES (?)', ((d,) for d in DESKS))
    conn.executemany('INSERT INTO instruments VALUES (?,?,?)', ((s,'US_stock_or_ETF','USD') for s in SYMBOLS))
    conn.executemany('INSERT INTO prices VALUES (?,?,?)', prices)
    conn.executemany('INSERT INTO trades VALUES (?,?,?,?,?,?,?)', trades)
    conn.executemany('INSERT INTO positions VALUES (?,?,?,?)', positions)
    conn.commit()
    results, timings = {}, {}
    queries = sorted((ROOT/'sql').glob('[0-9]*.sql'))
    for path in queries:
        t = time.perf_counter()
        cursor = conn.execute(path.read_text(), {'top_n': TOP_N})
        rows = cursor.fetchall()
        timings[path.stem] = round((time.perf_counter()-t)*1000, 3)
        results[path.stem] = [dict(row) for row in rows]
        with (ROOT/'reports'/f'{path.stem}.csv').open('w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([col[0] for col in cursor.description])
            writer.writerows(tuple(row) for row in rows)
    checks = verify(conn, days, prices, trades, positions, results)
    temp = ROOT/'data/risk_mart.tmp.sqlite'
    with sqlite3.connect(temp) as dest:
        conn.backup(dest)
    temp.replace(ROOT/'data/risk_mart.sqlite')
    final_exp = [r for r in results['02_desk_exposure'] if r['report_date']==days[-1]]
    final_top = [r for r in results['03_top_concentration'] if r['report_date']==days[-1] and r['exposure_rank']==TOP_N]
    metrics = {
        'run_date': dt.datetime.now(dt.timezone.utc).date().isoformat(), 'data_source': 'Yahoo Finance adjusted closes; synthetic trades and positions',
        'dropped_tickers': dropped,
        'seed': SEED, 'sessions': len(days), 'start_date': days[0], 'end_date': days[-1],
        'desks': len(DESKS), 'instruments': len(SYMBOLS), 'tables': 5, 'report_queries': len(queries),
        'table_rows': {'desks': len(DESKS), 'instruments': len(SYMBOLS), 'prices':len(prices), 'trades':len(trades), 'positions':len(positions)},
        'checks_passed': checks, 'position_breaks': len(results['05_position_reconciliation']),
        'total_net_pnl_usd': round(sum(r['net_pnl'] for r in results['01_daily_pnl']),2),
        'final_gross_exposure_usd': round(sum(r['gross_exposure'] for r in final_exp),2),
        'final_net_exposure_usd': round(sum(r['net_exposure'] for r in final_exp),2),
        'top_n': TOP_N, 'final_top_n_gross_weights': {r['desk_id']:round(r['cumulative_weight'],6) for r in final_top},
        'query_runtime_ms': timings, 'total_query_runtime_ms': round(sum(timings.values()),3),
        'build_report_verify_seconds': round(time.perf_counter()-start,6),
    }
    (ROOT/'reports/metrics.json').write_text(json.dumps(metrics, indent=2)+'\n')
    report = '# Daily position report\n\nReal adjusted closes; synthetic trades and positions, USD. Latest session: '+days[-1]+'.\n\n'
    report += '| Desk | Net exposure | Gross exposure | Net P&L | Top concentration |\n|---|---:|---:|---:|---:|\n'
    for exp in final_exp:
        d = exp['desk_id']
        pnl = next(r['net_pnl'] for r in results['01_daily_pnl'] if r['report_date']==days[-1] and r['desk_id']==d)
        report += f"| {d} | {exp['net_exposure']:,.2f} | {exp['gross_exposure']:,.2f} | {pnl:,.2f} | {metrics['final_top_n_gross_weights'][d]:.2%} |\n"
    (ROOT/'reports/daily_report.md').write_text(report)
    notes = '''# SQL Risk Data Mart and Daily Position Reports

## What it is
A reproducible SQLite risk mart using real Yahoo Finance daily adjusted closing prices with fixed-seed synthetic trades and positions. Raw downloads and source URLs with download dates are saved under data/. The runner reads only local files and never accesses the network.

## Scope / role
Solo implementation of generation, relational schema, SQL reporting, Python reporting and independent verification. Instruments are liquid US stocks and ETFs priced in USD, with long and short positions starting from zero inventory and cash.

## Tech / skills
Python standard library, sqlite3, SQL joins, grouped aggregates, CTEs, LAG, ROW_NUMBER and rolling window functions. No packages installed.

## Impact / metrics
The following values are printed verbatim by the executed runner. Runtime is a single local observation, including query fetching, and varies by machine. The full runtime covers generation, loading, reporting, verification and database backup; documentation writing is excluded.

```json
'''+json.dumps(metrics, indent=2)+'''
```

## Sources
Yahoo Finance chart API. Exact URLs, download dates and failures: [data/sources.json](data/sources.json). Original response bodies: data/raw/. Download separately with `python3 download_prices.py`; existing attempts are retained.

## Verification
The runner compares every desk and session with an independent cash-plus-inventory ledger, checks inventory, gross and net exposure, concentration ranks and weights, rolling and cumulative P&L, database integrity and foreign keys. An injected position defect must produce adjacent reconciliation breaks and is rolled back before saving. Checks fail with a nonzero exit status.

## Status
Built and verified by executing `python3 run.py` on '''+metrics['run_date']+'''. Reproduction command: `python3 run.py` from this project directory. Generated artifacts are replaced on each run, and these notes refresh from the measured output.

## Honest limitations
Real prices, synthetic trades and positions. Simulated results demonstrate SQL and accounting correctness, not trading performance. Sessions come from the saved SPY observations; tickers with incomplete or invalid observations are dropped, never filled. Yahoo adjusted closes incorporate corporate-action adjustments and may be revised by the provider. Trades execute near adjusted closes with simulated adverse slippage and fees. Adjusted prices are not historical executable prices; quantities represent adjusted units. P&L is marked inventory plus cash flow, including execution cost and fees, not a realized/unrealized tax-lot split. No separate dividend cash flows or split quantity adjustments, funding, FX, margin, intraday observations or opening inventory. Corporate-action effects are embedded in adjusted marks. Concentration uses absolute market value within each desk; it does not measure factor risk or net across desks. Rolling windows use available sessions during warmup. SQLite timings are small local batch measurements, not production capacity claims. External backlog and gap-analysis trackers are outside the permitted write scope and are unchanged. No resume was edited.
'''
    (ROOT/'Project_Notes.md').write_text(notes)
    conn.close()
    print(json.dumps(metrics, indent=2))


if __name__ == '__main__':
    main()
