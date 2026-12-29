#!/usr/bin/env python3
"""Exp 18: per-series public GET /incentive_programs?series_ticker=S&status=all (paged). PUBLIC, UNAUTHENTICATED, READ-ONLY."""
import json, os, time, urllib.request
API = 'https://api.elections.kalshi.com/trade-api/v2'
CD = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'exp18_cache')
SERIES = ['KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT', 'KXNBAPRA', 'KXNHLPTS', 'KXNHLGOAL', 'KXNHLAST',
          'KXNFLRECYDS', 'KXNFLREC', 'KXNFLRSHYDS', 'KXNFLPASSYDS', 'KXNFLTD', 'KXNFLANYTD',
          'KXNBASPREAD', 'KXNBATOTAL', 'KXNHLSPREAD', 'KXNHLTOTAL', 'KXNFLSPREAD', 'KXNFLTOTAL', 'KXNBAGAME', 'KXNHLGAME', 'KXNFLGAME', 'KXMVECROSSCATEGORY']
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'strategy-lab-readonly'}), timeout=60) as r: return json.load(r)
out = {}
for s in SERIES:
    progs, cur = [], ''
    for _ in range(200):
        d = get(f'{API}/incentive_programs?limit=10000&status=all&series_ticker={s}' + (f'&cursor={cur}' if cur else ''))
        progs += d.get('incentive_programs', []); cur = d.get('next_cursor') or ''
        if not cur: break
    out[s] = progs; print(s, len(progs), flush=True); time.sleep(0.2)
json.dump(dict(fetched_at=time.strftime('%Y-%m-%dT%H:%M:%S%z'), by_series=out), open(os.path.join(CD, 'incentive_programs_by_series.json'), 'w'))
