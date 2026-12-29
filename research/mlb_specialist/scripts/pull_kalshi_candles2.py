#!/usr/bin/env python3
"""Broad hourly Kalshi candles for settled MLB markets -> compact parquet (one file per flush).
Archived markets (settled before Kalshi's historical cutoff) only serve per-ticker /historical/markets/{t}/candlesticks,
so this is one request per market, paced. Priority: markets with volume >= 100, random order (seed 11), optional cap.
Keeps OHLC of yes_bid, yes_ask and trade price per hour (needed for maker fill simulation).
Usage: [MAXN=15000] [SHARD=i/n] [SLEEP=1.0] pull_kalshi_candles2.py SERIES
Output: data/kalshi/candles2/<SERIES>/part_<shard>_<k>.parquet. Resumable (skips tickers already written)."""
import sys, os, glob, time, shutil, requests, pandas as pd
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); K = os.path.join(ROOT, 'data', 'kalshi')
s = sys.argv[1]; MAXN = int(os.environ.get('MAXN', 10**9)); SL = float(os.environ.get('SLEEP', 1.0))
si, sn = map(int, os.environ.get('SHARD', '0/1').split('/'))
O = f'{K}/candles2/{s}'; os.makedirs(O, exist_ok=True)
S = requests.Session(); S.headers['User-Agent'] = 'research; mlb_specialist'
def get(u):
    for i in range(6):
        try:
            r = S.get(u, timeout=30)
            if r.status_code == 200: return r.json()
            if r.status_code == 404: return {}
            time.sleep(10 * (i + 1) if r.status_code == 429 else 3 * (i + 1))
        except requests.RequestException: time.sleep(5 * (i + 1))
    return None
def f(x): return None if x is None else float(x)
m = pd.read_parquet(f'{K}/{s}_settled.parquet', columns=['ticker', 'close_time', 'result', 'volume_fp']); m = m[m.result.isin(['yes', 'no'])]
m = m[pd.to_numeric(m.volume_fp, errors='coerce').fillna(0) >= 100].sample(frac=1, random_state=11).head(MAXN)
m = m.iloc[si::sn][['ticker', 'close_time']].reset_index(drop=True); import gc; gc.collect()
done = set()
for p in glob.glob(f'{O}/*.parquet'): done |= set(pd.read_parquet(p, columns=['ticker']).ticker.unique())
rows, nt, k = [], 0, len(glob.glob(f'{O}/part_{si}_*.parquet'))
def flush():
    global rows, k
    if rows: pd.DataFrame(rows).to_parquet(f'{O}/part_{si}_{k:04d}.parquet', compression='zstd', index=False); k += 1; rows = []
for r in m.itertuples():
    if r.ticker in done: continue
    while shutil.disk_usage(K).free < float(os.environ.get('MIN_FREE_GB', 2)) * 1e9: print('disk low; sleeping 180 s', flush=True); time.sleep(180)   # writes are ~50 KB per flush, so a 2 GB floor is enough
    ct = int(pd.Timestamp(r.close_time).timestamp())
    j = get(f'https://api.elections.kalshi.com/trade-api/v2/historical/markets/{r.ticker}/candlesticks?start_ts={ct-36*3600}&end_ts={ct}&period_interval=60')
    if j is None: continue
    cs = j.get('candlesticks', [])
    if not cs: rows.append(dict(ticker=r.ticker, ts=None))
    for x in cs:
        b, a, p = x.get('yes_bid') or {}, x.get('yes_ask') or {}, x.get('price') or {}
        rows.append(dict(ticker=r.ticker, ts=int(x['end_period_ts']), bid=f(b.get('close')), bid_lo=f(b.get('low')), bid_hi=f(b.get('high')),
                         ask=f(a.get('close')), ask_lo=f(a.get('low')), ask_hi=f(a.get('high')), px=f(p.get('close')), px_lo=f(p.get('low')), px_hi=f(p.get('high')), vol=f(x.get('volume'))))
    nt += 1
    if nt % 200 == 0: flush(); print(s, si, nt, len(m), flush=True)
    time.sleep(SL)
flush(); print(s, si, 'DONE', nt, flush=True)
