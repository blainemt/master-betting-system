#!/usr/bin/env python3
"""Analytic companion to sim_growth.py: (1) Kelly growth rate per NFL week at a given edge, (2) liquidity ceiling
(max $ profit/week once every bet is capped by book depth), (3) implied time to $1M. Paper only. Writes capacity.json."""
import json, math, os
HERE = os.path.dirname(os.path.abspath(__file__))
E = json.load(open(os.path.join(HERE, 'edges_measured.json'))); D = json.load(open(os.path.join(HERE, 'depth_measured.json')))
a = E['nfl_NO_15_60']['avg_ask']; c = a + 0.07 * a * (1 - a)
out = {'cost_per_contract': round(c, 4)}
for lab, e in (('E0', -0.07 * a * (1 - a)), ('HOLD_pt', E['nfl_NO_15_60_hold']['hit_minus_cost_pp'] / 100), ('MEAS_pt', E['nfl_NO_15_60']['hit_minus_cost_pp'] / 100), ('OPT', (E['nfl_NO_15_60']['hit_minus_cost_pp'] + E['nfl_NO_15_60']['se_pp']) / 100)):
    p = c + e; mu = e / c; var = p * (1 - p) / c ** 2
    g_bet = mu * mu / (2 * var) if mu > 0 else 0.0           # full-Kelly log growth per bet (small-edge approx, independent bets)
    row = {'edge_pp': round(100 * e, 2), 'roi_per_dollar': round(mu, 4)}
    for bets in (32, 96):
        g = g_bet * bets                                         # per week, ignoring within-game correlation (optimistic)
        for kf in (0.25, 0.5, 1.0):
            gk = g * (2 * kf - kf * kf)
            row[f'{bets}bets_K{kf}_growth_per_wk'] = round(gk, 4)
            row[f'{bets}bets_K{kf}_NFLweeks_to_1M_uncapped'] = round(math.log(1e6 / 12.73) / gk, 1) if gk > 0 else None
    for bets, dm in ((32, 1), (32, 5), (96, 5), (96, 20)):
        cap = bets * D['nfl_NO_15_60']['usd_median'] * dm
        prof = cap * mu
        row[f'ceiling_{bets}bets_depthx{dm}'] = {'deployable_per_wk': round(cap), 'profit_per_wk': round(prof), 'profit_per_season_22wk': round(prof * 22),
                                                 'seasons_to_1M_at_ceiling': round(1e6 / (prof * 22), 1) if prof > 0 else None}
    out[lab] = row
json.dump(out, open(os.path.join(HERE, 'capacity.json'), 'w'), indent=1)
print(json.dumps(out, indent=1))
