"""POST-HOC (labelled, not in PREREG pass rule): what is the mid bucket made of? Re-uses score.py pipeline objects."""
import json, re, sys
src = open('/workspace/master-betting/research/model_continuous/bk_fc_disagreement_2026-12-04/score.py').read()
src = src[:src.index("RES = dict(prereg=")]
ns = {'__name__': 'ph'}; exec(compile(src, 'score_prefix', 'exec'), ns)
import numpy as np, pandas as pd
X, out = ns['pipeline']('points'); cell = ns['cell']; te = X[X.split == 'test']
P = te[te.A >= .80]; Ps = te[te.LIVE_shipped >= .80]
res = {}
res['median_d_pp_by_main_bucket_pool'] = {k: round(float(g.d.median() * 100), 2) for k, g in P.groupby('mb')}
res['median_d_raw_pp_by_main_bucket_pool'] = {k: round(float(g.d_raw.median() * 100), 2) for k, g in P.groupby('mb')}
res['exp191_shipped_mid_by_main_bucket'] = {k: dict(n=int(len(g))) for k, g in Ps[Ps.db_ship == 'mid'].groupby('mb')}
res['exp191_shipped_pool_by_main_bucket'] = {k: dict(n=int(len(g)), gap_pp=cell(g, 'LIVE_shipped')['gap_pp'], CI=cell(g, 'LIVE_shipped')['CI95']) for k, g in Ps.groupby('mb')}
res['exp191_shipped_mid_gap_by_main_bucket'] = {k: cell(g, 'LIVE_shipped') for k, g in Ps[Ps.db_ship == 'mid'].groupby('mb') if len(g) >= 30}
res['exp191_shipped_dge3_gap_by_main_bucket'] = {k: cell(g, 'LIVE_shipped') for k, g in Ps[Ps.db_ship == 'd>=+3'].groupby('mb') if len(g) >= 30}
res['clean_rawd_mid_by_main_bucket'] = {k: int(len(g)) for k, g in P[P.db_raw == 'mid'].groupby('mb')}
# within pts_lt10 only: A, B, C1 by d_fixed bucket
L = P[P.mb == 'pts_lt10']
res['pts_lt10_only_by_dfixed_bucket'] = {b: dict(A=cell(L[L.db == b], 'pA'), B=cell(L[L.db == b], 'pB'), C1=cell(L[L.db == b], 'pC1')) for b in ('d<=-3', 'mid', 'd>=+3')}
res['pts_lt10_G_B_to_C1'] = ns['gain'](L, 'pB', 'pC1')
json.dump(res, open('/workspace/master-betting/research/model_continuous/bk_fc_disagreement_2026-12-04/results_posthoc_composition.json', 'w'), indent=1, default=str)
print(json.dumps({k: res[k] for k in ('median_d_pp_by_main_bucket_pool', 'median_d_raw_pp_by_main_bucket_pool', 'exp191_shipped_mid_by_main_bucket', 'exp191_shipped_pool_by_main_bucket', 'clean_rawd_mid_by_main_bucket')}))
for k in ('exp191_shipped_mid_gap_by_main_bucket', 'exp191_shipped_dge3_gap_by_main_bucket'): print(k, {a: (v['n'], v['gap_pp'], v['CI95']) for a, v in res[k].items()})
for b, v in res['pts_lt10_only_by_dfixed_bucket'].items(): print('lt10', b, {a: (x['n'], x.get('gap_pp'), x.get('CI95')) for a, x in v.items()})
print('G', res['pts_lt10_G_B_to_C1'])
