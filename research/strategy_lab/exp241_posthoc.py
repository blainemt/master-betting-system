#!/usr/bin/env python3
"""Exp 241 post-hoc descriptive (NOT hash-locked, NOT in m): fixes the Exp 233 label in exp241_placed_decomp_results (those 'Nov 30-Dec 8' cells were not date-filtered). Re-cuts Exp 233 placed legs restricted to IN=(2026-11-30,2026-12-08) by sport."""
import os, sys, json
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
import exp233_placed_veto as P
legs, _ = P.collect(); S = [x for x in legs if x['legdate'] and P.IN[0] <= x['legdate'] <= P.IN[1]]; G, n = P.grade(S); out = {}
for nm, pre in (('NBA', 'KXNBA'), ('NHL', 'KXNHL'), ('NFL', 'KXNFL'), ('CFB', 'KXNCAAF'), ('ALL', '')):
    w = [x for x in G if x['ticker'].startswith(pre)]
    if not w: out[nm] = dict(n=0); continue
    m, ci = X.boot_mean([x['e'] for x in w], [x['game'] for x in w]); ds = sorted({x['legdate'] for x in w}); out[nm] = dict(n=len(w), games=len({x['game'] for x in w}), date_min=ds[0], date_max=ds[-1], n_days=len(ds), hit=round(float(np.mean([x['y'] for x in w])), 4), ask=round(float(np.mean([x['ask'] for x in w])), 4), e_c=X.pp(m), CI95_game_c=[X.pp(ci[0]), X.pp(ci[1])], misses=sum(1 for x in w if x['y'] == 0), e_sum_c=round(100 * sum(x['e'] for x in w), 1))
tm = sum(v.get('misses', 0) for k, v in out.items() if k != 'ALL'); json.dump(out, open(os.path.join(H, 'exp241_posthoc_descriptive.json'), 'w'), indent=1); print(json.dumps(out, indent=1)); print('settled GETs', n, 'legs in window', len(S), 'graded', len(G))
