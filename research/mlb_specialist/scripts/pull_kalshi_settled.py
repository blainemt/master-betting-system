#!/usr/bin/env python3
"""List settled Kalshi MLB markets (metadata + result only, public API) for given series -> data/kalshi/<series>.parquet.
Pregame prices need candlesticks per market (next step). Usage: pull_kalshi_settled.py KXMLBKS KXMLBOUTS"""
import sys, os, time, requests, pandas as pd
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); D = os.path.join(ROOT, 'data', 'kalshi'); os.makedirs(D, exist_ok=True)
B = 'https://api.elections.kalshi.com/trade-api/v2/markets'
KEEP = ['ticker', 'event_ticker', 'title', 'subtitle', 'yes_sub_title', 'open_time', 'close_time', 'expiration_time', 'status', 'result', 'last_price', 'previous_price', 'volume', 'open_interest', 'floor_strike', 'cap_strike', 'strike_type', 'custom_strike', 'rules_primary']
def pull(s, url, extra):
    rows, cur = [], None
    while True:
        try: r = requests.get(url, params=dict(series_ticker=s, **extra, limit=1000, **({'cursor': cur} if cur else {})), timeout=60)
        except requests.RequestException: time.sleep(10); continue
        if r.status_code == 429: time.sleep(5); continue
        j = r.json(); ms = j.get('markets', [])
        rows += [{k: (str(m.get(k)) if isinstance(m.get(k), dict) else m.get(k)) for k in KEEP} for m in ms]
        cur = j.get('cursor')
        if not cur or not ms: break
        time.sleep(1.0)
    return rows
KEEP += ['floor_strike', 'expiration_value', 'last_price_dollars', 'previous_price_dollars', 'volume_fp', 'volume']
for s in sys.argv[1:]:
    if os.path.exists(f'{D}/{s}_settled.parquet'): print(s, 'exists'); continue
    rows = pull(s, B, {'status': 'settled'}) + pull(s, B.replace('/markets', '/historical/markets'), {})
    df = pd.DataFrame(rows).drop_duplicates('ticker'); df.to_parquet(f'{D}/{s}_settled.parquet', compression='zstd', index=False)
    print(s, len(df), df.close_time.min() if len(df) else None, df.close_time.max() if len(df) else None, flush=True)
