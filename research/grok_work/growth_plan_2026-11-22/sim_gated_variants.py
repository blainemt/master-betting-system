#!/usr/bin/env python3
"""Sensitivity of the recommended GATED policy: stage-0 probe size, post-gate Kelly fraction, exposure cap. Paper only.
Run: python3 sim_gated_variants.py [--paths 100000] -> gated_variants.json/.md"""
import json, os, sys
import sim_growth as S
HERE = os.path.dirname(os.path.abspath(__file__))
res = []
for tr in ('E0', 'MEAS', 'HOLD', 'OPT'):
    for s0 in (0, 4, 8):
        for kf, cap in ((0.25, 0.3), (0.5, 0.5)):
            cfg = {'name': f'GATED stage0={s0} legs/wk, post-gate Kelly{kf} cap{int(cap*100)}%', 'truth': tr,
                   'singles': {'policy': 'gated', 'kelly': kf, 'per_game': 2, 'per_game_s2': 4, 'exp_cap': cap, 'stage0_legs': s0}}
            r = S.run(cfg); res.append(r)
            print(tr, cfg['name'], r['final'], r['p_reach'], r['ruin'], flush=True)
json.dump(res, open(os.path.join(HERE, 'gated_variants.json'), 'w'), indent=1)
L = ['| truth | variant | 2wk median | Feb-2027 med | horizon p10/med/p90 | P($100) | P($1k) | P($10k) | P($1M) |', '|---|---|---|---|---|---|---|---|---|']
for r in res:
    f = r['final']
    L.append(f"| {r['truth']} | {r['name']} | {r.get('2wk',{}).get('median','')} | {r.get('feb2027',{}).get('median','')} | {f['p10']}/{f['median']}/{f['p90']} | {r['p_reach']['100']:.3f} | {r['p_reach']['1000']:.4f} | {r['p_reach']['10000']:.4f} | {r['p_reach']['1000000']:.5f} |")
open(os.path.join(HERE, 'gated_variants.md'), 'w').write('\n'.join(L) + '\n')
