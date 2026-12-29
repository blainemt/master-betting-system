"""R1 step 4: hourly candles in [start-3h, start] for selected markets via public GET /historical/markets/{t}/candlesticks
(fallback /series/{s}/markets/{t}/candlesticks). Read-only. Appends one JSON line per ticker to cache/candles.jsonl (resumable).
Stores every candle (end_ts, yes_bid close, yes_ask close, volume); the scorer picks the last with end_ts <= start."""
import json, os, time, urllib.request, urllib.error, threading, pandas as pd
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); B = 'https://api.elections.kalshi.com/trade-api/v2'
OUT = os.path.join(H, 'cache', 'candles.jsonl'); lock = threading.Lock()
done = set()
if os.path.exists(OUT):
    for l in open(OUT):
        try: done.add(json.loads(l)['ticker'])
        except Exception: pass
U = pd.read_parquet(os.path.join(H, 'universe.parquet')); U = U[U.need_candle & ~U.ticker.isin(done)]
U['o'] = U.family.map({'ML': 0, 'SPREAD': 1, 'TOTAL': 2}); U = U.sort_values(["o", "date"]); import sys as _s
if len(_s.argv) > 2: U = U.iloc[int(_s.argv[1])::int(_s.argv[2])]
def get(u):
    for i in range(8):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(1.5 * (i + 1))
        except Exception: time.sleep(1.5 * (i + 1))
    return 'ERR'
def one(r):
    q = f'?start_ts={r.start_ts - 3 * 3600}&end_ts={r.start_ts}&period_interval=60'
    d = get(f'{B}/historical/markets/{r.ticker}/candlesticks' + q)
    if d is None or d == 'ERR' or not d.get('candlesticks'):
        d2 = get(f'{B}/series/{r.series}/markets/{r.ticker}/candlesticks' + q)
        if isinstance(d2, dict): d = d2
    if d == 'ERR': return
    cs = [] if not isinstance(d, dict) else [dict(ts=c['end_period_ts'], bid=(c.get('yes_bid') or {}).get('close'), ask=(c.get('yes_ask') or {}).get('close'), vol=c.get('volume')) for c in d.get('candlesticks', [])]
    with lock:
        with open(OUT, 'a') as f: f.write(json.dumps(dict(ticker=r.ticker, c=cs)) + '\n')
    time.sleep(0.25)
print('todo', len(U), flush=True)
with ThreadPoolExecutor(6) as ex: list(ex.map(one, U.itertuples()))
print('done', flush=True)
