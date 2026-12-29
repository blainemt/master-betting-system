"""Exp 161 post-hoc neighbour check (NOT preregistered; labelled exploratory): does |team spread|>=8 beat |spread|<8 outside the prereg universe?"""
import json, numpy as np, pandas as pd, importlib.util, sys, io, contextlib
spec = importlib.util.spec_from_file_location('e', '/workspace/master-betting/research/strategy_lab/exp161_floor_context.py')
e = importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()):
    # reuse spread join by re-running with a widened universe
    src = open(spec.origin).read().replace("(K.side == 'yes') & (K.model_p >= .80)", "K.ask.notna()").replace("exp161_floor_context_results.json", "exp161_tmp_unused.json")
    g = {}; exec(compile(src, 'exp161_wide', 'exec'), g)
k = g['k']; bd = g['bootdiff']; import os; os.remove('/workspace/master-betting/research/strategy_lab/exp161_tmp_unused.json')
k['big'] = k.ts.abs() >= 8
prim = k[(k.day >= '2026-11-06') & (k.day <= '2026-11-27') & k.ts.notna()]
S = {'primary': prim, 'early': prim[prim.day <= '2026-11-16'], 'late': prim[prim.day >= '2026-11-17']}
cells = {
 'N1 YES ask .80-.95 any model, big-rest': lambda d: d[(d.side == 'yes') & d.ask.between(.80, .95)],
 'N2 NO model>=.80, big-rest': lambda d: d[(d.side == 'no') & (d.model_p >= .80)],
 'N3 YES model .65-.80, big-rest': lambda d: d[(d.side == 'yes') & d.model_p.between(.65, .7999)],
 'N4 NO ask .80-.95 any model, big-rest': lambda d: d[(d.side == 'no') & d.ask.between(.80, .95)],
}
out = {}
for name, f in cells.items():
    out[name] = {s: bd(f(d)[f(d).big], f(d)[~f(d).big], 'r') for s, d in S.items()}
    print(name, {s: (v.get('na'), v.get('ga'), v.get('nb'), v.get('diff'), v.get('ci')) for s, v in out[name].items()})
json.dump(out, open('/workspace/master-betting/research/strategy_lab/exp161_neighbours_results.json', 'w'), indent=1, default=str)
