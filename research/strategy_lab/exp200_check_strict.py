"""Exp 200 sanity check (post-run, disclosed in ADDENDUM_1): are p_last and p_strict identical on NBA legs, and which issuance does strict pick? Read-only."""
import sys, os, json, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, '/workspace/master-betting')
import numpy as np, pandas as pd, exp195_lib as L
from models.v2 import runtime as R
S = L.load_settled(); df = L.load_legs(); df = df[(df.sport == 'NBA') & (df.mtype == 'PROP') & df.gdate.isin(['2026-12-04', '2026-12-05', '2026-12-06'])]
df = df[df.ticker.map(lambda t: S[t]['result'] in ('yes', 'no'))]
MK = L.MK; n = 0; diff = 0; same_file = collections.Counter(); out = collections.Counter(); maxd = 0
for r in df.itertuples():
    pv, why, fn = L.p_model(r, strict=True)
    if pv is None: continue
    name = str(r.title).rsplit(':', 1)[0].strip()
    res = R.probabilities('nba', r.gdate, name, MK[r.series], float(r.strike))
    if not res or res.get('rejected') or res.get('over') is None: out['no_runtime_p'] += 1; continue
    pl = res['over'] if r.side == 'yes' else 1 - res['over']; n += 1; d = abs(pl - pv); maxd = max(maxd, d); diff += d > 1e-9; same_file[(r.gdate, fn)] += 1
iss = {gd: [(i[1], i[0].isoformat()) for i in L.issuances(gd)] for gd in ('2026-12-04', '2026-12-05', '2026-12-06')}
print(json.dumps(dict(n_both=n, n_p_differs=int(diff), max_abs_diff=round(maxd, 6), strict_issuance_used={f'{k[0]}|{k[1]}': v for k, v in same_file.items()}, runtime_missing=dict(out), issuances_per_date=iss), indent=1, default=str))
