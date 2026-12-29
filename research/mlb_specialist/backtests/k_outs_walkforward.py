#!/usr/bin/env python3
"""Walk-forward backtest: starting pitcher strikeouts and outs recorded.
For test season T: model trained on seasons 2019..T-2, isotonic calibrators (one per threshold) fit on T-1 predictions,
then applied unchanged to T. Nothing from T touches training or calibration.
Outputs P(Y >= k) ladders. Metrics: log loss / Brier per threshold vs two baselines, and side-probability calibration buckets.
Note: no historical K/outs prop prices are free, so this is calibration/skill only, not EV vs market."""
import os, sys, json, numpy as np, pandas as pd, lightgbm as lgb
from sklearn.isotonic import IsotonicRegression
from scipy.stats import poisson, norm
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); D = os.path.join(ROOT, 'data'); OUT = os.path.dirname(os.path.abspath(__file__))
VARIANT = sys.argv[1] if len(sys.argv) > 1 else 'iso1'   # iso1 | raw_full | iso2 | raw_v2 (raw, starters_v2 features: Statcast form, confirmed lineup, ump x weather)
# raw_v3 = v2 + bullpen fatigue / hook; *_nolu = drop confirmed-lineup features (fair for 3-6 h snapshots). env TARGETS=k,outs
FF = 'starters_v3.parquet' if 'v3' in VARIANT else ('starters_v2.parquet' if 'v2' in VARIANT else 'starters.parquet')
df = pd.read_parquet(f'{D}/features/' + FF)
df = df[df.season >= 2019].copy()
FEATS = [c for c in df.columns if c not in ('game_pk', 'date', 'game_utc', 'season', 'player_id', 'name', 'team_id', 'opp_id', 'y_k', 'y_outs', 'battersFaced', 'numberOfPitches', 'hp_ump_id', 'p_throws')]
TARGETS_ALL = {'k': dict(col='y_k', cap=14, ks=list(range(2, 11))), 'outs': dict(col='y_outs', cap=24, ks=list(range(10, 22)))}
if 'nolu' in VARIANT: FEATS = [f for f in FEATS if not f.startswith('lu_')]
TARGETS = {k: v for k, v in TARGETS_ALL.items() if k in os.environ.get('TARGETS', 'k,outs').split(',')}
P = dict(objective='multiclass', learning_rate=0.03, num_leaves=15, min_data_in_leaf=200, feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0, verbose=-1, seed=7, num_threads=4)

def fit_predict(tr, tes, t):
    y = tr[t['col']].clip(upper=t['cap']).astype(int)
    m = lgb.train({**P, 'num_class': t['cap'] + 1}, lgb.Dataset(tr[FEATS], y), num_boost_round=400)
    outs = []
    for te in tes:
        pr = m.predict(te[FEATS]); surv = np.cumsum(pr[:, ::-1], axis=1)[:, ::-1]
        outs.append({k: surv[:, k] for k in t['ks']})
    return outs

def base_league(tr, te, t):
    y = tr[t['col']].values; return {k: np.full(len(te), (y >= k).mean()) for k in t['ks']}
def base_pitcher(tr, te, t, name):
    if name == 'k':   # Poisson: shrunk season K/BF x recent BF per start
        bf = te.l5_bf.fillna(te.sea_bf_per_start).fillna(tr.battersFaced.mean())
        mu = (te.sea_kbf_shr * bf).values
        return {k: poisson.sf(k - 1, mu) for k in t['ks']}
    lg = {k: (tr[t['col']] >= k).mean() for k in t['ks']}
    mu = te.l10_outs.fillna(tr[t['col']].mean()).values; sd = tr[t['col']].std()
    return {k: 0.7 * norm.sf(k - 0.5, mu, sd * 0.8) + 0.3 * lg[k] for k in t['ks']}

