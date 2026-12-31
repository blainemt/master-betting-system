#!/usr/bin/env python3
"""GB-221: fetch public Kalshi settlement results (read-only GET) for pool + ledger leg markets."""
import json, glob, time, urllib.request, urllib.parse
from pathlib import Path
OUT = Path('/workspace/master-betting/research/accel')
cache_p = OUT/'market_results.json'
cache = json.load(open(cache_p)) if cache_p.exists() else {}
L = json.load(open(OUT/'legs.json'))
mk = set(l['market_ticker'] for l in L if l['market_ticker'] and l['slate'] and l['slate'] >= '2026-12-15')
for f in glob.glob('/workspace/master-betting/data/prewarm_pool/pool_*.json'):
    d = json.load(open(f))
    for l in d.get('legs', []):
        mk.add(l.get('market_ticker') or l.get('ticker'))
    for k, v in (d.get('dropped_detail') or {}).items():
        for l in v:
            if isinstance(l, dict) and l.get('ticker'): mk.add(l['ticker'])
mk.discard(None)
todo = sorted(m for m in mk if m not in cache)
print('markets', len(mk), 'todo', len(todo), flush=True)
B = 100
for i in range(0, len(todo), B):
    chunk = todo[i:i+B]
    url = 'https://api.elections.kalshi.com/trade-api/v2/markets?' + urllib.parse.urlencode({'tickers': ','.join(chunk), 'limit': 1000})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=40) as r:
                d = json.load(r)
            break
        except Exception as e:
            time.sleep(2 + 3*attempt); d = None
    if d is None:
        print('failed chunk', i); continue
    for m in d.get('markets', []):
        cache[m['ticker']] = dict(status=m.get('status'), result=m.get('result'), expiration_value=m.get('expiration_value'))
    if (i//B) % 10 == 0:
        json.dump(cache, open(cache_p, 'w')); print(i, len(cache), flush=True)
    time.sleep(0.15)
json.dump(cache, open(cache_p, 'w'))
print('done', len(cache))
