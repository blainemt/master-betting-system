#!/usr/bin/env python3
"""Post-hoc diagnostics for IDEA-263 (not in PREREG; descriptive only)."""
import json, sys, collections
import numpy as np
sys.path.insert(0, '.')
from closure import build_tracker, slope, B
T = build_tracker('research/forward_tracker/log.jsonl')
out = {}
def boot_slope(rows, xk, seed=20261203):
    rng = np.random.default_rng(seed)
    g = collections.defaultdict(list)
    for r in rows: g[r['game']].append(r)
    gk = list(g); bs = []
    pt = slope([r[xk] for r in rows], [r['m1'] - r['m0'] for r in rows])
    for _ in range(B):
        rr = [x for j in rng.choice(len(gk), len(gk)) for x in g[gk[j]]]
        b = slope([r[xk] for r in rr], [r['m1'] - r['m0'] for r in rr])
        if b is not None: bs.append(b)
    return (None if pt is None else round(pt, 4)), [round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)]
for sp in ['nba', 'ncaab', 'nhl']:
    R = [r for r in T if r['sport'] == sp and abs(r['cal'] - r['m0']) >= 0.05]
    spr = np.array([r['spr0'] for r in R])
    d = dict(n=len(R), games=len({r['game'] for r in R}),
             first_spread_q=[round(float(np.percentile(spr, q)), 3) for q in (10, 25, 50, 75, 90)],
             share_first_spread_gt10c=round(float((spr > 0.10).mean()), 3))
    for nm, sub in [('wide_gt10c', [r for r in R if r['spr0'] > 0.10 or r['spr1'] > 0.10]),
                    ('clean_le10c', [r for r in R if r['spr0'] <= 0.10 and r['spr1'] <= 0.10])]:
        if len(sub) < 20: d[nm] = dict(n=len(sub)); continue
        for r in sub: r['gap'] = r['cal'] - r['m0']
        c, cci = boot_slope(sub, 'gap')
        # placebo const
        mm = np.mean([r['m0'] for r in sub])
        for r in sub: r['pl'] = mm - r['m0']
        p, pci = boot_slope(sub, 'pl')
        d[nm] = dict(n=len(sub), games=len({r['game'] for r in sub}), closure=c, ci95=cci, P1=p, P1_ci95=pci,
                     mean_drift=round(float(np.mean([r['m1'] - r['m0'] for r in sub])), 4),
                     mean_abs_drift=round(float(np.mean([abs(r['m1'] - r['m0']) for r in sub])), 4))
    out[sp] = d
print(json.dumps(out, indent=1))
json.dump(out, open(__file__.rsplit('/',1)[0] + '/diag_spread.json', 'w'), indent=1)
