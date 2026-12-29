"""MR-55 exploratory extras 3 (not preregistered): V0 gaps by threshold X inside the tradable band 0.85 <= p_no < 0.95 (and by stat), 3 datasets."""
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import varlib as V, analyze as A
here = os.path.dirname(os.path.abspath(__file__))
out = {'note': 'exploratory, not preregistered; V0 only; band 0.85<=p_no<0.95 by V0'}
for stat in A.STATS:
    d, meta = A.load_d1(stat); gid = d['gid'].astype(str); season = d['season'].astype(str); y = d['y'].astype(int)
    z2 = np.load(f'/tmp/mr55/d2_{stat}.npz', allow_pickle=True); d2 = {k: z2[k] for k in z2.files}
    sets = {}
    for nm, m in (('cv2425', season == '2024-25'), ('hold2526', season == '2025-26')):
        ids, cid = np.unique(gid[m], return_inverse=True); sets[nm] = (A.norm_pmf(d['pmf'][m].astype(float)), y[m], cid, len(ids))
    ids2, cid2 = np.unique(d2['gid'].astype(str), return_inverse=True); sets['live2627'] = (A.norm_pmf(d2['pmf'].astype(float)), d2['y'].astype(int), cid2, len(ids2))
    out[stat] = {}
    for nm, (P, yy, c, G) in sets.items():
        ev = A.build_events(stat, {'V0': P}, yy, c); p0 = ev['V0']; band = ((1-p0) >= .85) & ((1-p0) < .95)
        out[stat][nm] = {'ALL': A.gaps(ev, c, G, band)}
        for X in V.LADDER[stat]:
            mk = band & (ev['X'] == X)
            if mk.sum() >= 300: out[stat][nm][int(X)] = A.gaps(ev, c, G, mk)
json.dump(out, open(os.path.join(here, 'results_extra3.json'), 'w'), indent=1, default=float)
for stat in A.STATS:
    for nm, D in out[stat].items():
        for k, g in D.items():
            if 'tail' not in g: continue
            t, e = g['tail'], g['exact']
            print(stat, nm, k, g['n_events'], 'miss obs %.4f mod %.4f gap %+.4f [%+.4f,%+.4f] | exact obs %.4f mod %.4f gap %+.4f [%+.4f,%+.4f]' % (t['obs'], t['model'], t['gap'], *t['ci'], e['obs'], e['model'], e['gap'], *e['ci']))
