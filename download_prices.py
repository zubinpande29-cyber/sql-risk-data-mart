"""One-time Yahoo download. Existing raw responses are never fetched again."""
import datetime as dt
import json
from pathlib import Path
import time
import subprocess

ROOT = Path(__file__).resolve().parent
TICKERS = 'SPY QQQ IWM DIA TLT GLD AAPL MSFT AMZN GOOGL META NVDA JPM XOM JNJ V PG UNH HD COST'.split()
START = int(dt.datetime(2025, 1, 1, tzinfo=dt.timezone.utc).timestamp())
END = int(dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc).timestamp())


def main():
    raw = ROOT / 'data/raw'
    raw.mkdir(parents=True, exist_ok=True)
    manifest_path = ROOT / 'data/sources.json'
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {'sources': []}
    existing = {s['ticker']: s for s in manifest['sources']}
    for ticker in TICKERS:
        if ticker in existing:
            print(ticker, 'already attempted; retained saved result')
            continue
        url = f'https://query2.finance.yahoo.com/v8/finance/chart/{ticker}?period1={START}&period2={END}&interval=1d'
        entry = {'ticker': ticker, 'url': url, 'download_date': dt.datetime.now(dt.timezone.utc).isoformat()}
        try:
            payload = subprocess.run(['curl', '--fail', '--silent', '--show-error', '--max-time', '30', '--user-agent', 'Mozilla/5.0', url], check=True, capture_output=True).stdout
            path = raw / f'{ticker}.json'
            path.write_bytes(payload)
            data = json.loads(payload)
            if data['chart'].get('error') or not data['chart'].get('result'):
                raise ValueError('Yahoo returned no usable chart')
            entry.update(status='downloaded', raw_file=f'data/raw/{ticker}.json')
            print(ticker, 'saved')
        except Exception as exc:
            entry.update(status='failed', error=str(exc))
            print(ticker, 'FAILED:', exc)
        manifest['sources'].append(entry)
        manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')
        time.sleep(0.4)


if __name__ == '__main__':
    main()
