#!/usr/bin/env python3
"""Read-only status check of recorded MIN-CHI candidate markets."""
import collections
import datetime as dt
import gzip
import json
from pathlib import Path
import requests

with gzip.open('data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29/candidates.json.gz', 'rt') as f:
    data = json.load(f)
tickers = sorted({r['ticker'] for r in data['candidates_included'] if r.get('event_id') == '401892823'})
response = requests.get('https://api.elections.kalshi.com/trade-api/v2/markets', params={'tickers': ','.join(tickers), 'limit': 1000}, timeout=20)
response.raise_for_status()
markets = response.json()['markets']
summary = {'checked_at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'requested': len(tickers), 'returned': len(markets), 'status_result_counts': [{'status': status, 'result': result, 'count': count} for (status, result), count in sorted(collections.Counter((m.get('status'), m.get('result') or '') for m in markets).items())]}
Path('research/model_continuous/round_48/nhl_market_status.json').write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps(summary, indent=2))
