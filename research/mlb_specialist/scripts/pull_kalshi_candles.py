#!/usr/bin/env python3
"""Hourly Kalshi candlesticks (yes bid/ask/last) for settled MLB markets, last 36 h before close. Resumable, shuffled order
so a partial pull is a random sample. Usage: [MAXN=2500] pull_kalshi_candles.py KXMLBKS [KXMLBOUTS ...]  -> data/kalshi/candles_<series>.jsonl"""
import sys, os, json, time, requests, pandas as pd
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); D = os.path.join(ROOT, 'data', 'kalshi')
S = requests.Session()
def get(u):
    for i in range(5):
        try:
            r = S.get(u, timeout=30)
            if r.status_code == 200: return r.json()
            if r.status_code == 404: return {}
            time.sleep(3 * (i + 1))
        except requests.RequestException: time.sleep(5 * (i + 1))
    return None
for s in sys.argv[1:]:
    m = pd.read_parquet(f'{D}/{s}_settled.parquet').sample(frac=1, random_state=11)
    m = m[m.result.isin(['yes', 'no'])].head(int(os.environ.get('MAXN', 10**9)))  # optional random-sample cap
    out = f'{D}/candles_{s}.jsonl'; done = set()
    if os.path.exists(out):
        for ln in open(out):
            try: done.add(json.loads(ln)['t'])
            except ValueError: pass
    with open(out, 'a') as fh:
        for n, r in enumerate(m.itertuples(), 1):
            if r.ticker in done: continue
            ct = int(pd.Timestamp(r.close_time).timestamp())
            j = get(f'https://api.elections.kalshi.com/trade-api/v2/historical/markets/{r.ticker}/candlesticks?start_ts={ct-36*3600}&end_ts={ct}&period_interval=60')
            if j is None: continue
            c = [dict(ts=x['end_period_ts'], bid=x['yes_bid']['close'], ask=x['yes_ask']['close'], last=x['price']['close'], vol=x['volume']) for x in j.get('candlesticks', [])]
            fh.write(json.dumps({'t': r.ticker, 'c': c}) + '\n')
            if n % 500 == 0: fh.flush(); print(s, n, len(m), flush=True)
            time.sleep(0.6)
    print(s, 'DONE', flush=True)
