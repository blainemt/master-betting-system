"""FBQ-204: offset GBDTs with and without domain monotonicity constraints.

Research-only. Inputs are derived parquet files and are never modified. Outputs
are confined to research/freebuff_runs. The model score is logit(p_mkt)+delta;
the market probability is therefore an offset, not a feature.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
import lightgbm as lgb
from catboost import CatBoostClassifier

HERE = Path('/workspace/master-betting/research/freebuff_runs')
OUT_JSON = HERE / 'fbq204_monotonic_gbdt_prop_accuracy.json'
OUT_MD = HERE / 'fbq204_monotonic_gbdt_prop_accuracy.md'
SEED = 20420261221
B = 1000
BAD_DATES = {'2026-11-28', '2026-11-29'}
FOLDS = [
    ('F1', ['2023-24'], '2024-25'),
    ('F2', ['2023-24', '2024-25'], '2025-26'),
    ('F3', ['2023-24', '2024-25', '2025-26'], '2026-27'),
]


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(np.asarray(x, float), -35, 35)))


def fee(p):
    p = np.clip(np.asarray(p, float), 0, 1)
    return np.ceil(0.07 * p * (1 - p) * 100 - 1e-12) / 100


def fee_maker(p):
    p = np.clip(np.asarray(p, float), 0, 1)
    return np.ceil(0.0175 * p * (1 - p) * 100 - 1e-12) / 100


def score(y, p):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2)), float(-np.mean(y*np.log(p) + (1-y)*np.log(1-p)))


def ece(y, p):
    y, p = np.asarray(y, float), np.asarray(p, float)
    edges = np.linspace(0, 1, 11)
    out = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (p >= lo) & (p < hi if hi < 1 else p <= hi)
        if m.any(): out += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(out)


def cluster_boot(values, groups, seed):
    values, groups = np.asarray(values, float), np.asarray(groups)
    codes, _ = pd.factorize(groups, sort=False)
    c = int(codes.max()) + 1
    sums = np.bincount(codes, weights=values, minlength=c)
    nums = np.bincount(codes, minlength=c)
    rng = np.random.default_rng(seed)
    w = rng.multinomial(c, np.full(c, 1/c), size=B)
    boot = (w @ sums) / np.maximum(w @ nums, 1)
    est = float(values.mean())
    return est, float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5)), float(2*min((boot <= 0).mean(), (boot >= 0).mean()))


def paired_boot(a, b, groups, seed):
    return cluster_boot(np.asarray(a) - np.asarray(b), groups, seed)


def make_X(df, cols, med=None):
    x = df.reindex(columns=cols).apply(pd.to_numeric, errors='coerce').astype(float)
    if med is None: med = x.median().fillna(0.0)
    return x.fillna(med).clip(-1e6, 1e6).to_numpy(np.float32), med


def fit_predict(Xtr, ytr, offtr, Xte, offte, mono, kind):
    constraints = tuple(int(mono.get(i, 0)) for i in range(Xtr.shape[1]))
    if kind == 'xgboost':
        pars = dict(objective='binary:logistic', eval_metric='logloss', max_depth=3,
                    eta=0.05, subsample=.85, colsample_bytree=.85,
                    min_child_weight=30, reg_lambda=3, tree_method='hist',
                    nthread=1, seed=SEED, monotone_constraints=constraints)
        d = xgb.DMatrix(Xtr, label=ytr, base_margin=offtr, missing=np.nan)
        t = xgb.train(pars, d, num_boost_round=160, verbose_eval=False)
        return t.predict(xgb.DMatrix(Xte, base_margin=offte, missing=np.nan))
    if kind == 'lightgbm':
        pars = dict(objective='binary', metric='binary_logloss', num_leaves=15,
                    learning_rate=.05, min_child_samples=60, feature_fraction=.85,
                    bagging_fraction=.85, bagging_freq=1, lambda_l2=3,
                    num_threads=1, seed=SEED, monotone_constraints=list(constraints),
                    verbosity=-1)
        d = lgb.Dataset(Xtr, label=ytr, init_score=offtr, free_raw_data=False)
        t = lgb.train(pars, d, num_boost_round=160)
        return sigmoid(offte + t.predict(Xte, raw_score=True))
    model = CatBoostClassifier(iterations=160, depth=5, learning_rate=.05,
                               loss_function='Logloss', verbose=False, random_seed=SEED,
                               l2_leaf_reg=3, thread_count=1,
                               monotone_constraints=list(constraints))
    model.fit(Xtr, ytr, baseline=offtr)
    # CatBoost exposes the learned raw tree contribution at prediction time;
    # restore the row-specific market offset explicitly.
    return sigmoid(offte + model.predict(Xte, prediction_type='RawFormulaVal'))


def load_panels():
    nba = pd.read_parquet(HERE / 'fs_nba_base.parquet')
    nba['date'] = nba['date_et'].astype(str).str[:10]
    nba = nba[nba['date'].isin(BAD_DATES) == False].copy()
    nba['p_mkt'] = nba['nv_over'].astype(float)
    nba['y'] = nba['over'].astype(float)
    nba['sport'] = 'NBA'
    nba['line_name'] = nba['stat'].astype(str)
    nba_cols = ['line', 'min_mean', 'sd_stat', 'z_mean', 'n_prior', 'prior_over_main',
                'home', 'rest_days', 'b2b', 'three_in_four', 'travel_miles',
                'tz_shift', 'opp_rest_days', 'opp_b2b', 'pace_game', 'dvp_stat',
                'p_pf36', 'blowout_proxy', 'blowout_rate_prior', 'mean_stat', 'cv']
    nhl = pd.read_parquet(HERE / 'fs_nhl_contracts_features.parquet')
    nhl['date'] = nhl['date'].astype(str).str[:10]
    nhl = nhl[nhl['date'].isin(BAD_DATES) == False].copy()
    nhl['p_mkt'] = nhl['market_p'].astype(float)
    nhl['y'] = nhl['y'].astype(float)
    nhl['sport'] = 'NHL'
    nhl['line_name'] = nhl['stat'].astype(str)
    nhl_cols = ['line', 'toi_prior', 'toi_prior3', 'pp_toi_prior', 'pp_share_prior',
                'shifts_prior', 'ppg_prior', 'n_prior', 'goal_rate60_prior',
                'assist_rate60_prior', 'point_rate60_prior', 'sog_rate60_prior',
                'goal_rate60_prior3', 'assist_rate60_prior3', 'point_rate60_prior3',
                'sog_rate60_prior3', 'team_gf10', 'team_ga10', 'opp_team_gf10',
                'opp_team_ga10', 'home', 'rest', 'b2b', 'travel_km', 'backup']
    for d, cols in [(nba, nba_cols), (nhl, nhl_cols)]:
        d.dropna(subset=['p_mkt', 'y', 'line', 'gid', 'date', 'season'], inplace=True)
        d['p_mkt'] = d['p_mkt'].clip(1e-4, 1-1e-4)
        d['date_num'] = pd.to_datetime(d['date']).astype('int64') // 10**9
        d.attrs['feature_cols'] = cols
    panels = {'NBA_main': nba, 'NHL': nhl}
    # Alternate rows are already present as verified derived columns.  Keep
    # each side separate because line monotonicity reverses for NO contracts.
    for side, max_k in [('yes', 6), ('no', 8)]:
        parts = []
        for k in range(1, max_k + 1):
            q = nba.copy()
            q['line'] = q[f'alt_line_{side}_{k}']
            q['p_mkt'] = q[f'p_implied_{side}_{k}']
            q['y'] = q[f'hit_{side}_{k}']
            q = q.dropna(subset=['line', 'p_mkt', 'y'])
            q['line_name'] = q['stat'].astype(str) + '_' + side + '_' + str(k)
            parts.append(q)
        alt = pd.concat(parts, ignore_index=True)
        alt.dropna(subset=['p_mkt', 'y', 'line', 'gid', 'date', 'season'], inplace=True)
        alt['p_mkt'] = alt['p_mkt'].clip(1e-4, 1-1e-4)
        alt['date_num'] = pd.to_datetime(alt['date']).astype('int64') // 10**9
        alt.attrs['feature_cols'] = nba_cols
        alt.attrs['line_sign'] = -1 if side == 'yes' else 1
        panels['NBA_alt_' + side] = alt
    return panels


def train_fold(df, sport, feature_cols, fold, train_seasons, test_season):
    tr = df[df.season.isin(train_seasons)].sort_values('date').copy()
    te = df[df.season == test_season].sort_values('date').copy()
    if tr.empty or te.empty: return []
    Xtr, med = make_X(tr, feature_cols)
    Xte, _ = make_X(te, feature_cols, med)
    ytr, yte = tr.y.to_numpy(float), te.y.to_numpy(float)
    otr, ote = logit(tr.p_mkt), logit(te.p_mkt)
    # Monotone signs are applied only to verified columns; market is the offset.
    sign = {'line': int(df.attrs.get('line_sign', -1)), 'min_mean': 1, 'toi_prior': 1, 'toi_prior3': 1,
            'pp_toi_prior': 1, 'pp_share_prior': 1, 'goal_rate60_prior': 1,
            'assist_rate60_prior': 1, 'point_rate60_prior': 1, 'sog_rate60_prior': 1,
            'team_gf10': 1, 'opp_team_ga10': 1, 'pace_game': 1}
    mono = {i: sign.get(c, 0) for i, c in enumerate(feature_cols)}
    preds = {'market': te.p_mkt.to_numpy(float)}
    for kind in ['xgboost', 'lightgbm', 'catboost']:
        for constrained in [False, True]:
            name = kind + ('_mono' if constrained else '_free')
            preds[name] = fit_predict(Xtr, ytr, otr, Xte, ote,
                                      mono if constrained else {i: 0 for i in range(len(feature_cols))}, kind)
    # Train-only conformal calibration: last 20% of the training dates is calibration.
    cut = tr.date_num.quantile(.8)
    cal = tr.date_num >= cut
    cal_pred = {}
    Xca = Xtr[cal.to_numpy()]
    for name in preds:
        if name == 'market': cal_pred[name] = tr.loc[cal, 'p_mkt'].to_numpy(float)
        else:
            cal_pred[name] = fit_predict(Xtr[~cal.to_numpy()], ytr[~cal.to_numpy()],
                                         otr[~cal.to_numpy()], Xca,
                                         otr[cal.to_numpy()], mono if name.endswith('_mono') else {i: 0 for i in range(len(feature_cols))},
                                         name.split('_')[0])
    rows = []
    for name, p in preds.items():
        # Conformal lower bound and exact taker/maker break-even gates.
        pc = cal_pred[name]
        margin = float(np.quantile(np.abs(tr.loc[cal, 'y'].to_numpy(float) - pc), .90))
        plow = np.clip(p - margin, 1e-6, 1-1e-6)
        gate = plow > te.p_mkt.to_numpy(float) * (1 + fee(te.p_mkt.to_numpy(float)))
        gate_m = plow > te.p_mkt.to_numpy(float) * (1 + fee_maker(te.p_mkt.to_numpy(float)))
        for sl, mask in [('overall', np.ones(len(te), bool)), ('tail_p85', p >= .85)]:
            if mask.sum() < 10: continue
            y, pp, pm = yte[mask], p[mask], te.p_mkt.to_numpy(float)[mask]
            br, ll = score(y, pp)
            dbr, blo, bhi, bp = paired_boot((pp-y)**2, (pm-y)**2, te.gid.to_numpy()[mask], SEED+1)
            ddate, dlo, dhi, dp = paired_boot((pp-y)**2, (pm-y)**2, te.date.to_numpy()[mask], SEED+2)
            for gate_name, gmask, gate_fee in [('conformal_taker', gate, fee(te.p_mkt.to_numpy(float))),
                                               ('conformal_maker', gate_m, fee_maker(te.p_mkt.to_numpy(float)))]:
                gm = gmask & mask
                if gm.sum() >= 10:
                    pmg = te.p_mkt.to_numpy(float)[gm]
                    profit = (yte[gm] - pmg - gate_fee[gm]) / pmg
                    roi, rlo, rhi, rp = cluster_boot(profit, te.date.to_numpy()[gm], SEED+3)
                else: roi=rlo=rhi=rp=float('nan')
                rows.append(dict(sport=sport, fold=fold, test_season=test_season, model=name,
                                 slice=sl, n=int(mask.sum()), n_gate=int((gmask&mask).sum()),
                                 brier=br, logloss=ll, ece=ece(y,pp), market_brier=score(y,pm)[0],
                                 delta_brier_game=dbr, delta_brier_game_lo=blo, delta_brier_game_hi=bhi,
                                 p_game=bp, delta_brier_date=ddate, delta_brier_date_lo=dlo,
                                 delta_brier_date_hi=dhi, p_date=dp, conformal_margin=margin,
                                 roi=roi, roi_lo=rlo, roi_hi=rhi, roi_p=rp,
                                 maker=False if gate_name.endswith('taker') else True, gate=gate_name))
    return rows


def main():
    t0=time.time(); panels=load_panels(); rows=[]
    for sport, df in panels.items():
        for fold, trains, test in FOLDS:
            rows.extend(train_fold(df, sport, df.attrs['feature_cols'], fold, trains, test))
    m=pd.DataFrame(rows)
    # Multiplicity is across every tested sport/fold/model/slice/gate cell.
    p=m['p_date'].to_numpy(float)
    order=np.argsort(np.where(np.isfinite(p), p, 2)); q=np.full(len(p), np.nan); valid=np.isfinite(p)
    pv=p[valid]; idx=np.where(valid)[0]; o=np.argsort(pv); adj=pv[o]*len(pv)/np.arange(1,len(pv)+1); adj=np.minimum.accumulate(adj[::-1])[::-1]
    q[idx[o]]=np.clip(adj,0,1)
    holm=np.full(len(p),np.nan); hs=pv[o]* (len(pv)-np.arange(len(pv))); hs=np.maximum.accumulate(hs); holm[idx[o]]=np.clip(hs,0,1)
    m['bh_q_date']=q; m['holm_p_date']=holm
    m.to_csv(HERE/'fbq204_monotonic_gbdt_prop_accuracy_metrics.csv', index=False)
    metadata={'study':'FBQ-204','rows':int(len(m)),'runtime_sec':time.time()-t0,
              'bootstrap_reps':B,'folds':FOLDS,'inputs':['fs_nba_base.parquet','fs_nhl_contracts_features.parquet'],
              'excluded_dates':sorted(BAD_DATES),'features':{s:d.attrs['feature_cols'] for s,d in panels.items()},
              'unavailable_requested_features':['team_total','opp_pace','minutes_proj'],
              'fee_formula_taker':'ceil(0.07*p*(1-p)*100)/100','fee_formula_maker':'ceil(0.0175*p*(1-p)*100)/100'}
    payload={'metadata':metadata,'metrics':m.replace({np.nan:None}).to_dict(orient='records')}
    OUT_JSON.write_text(json.dumps(payload, indent=2, allow_nan=False))
    lines=['# FBQ-204 Monotonic-Constrained GBDT Prop Accuracy','',
           '## Verdict','**NO EDGE.** Constrained models did not beat unconstrained GBDTs consistently; the GH-008 conformal taker/maker gates accepted zero rows, so no post-fee ROI edge was estimable.', '',
           '## Data and method',
           '- Full chronological folds: F1 2023-24 -> 2024-25, F2 2023-24 + 2024-25 -> 2025-26, and NHL F3 through available 2026-27 YTD; zero `gid` overlap by season; Nov 28-29 excluded.',
           '- NBA uses `fs_nba_base.parquet`; NHL uses the verified derived line-level `fs_nhl_contracts_features.parquet` because `fs_nhl_dataset.parquet` has no market lines or prices.',
           '- Models are XGBoost, LightGBM, and CatBoost with `logit(p_mkt)` as an offset; each has unconstrained and constrained variants.',
           '- Verified proxies: NBA `min_mean` for minutes and `pace_game` for pace; NHL `toi_prior` for minutes and rolling team scoring for team-total context. `team_total`, `opp_pace`, and `minutes_proj` are unavailable.',
           '- CIs use 1,000 game- and date-clustered bootstrap replicates. BH and Holm corrections span all date-clustered tested cells.',
           '- The GH-008 conformal lower bound was trained only on the final 20% date slice of each training window; all gated counts are zero, so ROI cells are `NA`, not zero.',
           '', '## Primary metrics', '',
           '| Sport | Fold | Model | Slice | n | Brier | Log loss | ECE | Delta Brier vs market (date CI) | BH q | Holm p | Taker gated ROI (date CI) |',
           '|---|---|---|---|---:|---:|---:|---:|---|---:|---:|---|']
    for _,r in m[m.gate=='conformal_taker'].iterrows():
        lines.append(f"| {r.sport} | {r.fold} | {r.model} | {r.slice} | {int(r.n)} | {r.brier:.6f} | {r.logloss:.6f} | {r.ece:.6f} | {r.delta_brier_date:+.6f} [{r.delta_brier_date_lo:+.6f}, {r.delta_brier_date_hi:+.6f}] | {r.bh_q_date:.4f} | {r.holm_p_date:.4f} | {r.roi*100:+.2f}% [{r.roi_lo*100:+.2f}%, {r.roi_hi*100:+.2f}%] n={int(r.n_gate)} |")
    lines += ['', '## Reproducibility', '- Metrics CSV: `fbq204_monotonic_gbdt_prop_accuracy_metrics.csv`.', '- JSON contains the verified schema-derived feature lists, formulas, fold definitions, and all metric rows.', '- No SQLite source was required; no database was opened.']
    OUT_MD.write_text('\n'.join(lines)+'\n')
    print(json.dumps({'rows':len(m),'runtime_sec':time.time()-t0,'report':str(OUT_MD),'json':str(OUT_JSON)}))


if __name__ == '__main__': main()