def ll(p, y): p = np.clip(p, 1e-4, 1 - 1e-4); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
def br(p, y): return float(np.mean((p - y) ** 2))
BANDS = [(0.5, 0.6), (0.6, 0.7), (0.7, 0.75), (0.75, 0.8), (0.8, 0.85), (0.85, 0.9), (0.9, 0.95), (0.95, 1.0001)]
def buckets(p, y):
    side_p = np.maximum(p, 1 - p); side_hit = np.where(p >= 0.5, y, 1 - y); rows = []
    for a, b in BANDS:
        mk = (side_p >= a) & (side_p < b)
        if mk.sum():
            h = side_hit[mk].mean()
            rows.append(dict(band=f'{int(a*100)}-{min(int(b*100),100)}', n=int(mk.sum()), pred=round(float(side_p[mk].mean()), 4), hit=round(float(h), 4), se=round(float(np.sqrt(h * (1 - h) / mk.sum())), 4)))
    return rows

res = {}; preds_all = []
for name, t in TARGETS.items():
    res[name] = {}
    for T in (2024, 2025, 2026):
        te = df[df.season == T]
        if VARIANT.startswith('raw'):
            tr = df[df.season <= T - 1]; ca = tr.iloc[:0]
            (raw_te,) = fit_predict(tr, [te], t); cal = raw_te
        else:
            last_tr = T - 2 if VARIANT == 'iso1' else T - 3
            tr = df[df.season <= last_tr]; ca = df[(df.season > last_tr) & (df.season < T)]
            raw_ca, raw_te = fit_predict(tr, [ca, te], t)
            cal = {}
            for k in t['ks']:
                ir = IsotonicRegression(y_min=0.001, y_max=0.999, out_of_bounds='clip').fit(raw_ca[k], (ca[t['col']] >= k).astype(int))
                cal[k] = ir.predict(raw_te[k])
            M = np.column_stack([cal[k] for k in t['ks']]); M = np.minimum.accumulate(M, axis=1); cal = {k: M[:, i] for i, k in enumerate(t['ks'])}
        bl = base_league(pd.concat([tr, ca]), te, t); bp = base_pitcher(pd.concat([tr, ca]), te, t, name)
        per = []; allp = {'model_cal': [], 'model_raw': [], 'base_league': [], 'base_pitcher': []}; ys = []
        for k in t['ks']:
            y = (te[t['col']] >= k).astype(int).values; ys.append(y)
            row = dict(k=k, line=f'{k-0.5}', base_rate=round(float(y.mean()), 4))
            for lab, src in [('model_cal', cal), ('model_raw', raw_te), ('base_league', bl), ('base_pitcher', bp)]:
                row[f'{lab}_ll'] = round(ll(src[k], y), 4); row[f'{lab}_brier'] = round(br(src[k], y), 4); allp[lab].append(src[k])
            row['model_cal_buckets'] = buckets(cal[k], y)
            per.append(row)
        Y = np.concatenate(ys); summ = {}
        for lab in allp:
            pp = np.concatenate(allp[lab]); summ[lab] = dict(logloss=round(ll(pp, Y), 4), brier=round(br(pp, Y), 4), buckets=buckets(pp, Y))
        res[name][T] = dict(n_starts=len(te), train=f'2019-{tr.season.max()}', calib=(f'{ca.season.min()}-{ca.season.max()}' if len(ca) else 'none'), per_threshold=per, overall=summ)
        pt = pd.DataFrame({'game_pk': te.game_pk.values, 'player_id': te.player_id.values, 'season': T, 'y': te[t['col']].values, 'target': name})
        for k in t['ks']: pt[f'p_ge_{k}'] = cal[k]
        preds_all.append(pt)
        print(name, T, 'n', len(te), {l: (summ[l]['logloss'], summ[l]['brier']) for l in summ}, flush=True)
json.dump(res, open(f'{OUT}/k_outs_results_{VARIANT}.json' if VARIANT != 'iso1' else f'{OUT}/k_outs_results.json', 'w'), indent=1, default=str)
pd.concat(preds_all).to_parquet((f'{D}/features/k_outs_oos_preds_{VARIANT}.parquet' if VARIANT != 'iso1' else f'{D}/features/k_outs_oos_preds.parquet'), compression='zstd', index=False)
print('saved')
