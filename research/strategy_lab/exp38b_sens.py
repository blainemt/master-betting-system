#!/usr/bin/env python3
"""Exp 38b: sensitivity for exp38 M1 OR interaction (post-hoc, run after primary). Re-execs exp38 with p = mid = (yes_ask + 1 - no_ask)/2 instead of proportional de-vig, and main-line-only subset."""
import os, json
SL = os.path.dirname(os.path.abspath(__file__)); src = open(os.path.join(SL, 'exp38_scout83_noise_flb.py')).read()
src = src.split("# M2 per-side tail")[0]
out = {}
for lab, patch in [('mid_p', "T['p'] = (T.ask + 1 - T.no_ask) / 2"), ('mainline_devig', "T = T[T.mtype == 'main'].copy()"), ('mid_p_mainline', "T['p'] = (T.ask + 1 - T.no_ask) / 2; T = T[T.mtype == 'main'].copy()")]:
    s = src.replace("T = T[(T.OR > -0.05) & (T.OR < 0.5)].copy()", "T = T[(T.OR > -0.05) & (T.OR < 0.5)].copy(); " + patch)
    s = s.replace("res['M1'] = {k: dict(train=m1(TR, z), holdout=m1(HO, z)) for k, z in proxies.items()}", "res['M1'] = {'OR': dict(train=m1(TR, proxies['OR']), holdout=m1(HO, proxies['OR']))}")
    g = {'__file__': os.path.join(SL, 'exp38_scout83_noise_flb.py')}; exec(s, g); out[lab] = g['res']['M1']['OR'] | {'n_tickers': g['res']['n_tickers']}
json.dump(out, open(os.path.join(SL, 'exp38b_sens_results.json'), 'w'), indent=1); print(json.dumps(out))
