#!/usr/bin/env python3
"""Render research/ncaab/calibration/results.json into tables.md (no computation beyond formatting)."""
import json
from pathlib import Path
OUT = Path(__file__).resolve().parent
J = json.load(open(OUT / 'results.json')); R = J['results']
L = []
def row(name, x):
    if not x or x.get('n', 0) == 0: return f'| {name} | 0 | | | | | | | | | |'
    return (f"| {name} | {x['n']} | {x['games']} | {x['dates']} | {x['mean_cal']:.3f} | {x['hit']:.3f} | [{x['hit_ci'][0]:.3f}, {x['hit_ci'][1]:.3f}] | {x['hit_minus_cal']:+.3f} | "
            f"{x.get('mean_ask', float('nan')):.3f} | {x.get('brier_cal_minus_ask', float('nan')):+.4f} [{x.get('brier_cal_minus_ask_ci', [float('nan')]*2)[0]:+.4f}, {x.get('brier_cal_minus_ask_ci', [float('nan')]*2)[1]:+.4f}] | "
            f"{x.get('r_cents', float('nan')):+.2f} [{x.get('r_ci', [float('nan')]*2)[0]:+.2f}, {x.get('r_ci', [float('nan')]*2)[1]:+.2f}] |")
H = '| slice | legs | games | dates | mean p | hit | hit 95% CI (game-clustered) | hit - p | mean ask | Brier(p)-Brier(ask) [95% CI] | fee-adj r c/$ [95% CI] |\n|---|---|---|---|---|---|---|---|---|---|---|'
for g, M in R.items():
    P = M['platt']
    L.append(f'## {g}  status (Platt, primary): **{P["status"]}**')
    L.append('Gates: ' + ', '.join(f'{k}={v}' for k, v in P['gates'].items() if k != 'G1_detail') + f"; G1 detail: {P['gates'].get('G1_detail')}")
    L.append('Other methods (exploratory, not certifiable in v1): ' + ', '.join(f"{m}={M[m].get('status_if_certifiable')}" for m in ('beta', 'iso', 'anchor')))
    L.append('')
    L.append('| split | legs | games | dates | Brier raw | Brier cal | dBrier cal-raw [95% CI] | logloss raw | logloss cal | ECE raw | ECE cal | max bin err raw | max bin err cal | Brier ask (ask subset) |')
    L.append('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for sp in ('FWD', 'FWD_FRESH', 'NOV'):
        e = P[sp]
        if e.get('n', 0) == 0: L.append(f'| {sp} | 0 |'); continue
        a = e.get('ask_subset', {})
        L.append(f"| {sp} | {e['n']} | {e['games']} | {e['dates']} | {e['brier_raw']:.4f} | {e['brier_cal']:.4f} | [{e['brier_cal_minus_raw_ci'][0]:+.4f}, {e['brier_cal_minus_raw_ci'][1]:+.4f}] | {e['ll_raw']:.4f} | {e['ll_cal']:.4f} | {e['ece_raw']:.3f} | {e['ece_cal']:.3f} | {e['maxbin_err_raw']:.3f} | {e['maxbin_err_cal']:.3f} | {a.get('brier_ask', float('nan')):.4f} (cal {a.get('brier_cal', float('nan')):.4f}, raw {a.get('brier_raw', float('nan')):.4f}, n {a.get('n')}) |")
    L.append('')
    for sp in ('FWD', 'FWD_FRESH', 'NOV'):
        e = P[sp]
        if e.get('n', 0) == 0: continue
        L.append(f'### {g} {sp}: calibrated p (walk-forward OOS) bins and bands, plus raw-p bands'); L.append(H)
        for k, v in e['bins'].items(): L.append(row('cal ' + k, v))
        for k, v in e['bands'].items(): L.append(row('cal ' + k, v))
        for k, v in e['raw_bands'].items(): L.append(row(k, v))
        L.append('')
open(OUT / 'tables.md', 'w').write('# NCAAB calibration v1: OOS tables (generated from results.json)\n\nAll rows are walk-forward out-of-sample. FWD = Dec 1-16 custody shadow p with same-record Kalshi asks; FWD_FRESH = FWD with quote lag <= 60 min before tip; NOV = Nov 1-27 frozen-model replay vs last pre-start candle. Nov 28-29 barred (0 rows in source). r = (y - a - 0.07a(1-a))*100.\n\n' + '\n'.join(L) + '\n')
print('ok', len(L))
