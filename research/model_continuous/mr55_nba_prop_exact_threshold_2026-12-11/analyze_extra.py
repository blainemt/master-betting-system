"""MR-55 exploratory extras (NOT preregistered; labelled so in the report): exact/tail gap per variant, tradable-band (0.85<=p_no<0.95) calibration, mean bias, Dec 10 leg log loss under variants."""
import os, sys, json, re, pickle, collections
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import varlib as V
import analyze as A
STATS = A.STATS
out = {'note': 'exploratory, not preregistered'}
for stat in STATS:
    d, meta = A.load_d1(stat); gid = d['gid'].astype(str); season = d['season'].astype(str); y = d['y'].astype(int)
    z2 = np.load(f'/tmp/mr55/d2_{stat}.npz', allow_pickle=True); d2 = {k: z2[k] for k in z2.files}
    PB = A.pb_params(stat, d, season == '2024-25'); PBL = A.pb_params(stat, d, np.ones(len(y), bool), with_min=False)
    m25 = season == '2025-26'; ids, cid = np.unique(gid[m25], return_inverse=True)
    pb25 = V.pmf_variants(stat, d['mu'][m25], d['pmf'][m25].astype(float), PB, d['mm10'][m25].astype(float), d['ms10'][m25].astype(float))
    pl = V.pmf_variants(stat, d2['mu'], d2['pmf'].astype(float), PBL)
    ids2, cid2 = np.unique(d2['gid'].astype(str), return_inverse=True)
    S = out[stat] = {}
    for nm, P, yy, c, G in (('PB_hold2526', pb25, y[m25], cid, len(ids)), ('PB_live2627', pl, d2['y'].astype(int), cid2, len(ids2))):
        P = {k: A.norm_pmf(v) for k, v in P.items()}
        ev = A.build_events(stat, P, yy, c)
        p0 = ev['V0']
        masks = {'S2': (1-p0) >= .8, 'S2b_85_95': ((1-p0) >= .85) & ((1-p0) < .95), 'S2c_80_90': ((1-p0) >= .8) & ((1-p0) < .9)}
        S[nm] = {}
        # mean bias (D1/D2 rows)
        mu = (d['mu'][m25] if nm == 'PB_hold2526' else d2['mu'])
        est, ci, _ = A.boot_ratio(c, G, (yy-mu)) if False else (None, None, None)
        rows_c = c; rb = A.boot_ratio(rows_c, G, (yy-mu).astype(float)); rr = A.boot_ratio(rows_c, G, (yy-mu).astype(float)/np.maximum(mu, .05)*0+ (yy-mu))  # same stat; kept simple
        S[nm]['mean_bias_y_minus_mu'] = dict(est=rb[0], ci=rb[1], mean_mu=float(mu.mean()), n=int(len(yy)))
        pmu_pmf = (np.arange(P['V0'].shape[1])[None, :]*P['V0']).sum(1)
        for sn, mk in masks.items():
            cc = c[ev['row'][mk]]; S[nm][sn] = {'n_events': int(mk.sum())}
            if mk.sum() == 0: continue
            for v in [k for k in ('V0', 'V1', 'V2', 'V3', 'V4', 'V6') if k in P]:
                pge = ev[v][mk]; pmfX = None
                # exact mass under variant v at X
                Xs = ev['X'][mk]; rows = ev['row'][mk]
                pmfXv = P[v][rows, Xs]
                tg = A.boot_ratio(cc, G, ev['ge'][mk]-pge); eg = A.boot_ratio(cc, G, ev['eq'][mk]-pmfXv)
                S[nm][sn][v] = dict(tail_gap=tg[0], tail_ci=tg[1], exact_gap=eg[0], exact_ci=eg[1], mean_p_no=float((1-pge).mean()), hit_no=float((1-ev['ge'][mk]).mean()))
                if v != 'V0':
                    S[nm][sn][v]['dLL_vs_V0'] = A.delta_ll(ev, c, G, mk, v)
    # Dec 10 legs log loss under variants (descriptive)
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results_extra.json'), 'w'), indent=1, default=float)
for stat in STATS:
    print('==', stat)
    for nm in ('PB_hold2526', 'PB_live2627'):
        x = out[stat][nm]; print(nm, 'mean bias y-mu %+.4f [%+.4f,%+.4f] mean mu %.3f' % (x['mean_bias_y_minus_mu']['est'], *x['mean_bias_y_minus_mu']['ci'], x['mean_bias_y_minus_mu']['mean_mu']))
        for sn in ('S2', 'S2b_85_95', 'S2c_80_90'):
            for v, r in x[sn].items():
                if v == 'n_events': continue
                print(' ', nm, sn, x[sn]['n_events'], v, 'tail %+.4f [%+.4f,%+.4f] exact %+.4f [%+.4f,%+.4f] p_no %.4f hit_no %.4f' % (r['tail_gap'], *r['tail_ci'], r['exact_gap'], *r['exact_ci'], r['mean_p_no'], r['hit_no']), ('dLL %+.5f [%+.5f,%+.5f]' % (r['dLL_vs_V0']['d'], *r['dLL_vs_V0']['ci'])) if 'dLL_vs_V0' in r else '')
