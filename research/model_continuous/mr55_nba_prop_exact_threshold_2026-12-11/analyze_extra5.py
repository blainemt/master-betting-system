"""MR-55 exploratory extras 5 (not preregistered): pooled 3PT X in {3,4} (and 2-4) NO legs in the tradable band 0.85<=p_no<0.95 by V0; V0 and V3 (P-B params) gaps."""
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import varlib as V, analyze as A
here = os.path.dirname(os.path.abspath(__file__)); stat = 'threes'
d, meta = A.load_d1(stat); gid = d['gid'].astype(str); season = d['season'].astype(str); y = d['y'].astype(int)
z2 = np.load(f'/tmp/mr55/d2_{stat}.npz', allow_pickle=True); d2 = {k: z2[k] for k in z2.files}
PB = A.pb_params(stat, d, season == '2024-25'); PBL = A.pb_params(stat, d, np.ones(len(y), bool), with_min=False)
sets = {}
m24 = season == '2024-25'; m25 = season == '2025-26'
ids, cid = np.unique(gid[m24], return_inverse=True); sets['cv2425'] = (A.norm_pmf(d['pmf'][m24].astype(float)), None, y[m24], cid, len(ids))
ids, cid = np.unique(gid[m25], return_inverse=True)
pb = V.pmf_variants(stat, d['mu'][m25], d['pmf'][m25].astype(float), PB, d['mm10'][m25].astype(float), d['ms10'][m25].astype(float))
sets['hold2526'] = (A.norm_pmf(d['pmf'][m25].astype(float)), A.norm_pmf(pb['V3']), y[m25], cid, len(ids))
ids2, cid2 = np.unique(d2['gid'].astype(str), return_inverse=True)
pl = V.pmf_variants(stat, d2['mu'], d2['pmf'].astype(float), PBL)
sets['live2627'] = (A.norm_pmf(d2['pmf'].astype(float)), A.norm_pmf(pl['V3']), d2['y'].astype(int), cid2, len(ids2))
out = {'note': 'exploratory, not preregistered'}
for nm, (P0, P3, yy, c, G) in sets.items():
    pm = {'V0': P0}
    if P3 is not None: pm['V3'] = P3
    ev = A.build_events(stat, pm, yy, c); band = ((1-ev['V0']) >= .85) & ((1-ev['V0']) < .95)
    out[nm] = {}
    for lab, Xs in (('X34', (3, 4)), ('X234', (2, 3, 4)), ('X56', (5, 6))):
        mk = band & np.isin(ev['X'], Xs); cc = c[ev['row'][mk]]
        g = A.boot_ratio(cc, G, ev['ge'][mk]-ev['V0'][mk]); e = A.boot_ratio(cc, G, ev['eq'][mk]-ev['pmfX'][mk])
        out[nm][lab] = dict(n=int(mk.sum()), miss_obs=float(ev['ge'][mk].mean()), miss_model=float(ev['V0'][mk].mean()), tail_gap=g[0], tail_ci=g[1], exact_gap=e[0], exact_ci=e[1])
        if 'V3' in ev:
            g3 = A.boot_ratio(cc, G, ev['ge'][mk]-ev['V3'][mk]); out[nm][lab]['V3_tail_gap'] = g3[0]; out[nm][lab]['V3_tail_ci'] = g3[1]
json.dump(out, open(os.path.join(here, 'results_extra5.json'), 'w'), indent=1, default=float)
for nm, D in out.items():
    if nm == 'note': continue
    for lab, r in D.items(): print(nm, lab, r['n'], 'miss obs %.4f mod %.4f tail gap %+.4f [%+.4f,%+.4f] exact gap %+.4f [%+.4f,%+.4f]' % (r['miss_obs'], r['miss_model'], r['tail_gap'], *r['tail_ci'], r['exact_gap'], *r['exact_ci']), ('V3 tail %+.4f [%+.4f,%+.4f]' % (r['V3_tail_gap'], *r['V3_tail_ci'])) if 'V3_tail_gap' in r else '')
