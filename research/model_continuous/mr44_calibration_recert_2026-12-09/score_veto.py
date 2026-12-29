"""MR-44 MKT-VETO-1 score on MR-42 pooled graded legs (in-sample w.r.t. data already seen in MR-42; thresholds fixed in PREREG)."""
import sys, json, pathlib, numpy as np, pandas as pd
H = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(H.parent/'mr42_withinband_auc_2026-12-09'))
import os; os.chdir(H.parent/'mr42_withinband_auc_2026-12-09')
from mr42_lib import pooled, elig, boot_W, SEED, B
P, T, PO = pooled(); d = elig(PO)
codes, uniq = pd.factorize(d.game); ng = len(uniq)
y = d.y.values.astype(float); a = d.ask.values; m = d.model_p.values; ret = d.ret.values
def wmean(x, w, mask): ww = w[codes][mask]; return float((ww*x[mask]).sum()/ww.sum()) if ww.sum() > 0 else np.nan
def stats(w, sub):
    o = {}
    o['hit_minus_ask'] = wmean(y-a, w, sub); o['ret'] = wmean(ret, w, sub)
    o['brier_ask'] = wmean((y-a)**2, w, sub); o['brier_model'] = wmean((y-m)**2, w, sub); o['brier_model_minus_ask'] = o['brier_model']-o['brier_ask']
    for k, th in (('V3', .03), ('V5', .05)):
        v = sub & (m < a-th); kpt = sub & ~(m < a-th)
        o[k+'_vetoed_hma'] = wmean(y-a, w, v); o[k+'_kept_hma'] = wmean(y-a, w, kpt)
        o[k+'_diff_hma'] = o[k+'_vetoed_hma']-o[k+'_kept_hma']
        o[k+'_kept_ret'] = wmean(ret, w, kpt); o[k+'_vetoed_ret'] = wmean(ret, w, v)
    return o
out = {}
rng = np.random.default_rng(SEED)
for name, sub in (('all', np.ones(len(d), bool)), ('ask_ge_.80', a >= .80), ('ask_ge_.825', a >= .825)):
    pt = stats(np.ones(ng), sub)
    bs = [stats(boot_W(ng, rng), sub) for _ in range(B)]
    r = dict(n=int(sub.sum()), games=int(len(set(codes[sub]))), V3_vetoed_n=int((sub & (m < a-.03)).sum()), V5_vetoed_n=int((sub & (m < a-.05)).sum()))
    for k, v in pt.items():
        x = np.array([b[k] for b in bs]); r[k] = [round(v, 4), round(float(np.nanpercentile(x, 2.5)), 4), round(float(np.nanpercentile(x, 97.5)), 4)]
        if k.endswith('_diff_hma'): r[k+'_p_ge0'] = float((1+np.sum(x >= 0))/(B+1))
    out[name] = r; print(name, json.dumps(r), flush=True)
json.dump(out, open(H/'veto_results.json', 'w'), indent=1)
