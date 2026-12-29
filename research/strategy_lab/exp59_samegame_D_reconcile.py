#!/usr/bin/env python3
"""Exp 59: same-game miss-dispersion D — ONE labelled reconcile table (Blindspots 2026-12-01 item). PAPER / READ-ONLY, no network.
Imports MR's research/quant_models_2026-11-30/scripts/score_priced.py READ-ONLY (functions read(), dedup(), dispersion(); nothing in the
MR folder is written; run with cwd = repo root because read() uses a relative path). Output: research/strategy_lab/exp59_D_reconcile.json.
Rows:
 (1) MR statistic on k_legs with MR dedup (seed 20261130)  -> should reproduce 1.0363 / 1.4782 / 1.1787 (game) and game-team cuts.
 (2) SL statistic (exp45 clustering(): same formula sum_g (M_g-E_g)^2 / sum_g V_g, mean-shifted null, seed 45) on the SAME MR-deduped k_legs rows.
 (3) SL Exp 43 cache, Nov 6-27 (exp45c results, unchanged).
The statistic is identical in (1) and (2) (only the null seed differs), so (1) vs (2) isolates seed; (2) vs (3) isolates the sample.
"""
import os, sys, json, importlib.util, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..')); os.chdir(R); sys.path.insert(0, H)
spec = importlib.util.spec_from_file_location('mr_score_priced', os.path.join(R, 'research/quant_models_2026-11-30/scripts/score_priced.py'))
MR = importlib.util.module_from_spec(spec); spec.loader.exec_module(MR)
import exp45_nba_7080_overconf as X
d = MR.read(); ds = MR.dedup(d, .775, True)
cuts = [('train_1106_1121', ds.day.le('2026-11-21')), ('eval_1122_1127', ds.day.ge('2026-11-22')), ('pooled_1106_1127', ds.day.notna())]
OUT = dict(rows=[])
def lab(x): return dict(n_legs=len(x), n_games=int(x.game.nunique()), date_min=str(x.day.min()), date_max=str(x.day.max()), n_days=int(pd.Series(x.day).nunique()))
for nm, sel in cuts:
    x = ds[sel]
    g = MR.dispersion(x, x.game, 20261130); gt = MR.dispersion(x, x.game + ':' + x.person.str[:3], 20261130)
    OUT['rows'].append(dict(row='(1) MR stat, k_legs, MR dedup', cut=nm, **lab(x), D_game=round(g['D'], 4), null_5_95_game=[round(v, 3) for v in g['null_5_95']], p_game=g['p_ge'],
                            D_game_team=round(gt['D'], 4), p_game_team=gt['p_ge']))
    # SL statistic on identical rows: map to exp45 clustering() schema
    z = pd.DataFrame(dict(lg='nba', side='yes', binary=True, a=x.ask.values, y=x.y.values, gm=x.game.values, player=x.person.values, series=x.family.values))
    sg = X.clustering(z, 'game'); st = X.clustering(z, 'team')
    OUT['rows'].append(dict(row='(2) SL stat (seed 45), same MR-deduped k_legs rows', cut=nm, **lab(x), D_game=sg['dispersion_obs'], null_5_95_game=sg['dispersion_null_5_95'],
                            p_game=sg['p_dispersion_ge_obs'], D_game_team=st['dispersion_obs'], p_game_team=st['p_dispersion_ge_obs'], n_after_SL_dedup=sg['n_legs']))
c = json.load(open(os.path.join(H, 'exp45c_nov6_27_correction.json')))['dispersion']
for nm, k in (('train_1106_1121', 'train_1106_1121'), ('eval_1122_1127', 'eval_1122_1127'), ('pooled_1106_1127', 'pooled_1106_1127')):
    g, t = c[k]['game'], c[k]['team']
    OUT['rows'].append(dict(row='(3) SL stat, Exp 43 cache (all listed rungs, ask at S-2h candle), exp45c', cut=nm, n_legs=g['n_legs'], n_games=g['n_groups'],
                            D_game=g['dispersion_obs'], null_5_95_game=g['dispersion_null_5_95'], p_game=g['p_dispersion_ge_obs'], D_game_team=t['dispersion_obs'], p_game_team=t['p_dispersion_ge_obs']))
OUT['mr_reported'] = json.load(open(os.path.join(R, 'research/quant_models_2026-11-30/results/joint_copula.json')))['dispersion']
json.dump(OUT, open(os.path.join(H, 'exp59_D_reconcile.json'), 'w'), indent=1, default=str)
for r in OUT['rows']: print(r)
