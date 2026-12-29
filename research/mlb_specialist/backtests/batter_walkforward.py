#!/usr/bin/env python3
"""Walk-forward backtest for starting-batter props: hits, total bases, HR, hits+runs+RBIs.
Test season T in (2024, 2025, 2026): LightGBM multiclass trained on 2019..T-1 (raw, no recalibration), P(Y >= k) ladders.
Baselines: (a) league rate by lineup slot (training seasons); (b) batter rate: Poisson(expected PA x shrunk season per-PA rate).
Usage: batter_walkforward.py [label] [targets...]  -> backtests/batter_results_<label>.json, data/features/batter_oos_preds_<label>.parquet"""
import os, sys, json, numpy as np, pandas as pd, lightgbm as lgb
from scipy.stats import poisson
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); D = os.path.join(ROOT, 'data'); OUT = os.path.dirname(os.path.abspath(__file__))
LABEL = sys.argv[1] if len(sys.argv) > 1 else 'v1'
TG = {'hit': dict(col='y_hit', cap=4, ks=[1, 2, 3], rate='r_hits_s'), 'tb': dict(col='y_tb', cap=8, ks=[1, 2, 3, 4, 5], rate='r_totalBases_s'),
      'hr': dict(col='y_hr', cap=2, ks=[1, 2], rate='r_homeRuns_s'), 'hrr': dict(col='y_hrr', cap=7, ks=[1, 2, 3, 4, 5], rate='r_hrr_s')}
SEL = sys.argv[2:] or list(TG)
PROJ = LABEL.startswith('proj')   # projected-lineup variant: every batter who appeared, no confirmed-lineup or closing-line inputs
df = pd.read_parquet(f'{D}/features/' + ('batters_all.parquet' if PROJ else 'batters.parquet')); df = df[df.season >= 2019].copy()
CONFIRMED = {'slot', 'exp_pa', 'mkt_total', 'p_team', 'team_implied'}
if PROJ: df['slot'] = df.pl_proj_slot.round().clip(1, 9); df['exp_pa'] = df.proj_exp_pa
FEATS = [c for c in df.columns if c not in ('game_pk', 'date', 'season', 'player_id', 'name', 'team_id', 'opp_id', 'opp_sp', 'y_hit', 'y_tb', 'y_hr', 'y_hrr', 'plateAppearances', 'starter')]
if PROJ: FEATS = [f for f in FEATS if f not in CONFIRMED]
P = dict(objective='multiclass', learning_rate=0.05, num_leaves=31, min_data_in_leaf=500, feature_fraction=0.7, bagging_fraction=0.7, bagging_freq=1, lambda_l2=10.0, verbose=-1, seed=7, num_threads=4)
def ll(p, y): p = np.clip(p, 1e-4, 1 - 1e-4); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
def br(p, y): return float(np.mean((p - y) ** 2))
BANDS = [(0, .1), (.1, .2), (.2, .3), (.3, .4), (.4, .5), (.5, .6), (.6, .7), (.7, .8), (.8, 1.01)]
def buckets(p, y):
    return [dict(band=f'{int(a*100)}-{min(int(b*100),100)}', n=int(m.sum()), pred=round(float(p[m].mean()), 4), hit=round(float(y[m].mean()), 4)) for a, b in BANDS for m in [(p >= a) & (p < b)] if m.sum() >= 50]
res = {}; preds = []
for name in SEL:
    t = TG[name]; res[name] = {}
    for T in (2024, 2025, 2026):
        tr = df[df.season <= T - 1]; te = df[df.season == T]
        y = tr[t['col']].clip(upper=t['cap']).astype(int)
        m = lgb.train({**P, 'num_class': t['cap'] + 1}, lgb.Dataset(tr[FEATS], y), num_boost_round=250)
        pr = m.predict(te[FEATS]); surv = np.cumsum(pr[:, ::-1], axis=1)[:, ::-1]
        slot = {k: tr.groupby('slot')[t['col']].apply(lambda s: (s >= k).mean()) for k in t['ks']}
        mu = (te.exp_pa * te[t['rate']]).values
        per = []; pt = pd.DataFrame({'game_pk': te.game_pk.values, 'player_id': te.player_id.values, 'season': T, 'y': te[t['col']].values, 'target': name})
        for k in t['ks']:
            yk = (te[t['col']] >= k).astype(int).values; pm = surv[:, k]; pl = te.slot.map(slot[k]).values; pb = poisson.sf(k - 1, mu)
            per.append(dict(k=k, base_rate=round(float(yk.mean()), 4), model_ll=round(ll(pm, yk), 4), model_brier=round(br(pm, yk), 4), slot_ll=round(ll(pl, yk), 4), slot_brier=round(br(pl, yk), 4),
                            batter_ll=round(ll(pb, yk), 4), batter_brier=round(br(pb, yk), 4), model_buckets=buckets(pm, yk)))
            pt[f'p_ge_{k}'] = pm
        preds.append(pt); res[name][T] = dict(n=len(te), train=f'2019-{T-1}', per_k=per)
        print(name, T, 'n', len(te), [(r['k'], r['model_ll'], r['batter_ll'], r['slot_ll']) for r in per], flush=True)
    imp = pd.Series(m.feature_importance('gain'), index=FEATS).sort_values(ascending=False).head(12); res[name]['top_features_2026'] = (imp / imp.sum()).round(3).to_dict()
json.dump(res, open(f'{OUT}/batter_results_{LABEL}.json', 'w'), indent=1, default=str)
pd.concat(preds).to_parquet(f'{D}/features/batter_oos_preds_{LABEL}.parquet', compression='zstd', index=False); print('saved')
