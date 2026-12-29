#!/usr/bin/env python3
"""Exp 18: all ACTIVE and UPCOMING liquidity incentive programs (public GET, limit=10000, paged; stop if the cursor repeats)."""
import json, os, time, urllib.request
API = 'https://api.elections.kalshi.com/trade-api/v2'
CD = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'exp18_cache')
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'strategy-lab-readonly'}), timeout=120) as r: return json.load(r)
res = {}
for st in ('active', 'upcoming'):
    progs, cur, seen = [], '', set()
    for _ in range(50):
        d = get(f'{API}/incentive_programs?limit=10000&status={st}' + (f'&cursor={cur}' if cur else ''))
        progs += d.get('incentive_programs', []); cur = d.get('next_cursor') or ''
        if not cur or cur in seen or not d.get('incentive_programs'): break
        seen.add(cur)
    ids = {p['id']: p for p in progs}; res[st] = list(ids.values()); print(st, len(progs), 'unique', len(ids), flush=True)
json.dump(dict(fetched_at=time.strftime('%Y-%m-%dT%H:%M:%S%z'), **res), open(os.path.join(CD, 'incentive_programs_active_upcoming.json'), 'w'))
