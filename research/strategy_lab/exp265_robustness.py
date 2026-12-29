#!/usr/bin/env python3
"""Exp 265 post-hoc robustness (descriptive, NOT in the locked spec; counted in m): slope with r winsorized at p5/p95, slope for |S_fit|<15, slope excluding events with any margin/Kalshi disagreement. -> exp265_robustness.json"""
import os, sys, json
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp265_cbb_ml_resid as E
evs, legs, c, ag = E.rows(dmax='2026-12-09'); bad = {x['event'] for x in legs if x.get('margin_fav') is None}
dis = set()
for x in legs:
    e = next(v for v in evs if v['code'] == x['event'])
    if e.get('margin_fav') is not None and (e['margin_fav'] > x['X']) != (x['y'] == 1): dis.add(x['event'])
rs = np.array([e['r'] for e in evs]); lo, hi = np.percentile(rs, [5, 95])
W = [dict(e, r=float(np.clip(e['r'], lo, hi))) for e in evs]
out = dict(winsorized_p5_p95=E.slope(W), S_lt_15=E.slope([e for e in evs if e['S'] < 15]), excl_disagree_events=E.slope([e for e in evs if e['code'] not in dis]), n_disagree_events=len(dis), cells=E.Bt.Reg.n)
json.dump(out, open(os.path.join(H, 'exp265_robustness.json'), 'w'), indent=1, default=float); print(json.dumps(out, indent=1, default=float))
