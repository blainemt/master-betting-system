#!/usr/bin/env python3
"""Combo fill haircut from our REAL Kalshi RFQ receipts (data/real_bets, read-only).
fill_ratio = all-in multiplier we got / posted multiplier (1/product of leg asks). Output haircut_measured.json."""
import json, glob, math, os, collections
HERE = os.path.dirname(os.path.abspath(__file__))
rows = []
for f in sorted(glob.glob('/workspace/master-betting/data/real_bets/kalshi_*receipt*.json')):
    d = json.load(open(f))
    if not isinstance(d, dict) or not d.get('posted_mult') or not d.get('mult_all_in'): continue
    legs = d.get('legs') or []
    g = collections.Counter(l.get('game') for l in legs)
    rows.append({'file': os.path.basename(f), 'n_legs': d.get('n_legs'), 'posted': d['posted_mult'], 'got': d['mult_all_in'],
                 'ratio': d['mult_all_in'] / d['posted_mult'], 'max_legs_per_game': max(g.values()) if g else None, 'games': len(g)})
# OLS log(ratio) ~ a + b*log(posted)
x = [math.log(r['posted']) for r in rows]; y = [math.log(r['ratio']) for r in rows]
n = len(x); mx = sum(x) / n; my = sum(y) / n
b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sum((a - mx) ** 2 for a in x); a0 = my - b * mx
res = [c - (a0 + b * a) for a, c in zip(x, y)]; sd = math.sqrt(sum(e * e for e in res) / (n - 2))
fit = {'n': n, 'log_ratio = a + b*log(posted)': {'a': round(a0, 4), 'b': round(b, 4), 'resid_sd': round(sd, 3)},
       'implied_ratio_at': {str(m): round(math.exp(a0 + b * math.log(m)), 3) for m in (2, 4, 10, 25, 100, 1000)}}
for lo, hi in ((0, 6), (6, 30), (30, 150), (150, 1e9)):
    rr = [r['ratio'] for r in rows if lo <= r['posted'] < hi]
    if rr: fit[f'posted_{lo}_{int(min(hi,1e6))}'] = {'n': len(rr), 'median_ratio': round(sorted(rr)[len(rr) // 2], 3), 'min': round(min(rr), 3), 'max': round(max(rr), 3)}
json.dump({'fit': fit, 'rows': rows}, open(os.path.join(HERE, 'haircut_measured.json'), 'w'), indent=1)
print(json.dumps(fit, indent=1))
for r in rows: print(r['file'][:40], r['n_legs'], round(r['posted'], 1), r['got'], round(r['ratio'], 3), r['max_legs_per_game'], r['games'])
