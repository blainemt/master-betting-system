#!/usr/bin/env python3
"""Round 060: list settled markets for extra NBA prop series (public GET, read-only)."""
import json, sys, time, urllib.request
from pathlib import Path
H=Path(__file__).resolve().parent
K='https://api.elections.kalshi.com/trade-api/v2'
def J(u):
    for i in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=60))
        except Exception as e: time.sleep(3+3*i)
    raise RuntimeError(u)
for s in sys.argv[1:]:
    out=[]; cur=''
    while True:
        d=J(K+f'/markets?series_ticker={s}&status=settled&limit=1000'+(f'&cursor={cur}' if cur else ''))
        out+=d.get('markets',[]); cur=d.get('cursor')
        if not cur or not d.get('markets'): break
        time.sleep(0.2)
    json.dump(out,open(H/f'{s}_settled.json','w'))
    print(s,len(out),flush=True)
