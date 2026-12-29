"""MR-55 exploratory extras 6 (not preregistered): low YES floors (REB 2+, AST 2+, PTS 5+) with V0 p>=0.80, no role filter, forward 2026-27 vs 2025-26 (same definition) so the forward check does not need minutes features."""
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import varlib as V, analyze as A
here = os.path.dirname(os.path.abspath(__file__)); LOW = {'rebounds': 2, 'assists': 2, 'points': 5}
out = {'note': 'exploratory, not preregistered; no role filter'}
for stat, X in LOW.items():
    d, meta = A.load_d1(stat); gid = d['gid'].astype(str); season = d['season'].astype(str); y = d['y'].astype(int)
    z2 = np.load(f'/tmp/mr55/d2_{stat}.npz', allow_pickle=True); d2 = {k: z2[k] for k in z2.files}
    PB = A.pb_params(stat, d, season == '2024-25'); PBL = A.pb_params(stat, d, np.ones(len(y), bool), with_min=False)
    m25 = season == '2025-26'; ids, cid = np.unique(gid[m25], return_inverse=True)
    pb = {k: A.norm_pmf(v) for k, v in V.pmf_variants(stat, d['mu'][m25], d['pmf'][m25].astype(float), PB, d['mm10'][m25].astype(float), d['ms10'][m25].astype(float)).items()}
    ids2, cid2 = np.unique(d2['gid'].astype(str), return_inverse=True)
    pl = {k: A.norm_pmf(v) for k, v in V.pmf_variants(stat, d2['mu'], d2['pmf'].astype(float), PBL).items()}
    out[stat] = {}
    for nm, P, yy, c, G in (('PB_hold2526', pb, y[m25], cid, len(ids)), ('PB_live2627', pl, d2['y'].astype(int), cid2, len(ids2))):
        pm = {k: v for k, v in P.items() if k in ('V0', 'V3', 'V4')}
        ge = {k: v[:, X:].sum(1) for k, v in pm.items()}; ok = ge['V0'] >= .8; o = (yy >= X).astype(float)
        cc = c[ok]; g = A.boot_ratio(cc, G, (o-ge['V0'])[ok])
        r = dict(n=int(ok.sum()), hit=float(o[ok].mean()), model=float(ge['V0'][ok].mean()), gap=g[0], ci=g[1])
        for v in ('V3', 'V4'):
            dd = A.ll(ge['V0'][ok], o[ok]) - A.ll(ge[v][ok], o[ok]); e = A.boot_ratio(cc, G, dd); r[v] = dict(d=e[0], ci=e[1])
        out[stat][nm] = r
json.dump(out, open(os.path.join(here, 'results_extra6.json'), 'w'), indent=1, default=float)
for st, D in out.items():
    if st == 'note': continue
    for nm, r in D.items(): print(st, nm, r['n'], 'hit %.4f model %.4f gap %+.4f [%+.4f,%+.4f]' % (r['hit'], r['model'], r['gap'], *r['ci']), 'V3 %+.5f [%+.5f,%+.5f]' % (r['V3']['d'], *r['V3']['ci']), 'V4 %+.5f [%+.5f,%+.5f]' % (r['V4']['d'], *r['V4']['ci']))
