"""MR-55 exploratory extras 4 (not preregistered): does V3 (mean-variance NB, P-B params) flatten the by-threshold tail gaps in the tradable band? V0-selected band 0.85<=p_no<0.95."""
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import varlib as V, analyze as A
here = os.path.dirname(os.path.abspath(__file__))
out = {'note': 'exploratory, not preregistered; band selected by V0'}
for stat in A.STATS:
    d, meta = A.load_d1(stat); gid = d['gid'].astype(str); season = d['season'].astype(str); y = d['y'].astype(int)
    z2 = np.load(f'/tmp/mr55/d2_{stat}.npz', allow_pickle=True); d2 = {k: z2[k] for k in z2.files}
    PB = A.pb_params(stat, d, season == '2024-25'); PBL = A.pb_params(stat, d, np.ones(len(y), bool), with_min=False)
    m25 = season == '2025-26'; ids, cid = np.unique(gid[m25], return_inverse=True)
    pb = {k: A.norm_pmf(v) for k, v in V.pmf_variants(stat, d['mu'][m25], d['pmf'][m25].astype(float), PB, d['mm10'][m25].astype(float), d['ms10'][m25].astype(float)).items()}
    ids2, cid2 = np.unique(d2['gid'].astype(str), return_inverse=True)
    pl = {k: A.norm_pmf(v) for k, v in V.pmf_variants(stat, d2['mu'], d2['pmf'].astype(float), PBL).items()}
    out[stat] = {}
    for nm, P, yy, c, G in (('PB_hold2526', pb, y[m25], cid, len(ids)), ('PB_live2627', pl, d2['y'].astype(int), cid2, len(ids2))):
        ev = A.build_events(stat, {'V0': P['V0'], 'V3': P['V3']}, yy, c); band = ((1-ev['V0']) >= .85) & ((1-ev['V0']) < .95)
        cells = {}; wabs = {'V0': 0., 'V3': 0.}; wn = 0
        for X in V.LADDER[stat]:
            mk = band & (ev['X'] == X)
            if mk.sum() < 300: continue
            cc = c[ev['row'][mk]]; cells[int(X)] = {'n': int(mk.sum())}
            for v in ('V0', 'V3'):
                g = A.boot_ratio(cc, G, ev['ge'][mk]-ev[v][mk]); cells[int(X)][v] = dict(gap=g[0], ci=g[1]); wabs[v] += abs(g[0])*mk.sum()
            wn += mk.sum()
        out[stat][nm] = dict(cells=cells, weighted_abs_gap_V0=wabs['V0']/wn, weighted_abs_gap_V3=wabs['V3']/wn, n=int(wn))
json.dump(out, open(os.path.join(here, 'results_extra4.json'), 'w'), indent=1, default=float)
for stat in A.STATS:
    for nm, D in out[stat].items():
        print(stat, nm, 'weighted |tail gap| V0 %.4f V3 %.4f n=%d' % (D['weighted_abs_gap_V0'], D['weighted_abs_gap_V3'], D['n']))
        print('   ', {X: ('V0 %+.3f V3 %+.3f' % (v['V0']['gap'], v['V3']['gap'])) for X, v in D['cells'].items()})
