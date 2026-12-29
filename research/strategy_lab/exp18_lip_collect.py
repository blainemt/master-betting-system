#!/usr/bin/env python3
"""Strategy Lab Exp 18 (IDEA-40) data pull. PUBLIC UNAUTHENTICATED GETs ONLY; no orders, no auth.
GET /incentive_programs (status=all and status=active, paged by cursor) -> exp18_cache/incentive_programs_<status>.json.
Then, for our paper-trial series, public /markets/<ticker>/orderbook depth on a sample is pulled by exp18_lip.py."""
import json, os, time, urllib.request
API = 'https://api.elections.kalshi.com/trade-api/v2'
CD = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'exp18_cache'); os.makedirs(CD, exist_ok=True)
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'strategy-lab-readonly'}), timeout=30) as r: return json.load(r)
for st in ('active', 'all'):
    out, cur = [], ''
    for i in range(500):
        d = get(f'{API}/incentive_programs?limit=1000&status={st}' + (f'&cursor={cur}' if cur else ''))
        out += d.get('incentive_programs', []); cur = d.get('next_cursor') or d.get('cursor') or ''
        if not cur: break
        time.sleep(0.2)
    json.dump(dict(fetched_at=time.strftime('%Y-%m-%dT%H:%M:%S%z'), status=st, n=len(out), programs=out), open(os.path.join(CD, f'incentive_programs_{st}.json'), 'w'))
    print(st, len(out), i)
