#!/usr/bin/env python3
"""CLA-014 script 01: read-only extraction of realised base rates from the MLB Specialist's tracked
walk-forward result JSONs (research/mlb_specialist/backtests/*.json). No database, no network.

Outputs (stdout): per-season P(Y >= k) for starter strikeouts and outs, the pmf implied by adjacent
rungs, moment summaries on the observed rung window, and batter rung base rates.
"""
import json, os, sys
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))
BT = os.path.join(ROOT, 'research', 'mlb_specialist', 'backtests')


def load(name):
    with open(os.path.join(BT, name)) as f:
        return json.load(f)


def starter_block(res, target):
    print(f'\n=== starter {target}: realised P(Y >= k) by test season (file k_outs_results_raw_v2.json) ===')
    seasons = sorted(res[target].keys())
    ks = [r['k'] for r in res[target][seasons[0]]['per_threshold']]
    print('k     ' + '  '.join(f'{s:>7}' for s in seasons) + '   pooled')
    n = {s: res[target][s]['n_starts'] for s in seasons}
    surv = {s: {r['k']: r['base_rate'] for r in res[target][s]['per_threshold']} for s in seasons}
    pooled = {}
    for k in ks:
        tot = sum(n[s] * surv[s][k] for s in seasons) / sum(n.values())
        pooled[k] = tot
        print(f'{k:>3}   ' + '  '.join(f'{surv[s][k]:7.4f}' for s in seasons) + f'   {tot:6.4f}')
    print('n starts: ' + ', '.join(f'{s}={n[s]}' for s in seasons))
    # pmf on interior rungs
    print('implied pmf on interior values (pooled):')
    for a, b in zip(ks[:-1], ks[1:]):
        print(f'  P(Y={a}) = {pooled[a] - pooled[b]:.4f}')
    print(f'  P(Y<{ks[0]}) = {1 - pooled[ks[0]]:.4f}   P(Y>={ks[-1]}) = {pooled[ks[-1]]:.4f}')
    return ks, pooled, n


def model_scores(res, target):
    print(f'--- {target}: per-rung log loss, model_raw vs pitcher baseline vs league (2026 season) ---')
    s = sorted(res[target].keys())[-1]
    for r in res[target][s]['per_threshold']:
        print(f"  k={r['k']:>2} base={r['base_rate']:.3f}  model_raw_ll={r['model_raw_ll']:.4f}  pitcher_ll={r['base_pitcher_ll']:.4f}  league_ll={r['base_league_ll']:.4f}")


def batter_block(res, label):
    print(f'\n=== batters ({label}): realised P(Y >= k) by test season ===')
    for tgt in ('hit', 'tb', 'hr', 'hrr'):
        if tgt not in res:
            continue
        seasons = [s for s in sorted(res[tgt].keys()) if s.isdigit()]
        for s in seasons:
            per = res[tgt][s]['per_k']
            line = ', '.join(f"{r['k']}+: {r['base_rate']:.4f}" for r in per)
            print(f"  {tgt:>3} {s} n={res[tgt][s]['n']:>6}  {line}")
        if 'top_features_2026' in res[tgt]:
            tf = res[tgt]['top_features_2026']
            print('      top gain share 2026: ' + ', '.join(f'{k}={v}' for k, v in list(tf.items())[:8]))


def batter_scores(res, label):
    print(f'--- batters ({label}): per-rung log loss model / batter-Poisson / slot baseline, and top bucket calibration (2026) ---')
    for tgt in ('hit', 'tb', 'hr', 'hrr'):
        if tgt not in res:
            continue
        per = res[tgt]['2026']['per_k']
        for r in per:
            top = r['model_buckets'][-1] if r['model_buckets'] else {}
            print(f"  {tgt:>3} {r['k']}+: model={r['model_ll']:.4f} batter={r['batter_ll']:.4f} slot={r['slot_ll']:.4f}  top bucket {top.get('band')}: n={top.get('n')} pred={top.get('pred')} hit={top.get('hit')}")


if __name__ == '__main__':
    k = load('k_outs_results_raw_v2.json')
    ks_k, pooled_k, n_k = starter_block(k, 'k')
    model_scores(k, 'k')
    ks_o, pooled_o, n_o = starter_block(k, 'outs')
    model_scores(k, 'outs')
    b1 = load('batter_results_v1.json')
    batter_block(b1, 'v1 confirmed lineup, starters only')
    batter_scores(b1, 'v1')
    bp = load('batter_results_proj.json')
    batter_block(bp, 'proj: every batter who appeared')
    # dump machine-readable targets for the simulator calibration (script 02)
    out = dict(k_surv={str(a): pooled_k[a] for a in ks_k}, outs_surv={str(a): pooled_o[a] for a in ks_o},
               n_starts=sum(n_k.values()))
    with open(os.path.join(os.path.dirname(__file__), 'out_01_base_rates.json'), 'w') as f:
        json.dump(out, f, indent=1)
    print('\nwrote out_01_base_rates.json')
