#!/usr/bin/env python3
"""Strategy Lab cycle 3 (Nov 28 2026 ~10:20 PM PT). PAPER ONLY. Supplementary grade of c2_forward_grades_<date>.json
for parlays left 'pending' only because a leg settled SCALAR (DNP/inactive). Prereg says scalar legs are reported
separately; this does NOT change the preregistered grade. It applies Kalshi's documented combo rule (SCH-P15): combo pays
the PRODUCT of leg settlement values. Leg value: yes/no -> 1/0 for our side; scalar -> settlement_value_dollars (YES side)
or 1 - that (NO side), from a public unauthenticated GET. P&L per $1: product/cost - 1.
Output: c3_forward_grades_scalar_<date>.json"""
import json, os, sys, urllib.request
H = os.path.dirname(os.path.abspath(__file__))
DATE = sys.argv[1] if len(sys.argv) > 1 else '2026-11-28'
g = json.load(open(f'{H}/c2_forward_grades_{DATE}.json')); f = json.load(open(f'{H}/c1_forward_paper_{DATE}.json'))
sv = {}
def val(t, s):
    r = g['legs'][f'{t}|{s}']['result']
    if r in ('yes', 'no'): return float(r == s)
    if t not in sv:
        m = json.load(urllib.request.urlopen(urllib.request.Request(f'https://api.elections.kalshi.com/trade-api/v2/markets/{t}', headers={'User-Agent': 'strategy-lab-readonly'}), timeout=15))['market']
        sv[t] = (m.get('result'), m.get('settlement_value_dollars'), m.get('expiration_value'))
    if sv[t][0] != 'scalar' or sv[t][1] is None: return None
    y = float(sv[t][1]); return y if s == 'yes' else 1 - y
out = dict(paper_only=True, date=DATE, rule='product of leg settlement values (Kalshi combo rule); supplementary, not prereg', arms={})
for arm, v in f['arms'].items():
    for k, ps in v.items():
        rows = []
        for p in ps:
            vals = [val(l['ticker'], l['side']) for l in p['legs']]
            if any(x is None for x in vals): rows.append(dict(status='pending', pnl=None)); continue
            prod = 1.0
            for x in vals: prod *= x
            rows.append(dict(status='win' if prod == 1 else 'loss' if prod == 0 else 'partial', payout=round(prod, 4), cost=p['cost'], pnl=round(prod / p['cost'] - 1, 4),
                             legs=[(l['ticker'], l['side'], round(x, 4)) for l, x in zip(p['legs'], vals)] if 0 < prod < 1 else None))
        done = [r for r in rows if r['pnl'] is not None]
        out['arms'][f'{arm}|{k}'] = dict(n=len(rows), settled=len(done), full_wins=sum(r['status'] == 'win' for r in done), partial=sum(r['status'] == 'partial' for r in done),
                                         pnl=round(sum(r['pnl'] for r in done), 4), roi=round(sum(r['pnl'] for r in done) / len(done), 4) if done else None, parlays=rows)
out['scalar_legs'] = {t: dict(result=a, yes_settle=b, expiration_value=c) for t, (a, b, c) in sv.items()}
json.dump(out, open(f'{H}/c3_forward_grades_scalar_{DATE}.json', 'w'), indent=1)
for k, v in out['arms'].items():
    print(k, {x: y for x, y in v.items() if x != 'parlays'}); [print('   ', r) for r in v['parlays'] if r['status'] == 'partial']
print(out['scalar_legs'])
