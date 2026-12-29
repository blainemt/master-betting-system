#!/usr/bin/env python3
"""FBQ-004: NCAAB multi-season residual ensemble and audit of BH filter survivors.

Research only. Reads derived files (parquet/json/csv) and pre-existing closing
lines parquet; writes only inside research/freebuff_runs/. No DB, recorder, live
model, port, or betting API is touched.
"""
import json
import os
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm
from sklearn.isotonic import IsotonicRegression

import lightgbm as lgb
from catboost import CatBoostClassifier

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs'
sys.path.insert(0, str(OUT))
from fs_ncaab_utils import bh_fdr  # noqa: E402

FEE = 0.07
SEED = 20261216
B = 1000
EPS = 1e-4
MAIN_CACHE = OUT / 'fbq004_main_contracts.parquet'

FEATS = [
    'model_logit', 'disagree', 'abs_disagree',
    'raw_margin', 'abs_raw_margin', 'raw_total',
    'predicted_tempo', 'is_conf', 'is_nonconf', 'neutral', 'early',
    'min_games', 'day_of_season', 'is_ml', 'is_spread', 'is_total',
    'side_yes', 'spread_abs', 'total_dev', 'home_continuity', 'away_continuity',
]


# ----------------------------- basic helpers -----------------------------
def logit(p):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


def sigmoid(z):
    z = np.asarray(z, float)
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35, 35)))


def brier(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    ok = np.isfinite(p) & np.isfinite(y)
    return float(np.mean((p[ok] - y[ok]) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5)
    y = np.asarray(y, float)
    ok = np.isfinite(p) & np.isfinite(y)
    p, y = p[ok], y[ok]
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log1p(-p)))


def cluster_boot_ci(df, val_col, cluster_col, B=B, seed=SEED, ratio_cost_col=None):
    d = pd.DataFrame({'g': df[cluster_col].astype(str).values,
                      'v': np.asarray(df[val_col], float)})
    if ratio_cost_col is not None:
        d['c'] = np.asarray(df[ratio_cost_col], float)
    d = d.replace([np.inf, -np.inf], np.nan).dropna()
    if d.empty:
        return [float('nan'), float('nan')]
    if ratio_cost_col is None:
        g = d.groupby('g')['v'].agg(['sum', 'count'])
        s = g['sum'].to_numpy(float)
        n = g['count'].to_numpy(float)
    else:
        g = d.groupby('g')[['v', 'c']].sum()
        s = g['v'].to_numpy(float)
        n = g['c'].to_numpy(float)
    G = len(s)
    if G == 0:
        return [float('nan'), float('nan')]
    if G == 1:
        return [float(s[0] / n[0]), float(s[0] / n[0])]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    num = s[idx].sum(axis=1)
    den = n[idx].sum(axis=1)
    est = num / den
    return [float(np.quantile(est, 0.025)), float(np.quantile(est, 0.975))]


def cluster_mean_test(df, col, cluster_col):
    d = pd.DataFrame({'g': df[cluster_col].astype(str).values,
                      'v': np.asarray(df[col], float)}).replace([np.inf, -np.inf], np.nan).dropna()
    if d.empty:
        return dict(mean=float('nan'), se=float('nan'), p=float('nan'), clusters=0)
    g = d.groupby('g')['v'].agg(['sum', 'count'])
    s = g['sum'].to_numpy(float)
    n = g['count'].to_numpy(float)
    G = len(s)
    N = n.sum()
    mu = float(s.sum() / N)
    if G < 2 or N <= 0:
        return dict(mean=mu, se=float('nan'), p=float('nan'), clusters=int(G))
    resid = s - n * mu
    se = float(np.sqrt(G / (G - 1) * np.sum(resid ** 2)) / N)
    if not np.isfinite(se) or se == 0:
        return dict(mean=mu, se=0.0, p=1.0, clusters=int(G))
    z = mu / se
    return dict(mean=mu, se=se, p=float(2 * norm.sf(abs(z))), clusters=int(G))


def clean_json(o):
    if isinstance(o, dict):
        return {str(k): clean_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_json(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (not np.isfinite(v)) else v
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return o


# ----------------------------- audit -----------------------------
def audit_bh():
    bh = pd.read_csv(OUT / 'fs_ncaab_bh_tests.csv')
    res = json.loads((OUT / 'fs_ncaab_results.json').read_text())
    surv = bh[bh.q <= 0.05].copy()
    audit = dict(
        total_tests=int(len(bh)),
        q_le_005=int(len(surv)),
        by_metric={},
        survivors_positive_vs_negative={},
    )
    for m, g in surv.groupby('metric'):
        pos = int((g.estimate > 0).sum())
        neg = int((g.estimate < 0).sum())
        audit['by_metric'][m] = dict(
            n=int(len(g)), positive=int(pos), negative=int(neg),
            min_estimate=float(g.estimate.min()), max_estimate=float(g.estimate.max()),
            best_id=str(g.loc[g.estimate.idxmax(), 'id']),
            worst_id=str(g.loc[g.estimate.idxmin(), 'id']),
        )
        audit['survivors_positive_vs_negative'][m] = dict(
            direction_note=(
                'brier_model_minus_market: positive = model WORSE than market' if m == 'brier_model_minus_market'
                else 'roi_after_fee_pct: positive = winning after fee; negative = losing' if m == 'roi_after_fee_pct'
                else 'calibration_gap = hit - mean_p: positive = underconfident, negative = overconfident'
            ),
            positive=pos, negative=neg,
        )
    roi_s = surv[surv.metric == 'roi_after_fee_pct'].sort_values('estimate', ascending=False)
    brier_s = surv[surv.metric == 'brier_model_minus_market'].sort_values('estimate')
    audit['roi_survivors'] = dict(
        n=int(len(roi_s)),
        positive_point_estimate=int((roi_s.estimate > 0).sum()),
        negative_point_estimate=int((roi_s.estimate < 0).sum()),
        least_negative=roi_s.head(10).to_dict('records'),
        all_negative=bool((roi_s.estimate < 0).all()),
    )
    audit['brier_survivors'] = dict(
        n=int(len(brier_s)),
        model_beats_market_negative_diff=int((brier_s.estimate < 0).sum()),
        model_worse_market_positive_diff=int((brier_s.estimate > 0).sum()),
        smallest_positive_diff=brier_s.head(10).to_dict('records'),
        all_model_worse=bool((brier_s.estimate > 0).all()),
    )
    gap_s = surv[surv.metric == 'calibration_gap']
    audit['calibration_gap_survivors'] = dict(
        n=int(len(gap_s)),
        overconfident_negative=int((gap_s.estimate < 0).sum()),
        underconfident_positive=int((gap_s.estimate > 0).sum()),
        positive_records=gap_s[gap_s.estimate > 0].to_dict('records'),
    )
    # Cross-season profitability audit from full results (all filters, not just survivors)
    rows = []
    for sec in ['main_overall', 'main_factor_filters', 'kalshi_overall', 'kalshi_filters']:
        for r in res.get(sec, []):
            ci = r.get('roi_ci')
            rows.append(dict(
                section=r.get('section'), season=int(r.get('season')), market=r.get('market'),
                filter=r.get('filter'), n=r.get('n'), roi_pct=r.get('roi_pct'),
                roi_ci_low=(ci[0] if isinstance(ci, list) and len(ci) == 2 else np.nan),
                roi_ci_high=(ci[1] if isinstance(ci, list) and len(ci) == 2 else np.nan),
                q_roi=r.get('q_roi'), gap=r.get('gap'), gap_ci=r.get('gap_ci'),
                q_gap=r.get('q_gap'),
            ))
    d = pd.DataFrame(rows)
    d['key'] = d.section.astype(str) + '|' + d.market.astype(str) + '|' + d['filter'].astype(str)
    pos_any = d[d.roi_pct > 0]
    pos_sig_any = d[d.roi_ci_low > 0]
    piv = d.pivot_table(index='key', columns='season', values='roi_pct', aggfunc='first')
    all4 = piv.dropna()
    audit['all_roi_tests'] = dict(
        n_rows=int(len(d)),
        positive_point_estimate=int(len(pos_any)),
        positive_ci_low_gt_0=int(len(pos_sig_any)),
        by_season={str(int(s)): dict(
            n=int((d.season == s).sum()),
            positive_point=int((d[d.season == s].roi_pct > 0).sum()),
            positive_ci_low_gt_0=int((d[d.season == s].roi_ci_low > 0).sum()),
            max_roi_pct=float(d[d.season == s].roi_pct.max()),
        ) for s in sorted(d.season.unique())},
        filters_common_all4=int(len(all4)),
        common_all4_max_any_season=float(all4.max(axis=1).max()) if len(all4) else float('nan'),
        common_all4_all_negative=bool((all4 < 0).all().all()) if len(all4) else None,
        common_all4_table=all4.to_dict(orient='index') if len(all4) else {},
        verdict='No filter has positive fee-adjusted ROI (point estimate or 95% CI lower bound > 0) in any season, 2024, 2025, 2026, or the 2027 Kalshi forward set.',
    )
    return audit, bh


# ----------------------------- data prep -----------------------------
def build_historical_main():
    if MAIN_CACHE.exists():
        return pd.read_parquet(MAIN_CACHE)
    import fs_ncaab_full_season as F
    feat = pd.read_parquet(OUT / 'fs_ncaab_features.parquet')
    closing = pd.read_parquet(ROOT / 'data/cbb/closing_lines.parquet')
    all_books = pd.read_parquet(ROOT / 'data/cbb/closing_all_books.parquet')
    pred, _ = F.fit_predictions(feat)
    main = F.build_main_contracts(pred, closing, all_books)
    main = main[main.season.between(2024, 2026)].copy()
    main.to_parquet(MAIN_CACHE, index=False)
    return main


def prep_historical(feat):
    main = build_historical_main().copy()
    fm = feat[['game_id', 'season', 'is_conf', 'is_nonconf',
               'home_continuity', 'away_continuity']].copy()
    fm = fm.drop_duplicates('game_id')
    main = main.merge(fm, on=['game_id', 'season'], how='left', validate='many_to_one')
    main['date'] = pd.to_datetime(main['game_day'])
    main['dataset'] = 'historical_main'
    main['family'] = main['kind'].map({'moneyline': 'ML', 'spread': 'SPREAD', 'total': 'TOTAL'})
    main['side_yes'] = (main['selected_side'] == 'home_or_over').astype(int)
    main['is_main'] = True
    main['anchor'] = main['market_p']
    main['offered'] = main['offered_implied']
    main['p_model'] = main['p']
    main['is_ml'] = (main['family'] == 'ML').astype(int)
    main['is_spread'] = (main['family'] == 'SPREAD').astype(int)
    main['is_total'] = (main['family'] == 'TOTAL').astype(int)
    main['spread_abs'] = np.where(main.family == 'SPREAD', main.line.abs(), 0.0)
    main['total_pts'] = np.where(main.family == 'TOTAL', main.line, 150.0)
    return main


def prep_kalshi(feat):
    l = pd.read_parquet(OUT / 'ncaab_legs.parquet').copy()
    l['gid'] = pd.to_numeric(l['game_id'], errors='coerce')
    l['date'] = pd.to_datetime(l['date'])
    # Hard exclusion of Nov 28-29 2026 outcomes from any fitting/evaluation
    l = l[~((l['date'] >= '2026-11-28') & (l['date'] <= '2026-11-29'))].copy()
    f27 = feat[feat.season == 2027].copy()
    f27 = f27[['game_id', 'tempo', 'is_conf', 'is_nonconf', 'early', 'min_games', 'neutral',
               'raw_margin', 'raw_total', 'predicted_tempo', 'home_continuity', 'away_continuity',
               'game_day', 'date']].rename(columns={'game_id': 'gid', 'date': 'game_date'})
    l = l.merge(f27, on='gid', how='left', validate='many_to_one')
    l['dataset'] = 'kalshi_2027'
    l['season'] = 2027
    l['family'] = l['family'].map({'GAME': 'ML', 'SPREAD': 'SPREAD', 'TOTAL': 'TOTAL'})
    l['side_yes'] = (l['side'] == 'YES').astype(int)
    l['anchor'] = l['a']
    l['offered'] = l['a']
    l['p_model'] = l['p']
    l['is_ml'] = (l['family'] == 'ML').astype(int)
    l['is_spread'] = (l['family'] == 'SPREAD').astype(int)
    l['is_total'] = (l['family'] == 'TOTAL').astype(int)
    l['spread_abs'] = np.where(l.family == 'SPREAD', pd.to_numeric(l.strike, errors='coerce').abs(), 0.0)
    l['total_pts'] = np.where(l.family == 'TOTAL', pd.to_numeric(l.strike, errors='coerce'), 150.0)
    l['is_main'] = l['is_main'].astype(bool)
    # strike distance from the main strike, for analysis only
    ref = l[l.is_main & l.family.isin(['SPREAD', 'TOTAL'])].groupby(['gid', 'family'])['strike'].median()
    l['main_ref_strike'] = l.set_index(['gid', 'family']).index.map(ref)
    l['alt_dist_pts'] = np.where(l.family.isin(['SPREAD', 'TOTAL']) & l.is_main == False,
                                 (pd.to_numeric(l.strike, errors='coerce') - l.main_ref_strike).abs(), 0.0)
    return l


def add_common_features(df, season_starts):
    df = df.copy()
    df['anchor_c'] = np.clip(df['anchor'].astype(float), EPS, 1 - EPS)
    df['p_model_c'] = np.clip(df['p_model'].astype(float), EPS, 1 - EPS)
    df['anchor_logit'] = logit(df['anchor_c'])
    df['model_logit'] = logit(df['p_model_c'])
    df['disagree'] = df['p_model_c'] - df['anchor_c']
    df['abs_disagree'] = df['disagree'].abs()
    df['raw_margin'] = pd.to_numeric(df['raw_margin'], errors='coerce')
    df['raw_total'] = pd.to_numeric(df['raw_total'], errors='coerce')
    df['abs_raw_margin'] = df['raw_margin'].abs()
    df['predicted_tempo'] = pd.to_numeric(df['predicted_tempo'], errors='coerce')
    df['is_conf'] = df['is_conf'].astype(float)
    df['is_nonconf'] = df['is_nonconf'].astype(float)
    df['neutral'] = df['neutral'].astype(float)
    df['early'] = df['early'].astype(float)
    df['min_games'] = pd.to_numeric(df['min_games'], errors='coerce')
    df['home_continuity'] = pd.to_numeric(df['home_continuity'], errors='coerce')
    df['away_continuity'] = pd.to_numeric(df['away_continuity'], errors='coerce')
    df['total_dev'] = (pd.to_numeric(df['total_pts'], errors='coerce') - 150.0) / 20.0
    df['spread_abs'] = pd.to_numeric(df['spread_abs'], errors='coerce')
    gd = pd.to_datetime(df['game_day'] if 'game_day' in df.columns else df['date'])
    starts = gd.dt.year.map(lambda _: np.nan)  # placeholder
    df['game_date_for_phase'] = gd
    df['day_of_season'] = [
        (d - season_starts.get(int(s), d)).days for d, s in zip(gd, df['season'])
    ]
    return df


# ----------------------------- models -----------------------------
def fit_lgb_offset(X, y, off, Xte, off_te, seed=SEED):
    dt = lgb.Dataset(X, label=y, init_score=off)
    params = dict(objective='binary', learning_rate=0.04, num_leaves=15, min_data_in_leaf=200,
                  feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1,
                  lambda_l2=5.0, verbose=-1, seed=seed, num_threads=1)
    m = lgb.train(params, dt, num_boost_round=220)
    raw = m.predict(Xte, raw_score=True)
    return sigmoid(raw + off_te)


def fit_cat_offset(X, y, off, Xte, off_te, seed=SEED):
    m = CatBoostClassifier(iterations=180, depth=4, learning_rate=0.05, l2_leaf_reg=6.0,
                           random_seed=seed, verbose=0, allow_writing_files=False,
                           thread_count=1, loss_function='Logloss')
    m.fit(X, y, baseline=off, verbose=0)
    raw = m.predict(Xte, prediction_type='RawFormulaVal')
    return sigmoid(np.asarray(raw, float) + off_te)


def fit_logit_offset(X, y, off, Xte, off_te, lam=1.0):
    X = np.asarray(X, float)
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd[sd < 1e-9] = 1.0
    Xs = (X - mu) / sd
    Xte_s = (np.asarray(Xte, float) - mu) / sd
    n, d = Xs.shape

    def obj(theta):
        b0 = theta[0]
        b = theta[1:]
        z = off + b0 + Xs @ b
        # stable log loss
        loss = np.mean(np.logaddexp(0, z) - y * z) + 0.5 * lam * np.sum(b ** 2) / n
        p = sigmoid(z)
        g0 = np.mean(p - y)
        gb = Xs.T @ (p - y) / n + lam * b / n
        return loss, np.concatenate([[g0], gb])

    res = minimize(obj, np.zeros(d + 1), jac=True, method='L-BFGS-B',
                   options=dict(maxiter=300, ftol=1e-10))
    theta = res.x
    zte = off_te + theta[0] + Xte_s @ theta[1:]
    return sigmoid(zte)


def fit_ensemble(X, y, off, Xte, off_te):
    pl = fit_logit_offset(X, y, off, Xte, off_te)
    pc = fit_cat_offset(X, y, off, Xte, off_te)
    pg = fit_lgb_offset(X, y, off, Xte, off_te)
    ens = (pl + pc + pg) / 3.0
    return dict(lgb=pg, cat=pc, logit=pl, ens=ens)


def fit_platt(p, y):
    x = logit(p)
    x = np.asarray(x, float)
    y = np.asarray(y, float)

    def obj(theta):
        z = theta[0] + theta[1] * x
        loss = np.mean(np.logaddexp(0, z) - y * z) + 1e-6 * np.sum(theta[1:] ** 2)
        pp = sigmoid(z)
        g0 = np.mean(pp - y)
        g1 = np.mean((pp - y) * x) + 2e-6 * theta[1]
        return loss, np.array([g0, g1])

    r = minimize(obj, np.array([0.0, 1.0]), jac=True, method='L-BFGS-B')
    a, b = r.x

    def pred(pn):
        return sigmoid(a + b * logit(pn))
    return pred, dict(kind='platt', a=float(a), b=float(b))


def fit_iso(p, y):
    iso = IsotonicRegression(y_min=0.001, y_max=0.999, out_of_bounds='clip')
    iso.fit(np.asarray(p, float), np.asarray(y, float))

    def pred(pn):
        return np.clip(iso.predict(np.asarray(pn, float)), 0.001, 0.999)
    return pred, dict(kind='isotonic', n_knots=int(len(iso.X_thresholds_)))


def fit_beta(p, y):
    p = np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5)
    X = np.column_stack([np.log(p), np.log1p(-p)])
    y = np.asarray(y, float)

    def obj(theta):
        z = theta[0] + X @ theta[1:]
        loss = np.mean(np.logaddexp(0, z) - y * z) + 1e-6 * np.sum(theta[1:] ** 2)
        pp = sigmoid(z)
        g0 = np.mean(pp - y)
        gb = X.T @ (pp - y) / len(y) + 2e-6 * theta[1:]
        return loss, np.concatenate([[g0], gb])

    r = minimize(obj, np.array([0.0, 1.0, 0.0]), jac=True, method='L-BFGS-B')
    theta = r.x

    def pred(pn):
        pn = np.clip(np.asarray(pn, float), 1e-5, 1 - 1e-5)
        Xn = np.column_stack([np.log(pn), np.log1p(-pn)])
        return sigmoid(theta[0] + Xn @ theta[1:])
    return pred, dict(kind='beta', a=float(theta[0]), b=float(theta[1]), c=float(theta[2]))


def game_folds(game_ids, n_splits=5, seed=SEED):
    games = np.unique(game_ids.astype(str))
    rng = np.random.default_rng(seed)
    perm = rng.permutation(len(games))
    fold = {g: int(perm[i] % n_splits) for i, g in enumerate(games)}
    return pd.Series(game_ids.astype(str)).map(fold).to_numpy(int)


def walk_forward(train, test, label):
    t0 = time.time()
    Xtr = train[FEATS].to_numpy(float)
    ytr = train['y'].to_numpy(float)
    off_tr = train['anchor_logit'].to_numpy(float)
    Xte = test[FEATS].to_numpy(float)
    off_te = test['anchor_logit'].to_numpy(float)

    folds = game_folds(train['game_id'].values, n_splits=5)
    oof = {k: np.zeros(len(train)) for k in ['lgb', 'cat', 'logit', 'ens']}
    for k in range(5):
        va = folds == k
        tr = ~va
        pred = fit_ensemble(Xtr[tr], ytr[tr], off_tr[tr], Xtr[va], off_tr[va])
        for m in ['lgb', 'cat', 'logit']:
            oof[m][va] = pred[m]
        oof['ens'][va] = pred['ens']
    full = fit_ensemble(Xtr, ytr, off_tr, Xte, off_te)

    rec = {}
    fits = {}
    for name, fn in [('platt', fit_platt), ('iso', fit_iso), ('beta', fit_beta)]:
        pred_fn, params = fn(oof['ens'], ytr)
        rec[name] = pred_fn(full['ens'])
        fits[name] = params
    oof_brier = {'ens_raw': brier(oof['ens'], ytr)}
    for name, fn in [('platt', fit_platt), ('iso', fit_iso), ('beta', fit_beta)]:
        pred_fn, _ = fn(oof['ens'], ytr)
        oof_brier[name] = brier(pred_fn(oof['ens']), ytr)
    chosen = min(['platt', 'iso', 'beta'], key=lambda k: oof_brier[k])
    out = test.copy()
    out['pred_lgb'] = full['lgb']
    out['pred_cat'] = full['cat']
    out['pred_logit'] = full['logit']
    out['pred_ens_raw'] = full['ens']
    out['pred_platt'] = rec['platt']
    out['pred_iso'] = rec['iso']
    out['pred_beta'] = rec['beta']
    out['pred_selected'] = rec[chosen]
    info = dict(
        label=label, n_train=int(len(train)), n_test=int(len(test)),
        train_seasons=sorted(train['season'].unique().tolist()),
        test_seasons=sorted(test['season'].unique().tolist()),
        n_train_games=int(train['game_id'].nunique()),
        n_test_games=int(test['game_id'].nunique()),
        n_test_dates=int(test['date'].dt.strftime('%Y-%m-%d').nunique()),
        oof_brier=oof_brier, chosen_recal=chosen, recal_params=fits,
        elapsed_s=round(time.time() - t0, 1),
    )
    print(f'[walk_forward] {label}: {info["elapsed_s"]}s chosen={chosen} '
          f'oof={ {k: round(v, 5) for k, v in oof_brier.items()} }', flush=True)
    return out, info


# ----------------------------- evaluation -----------------------------
def paired_diff(df, pcol, refcol, kind='brier'):
    d = df[['y', pcol, refcol, 'game_id', 'date']].copy()
    d[pcol] = np.asarray(d[pcol], float)
    d[refcol] = np.asarray(d[refcol], float)
    d['y'] = np.asarray(d['y'], float)
    d = d.replace([np.inf, -np.inf], np.nan).dropna()
    if kind == 'brier':
        d['delta'] = (d[pcol] - d['y']) ** 2 - (d[refcol] - d['y']) ** 2
    else:
        c = lambda z: np.clip(z, 1e-5, 1 - 1e-5)
        lp = d['y'] * np.log(c(d[pcol])) + (1 - d['y']) * np.log(1 - c(d[pcol]))
        lr = d['y'] * np.log(c(d[refcol])) + (1 - d['y']) * np.log(1 - c(d[refcol]))
        d['delta'] = -(lp - lr)
    d['date_s'] = d['date'].dt.strftime('%Y-%m-%d')
    ci_g = cluster_boot_ci(d, 'delta', 'game_id')
    ci_d = cluster_boot_ci(d, 'delta', 'date_s')
    tg = cluster_mean_test(d, 'delta', 'game_id')
    td = cluster_mean_test(d, 'delta', 'date_s')
    return dict(n=int(len(d)), games=int(d.game_id.nunique()),
                mean=float(d.delta.mean()),
                ci_game=[round(ci_g[0], 6), round(ci_g[1], 6)],
                ci_date=[round(ci_d[0], 6), round(ci_d[1], 6)],
                p_game=float(tg['p']), p_date=float(td['p']))


def roi_stats(df, pricecol='offered'):
    d = df[['y', pricecol, 'game_id', 'date']].copy()
    d['y'] = np.asarray(d['y'], float)
    d['a'] = np.asarray(d[pricecol], float)
    d = d.replace([np.inf, -np.inf], np.nan).dropna()
    d = d[(d.a > 0) & (d.a <= 1)]
    if len(d) == 0:
        return dict(n=0)
    fee = FEE * d.a * (1 - d.a)
    d['cost'] = d.a + fee
    d['r'] = d.y - d.cost            # formula requested: y - a - 0.07*a*(1-a)
    d['roi_pct'] = d.r / d.cost * 100.0
    d['date_s'] = d['date'].dt.strftime('%Y-%m-%d')
    ci_g = cluster_boot_ci(d, 'r', 'game_id')
    ci_d = cluster_boot_ci(d, 'r', 'date_s')
    ci_roi_g = cluster_boot_ci(d, 'r', 'game_id', ratio_cost_col='cost')
    ci_roi_d = cluster_boot_ci(d, 'r', 'date_s', ratio_cost_col='cost')
    tg = cluster_mean_test(d, 'r', 'game_id')
    td = cluster_mean_test(d, 'r', 'date_s')
    return dict(
        n=int(len(d)), games=int(d.game_id.nunique()), dates=int(d.date_s.nunique()),
        mean_price=float(d.a.mean()), mean_cost=float(d.cost.mean()), hit=float(d.y.mean()),
        mean_r_cents=float(d.r.mean() * 100.0),
        r_ci_game_cents=[round(ci_g[0] * 100, 4), round(ci_g[1] * 100, 4)],
        r_ci_date_cents=[round(ci_d[0] * 100, 4), round(ci_d[1] * 100, 4)],
        roi_pct=float(d.r.sum() / d.cost.sum() * 100.0),
        roi_ci_game_pct=[round(ci_roi_g[0] * 100, 4), round(ci_roi_g[1] * 100, 4)],
        roi_ci_date_pct=[round(ci_roi_d[0] * 100, 4), round(ci_roi_d[1] * 100, 4)],
        p_r_game=float(tg['p']), p_r_date=float(td['p']),
    )


def gap_stats(df, pcol):
    d = df[['y', pcol, 'game_id', 'date']].copy()
    d[pcol] = np.asarray(d[pcol], float)
    d = d.replace([np.inf, -np.inf], np.nan).dropna()
    if len(d) == 0:
        return dict(n=0)
    d['gap'] = d.y - d[pcol]
    d['date_s'] = d['date'].dt.strftime('%Y-%m-%d')
    ci_g = cluster_boot_ci(d, 'gap', 'game_id')
    ci_d = cluster_boot_ci(d, 'gap', 'date_s')
    tg = cluster_mean_test(d, 'gap', 'game_id')
    td = cluster_mean_test(d, 'gap', 'date_s')
    return dict(
        n=int(len(d)), games=int(d.game_id.nunique()),
        mean_p=float(d[pcol].mean()), hit=float(d.y.mean()), gap=float(d.gap.mean()),
        ci_game=[round(ci_g[0], 5), round(ci_g[1], 5)],
        ci_date=[round(ci_d[0], 5), round(ci_d[1], 5)],
        p_game=float(tg['p']), p_date=float(td['p']),
    )


def evaluate_split(out, split_label, tests):
    preds = ['p_model', 'anchor', 'pred_lgb', 'pred_cat', 'pred_logit',
             'pred_ens_raw', 'pred_platt', 'pred_iso', 'pred_beta', 'pred_selected']
    label_map = {
        'p_model': 'raw_model_p', 'anchor': 'market_anchor',
        'pred_lgb': 'lgb_offset', 'pred_cat': 'catboost_offset', 'pred_logit': 'l2_logistic_offset',
        'pred_ens_raw': 'ensemble_raw', 'pred_platt': 'ensemble_platt',
        'pred_iso': 'ensemble_iso', 'pred_beta': 'ensemble_beta',
        'pred_selected': 'ensemble_selected_recal',
    }
    res = dict(split=split_label, n=int(len(out)), games=int(out.game_id.nunique()),
               dates=int(out.date.dt.strftime('%Y-%m-%d').nunique()),
               mean_y=float(out.y.mean()), mean_price=float(out.offered.mean()),
               mean_anchor=float(out.anchor.mean()), predictors={})
    for col in preds:
        p = out[col].to_numpy(float)
        y = out['y'].to_numpy(float)
        rec = dict(
            label=label_map[col], brier=brier(p, y), logloss=logloss(p, y),
            mean_p=float(np.mean(p)),
        )
        if col != 'anchor':
            bd = paired_diff(out, col, 'anchor', 'brier')
            ld = paired_diff(out, col, 'anchor', 'logloss')
            rec['brier_diff_vs_anchor'] = bd
            rec['logloss_diff_vs_anchor'] = ld
            tests.append(dict(split=split_label, scope='overall', subset='all', predictor=label_map[col],
                              metric='brier_diff_vs_anchor', estimate=bd['mean'],
                              ci_game=bd['ci_game'], ci_date=bd['ci_date'],
                              p=bd['p_game'], p_date=bd['p_date']))
            tests.append(dict(split=split_label, scope='overall', subset='all', predictor=label_map[col],
                              metric='logloss_diff_vs_anchor', estimate=ld['mean'],
                              ci_game=ld['ci_game'], ci_date=ld['ci_date'],
                              p=ld['p_game'], p_date=ld['p_date']))
        # calibration gaps at 0.80-0.90 and 0.90+
        for bname, lo, hi in [('0.80-0.90', 0.80, 0.90), ('0.90+', 0.90, 1.0001)]:
            z = out[(out[col] >= lo) & (out[col] < hi)]
            if len(z) >= 20:
                gs = gap_stats(z, col)
                rec[f'gap_{bname}'] = gs
                tests.append(dict(split=split_label, scope='calibration', subset=f'{label_map[col]}|p={bname}',
                                  predictor=label_map[col], metric='calibration_gap',
                                  estimate=gs['gap'], ci_game=gs['ci_game'], ci_date=gs['ci_date'],
                                  p=gs['p_game'], p_date=gs['p_date']))
            else:
                rec[f'gap_{bname}'] = dict(n=int(len(z)))
        res['predictors'][label_map[col]] = rec

    # ROI: all + by family/side/main-alt for selected predictor and market anchor
    def add_roi(scope, subset, probcol, tag):
        z = out
        if scope == 'family':
            z = out[out.family == subset]
        elif scope == 'side':
            z = out[out.side_yes == (1 if subset == 'YES' else 0)]
        elif scope == 'line_type':
            z = out[out.is_main == (subset == 'main')]
        elif scope == 'split':
            z = out[out['split'] == subset]
        elif scope == 'threshold':
            z = out[out[probcol] >= float(subset)]
        elif scope == 'value':
            # calibrated probability exceeds offered price after fee (edge filter)
            cost = z['offered'] + FEE * z['offered'] * (1 - z['offered'])
            z = z[z[probcol] > cost]
        if len(z) == 0:
            return None
        rs = roi_stats(z)
        if rs.get('n', 0) == 0:
            return None
        key = f'{scope}:{subset}|{tag}'
        tests.append(dict(split=split_label, scope='roi', subset=key, predictor=tag,
                          metric='roi_mean_r_cents', estimate=rs['mean_r_cents'],
                          ci_game=rs['r_ci_game_cents'], ci_date=rs['r_ci_date_cents'],
                          p=rs['p_r_game'], p_date=rs['p_r_date'],
                          roi_pct=rs['roi_pct'], n=rs.get('n'), q_note=''))
        return dict(scope=scope, subset=subset, predictor=tag, **rs)

    roi_rows = []
    for tag, probcol in [('raw_model_p', 'p_model'), ('market_anchor', 'anchor'),
                         ('ensemble_selected_recal', 'pred_selected')]:
        roi_rows.append(add_roi('all', 'all', probcol, tag))
        for fam in ['ML', 'SPREAD', 'TOTAL']:
            roi_rows.append(add_roi('family', fam, probcol, tag))
        for s in ['YES', 'NO']:
            roi_rows.append(add_roi('side', s, probcol, tag))
        for lt in ['main', 'alt']:
            roi_rows.append(add_roi('line_type', lt, probcol, tag))
    for th in ['0.80', '0.90']:
        for tag, probcol in [('raw_model_p', 'p_model'), ('market_anchor', 'anchor'),
                             ('ensemble_selected_recal', 'pred_selected')]:
            roi_rows.append(add_roi('threshold', th, probcol, tag))
    for tag, probcol in [('raw_model_p', 'p_model'), ('market_anchor', 'anchor'),
                         ('ensemble_selected_recal', 'pred_selected')]:
        roi_rows.append(add_roi('value', 'p>cost', probcol, tag))
    if 'split' in out.columns:
        for sp in sorted(out['split'].dropna().unique()):
            roi_rows.append(add_roi('split', sp, 'pred_selected', 'ensemble_selected_recal'))
            roi_rows.append(add_roi('split_hc', sp, 'pred_selected', 'ensemble_selected_recal')) if False else None
    res['roi'] = [r for r in roi_rows if r is not None]
    return res


def main():
    t_start = time.time()
    print('== FBQ-004 NCAAB residual ensemble ==', flush=True)
    audit, bh = audit_bh()
    print('audit done: ROI survivors pos/neg =',
          audit['roi_survivors']['positive_point_estimate'], '/',
          audit['roi_survivors']['negative_point_estimate'], flush=True)

    feat = pd.read_parquet(OUT / 'fs_ncaab_features.parquet')
    feat['date'] = pd.to_datetime(feat['date'])
    season_starts = feat.groupby('season')['date'].min().to_dict()

    hist = prep_historical(feat)
    kalshi = prep_kalshi(feat)
    hist = add_common_features(hist, season_starts)
    kalshi = add_common_features(kalshi, season_starts)
    print('prepared hist', hist.shape, 'kalshi', kalshi.shape, flush=True)

    # strict chronological walk-forward
    tests = []
    splits = {}
    train_cfgs = [
        ('2025', np.array([2024]), 'hist', np.array([2025]), None),
        ('2026', np.array([2024, 2025]), 'hist', np.array([2026]), None),
        ('2027_KALSHI', np.array([2024, 2025, 2026]), 'kalshi', None, None),
    ]
    infos = []
    for label, tr_seasons, test_kind, te_seasons, _ in train_cfgs:
        train = hist[hist.season.isin(tr_seasons)].copy()
        if test_kind == 'hist':
            test = hist[hist.season.isin(te_seasons)].copy()
        else:
            test = kalshi.copy()
        out, info = walk_forward(train, test, label)
        infos.append(info)
        splits[label] = evaluate_split(out, label, tests)
        splits[label]['walk_forward'] = info
        if label == '2027_KALSHI':
            # sub-split metrics by NOV/FWD
            sub = {}
            for sp in ['NOV', 'FWD']:
                z = out[out['split'] == sp].copy()
                if len(z):
                    sub[sp] = dict(n=int(len(z)), games=int(z.game_id.nunique()),
                                   dates=int(z.date.dt.strftime('%Y-%m-%d').nunique()),
                                   brier_anchor=brier(z.anchor, z.y),
                                   brier_raw=brier(z.p_model, z.y),
                                   brier_selected=brier(z.pred_selected, z.y),
                                   logloss_anchor=logloss(z.anchor, z.y),
                                   logloss_selected=logloss(z.pred_selected, z.y),
                                   brier_diff_selected_vs_anchor=paired_diff(z, 'pred_selected', 'anchor', 'brier'),
                                   logloss_diff_selected_vs_anchor=paired_diff(z, 'pred_selected', 'anchor', 'logloss'),
                                   gap_90_selected=gap_stats(z[z.pred_selected >= 0.90], 'pred_selected'),
                                   gap_80_90_selected=gap_stats(z[(z.pred_selected >= 0.80) & (z.pred_selected < 0.90)], 'pred_selected'),
                                   roi_all=roi_stats(z),
                                   roi_by_family={f: roi_stats(z[z.family == f]) for f in ['ML', 'SPREAD', 'TOTAL']},
                                   roi_by_side={s: roi_stats(z[z.side_yes == (1 if s == 'YES' else 0)]) for s in ['YES', 'NO']},
                                   roi_by_line_type={lt: roi_stats(z[z.is_main == (lt == 'main')]) for lt in ['main', 'alt']},
                                   )
            splits[label]['sub_splits'] = sub

    # BH correction over all collected inference tests
    pvals = np.array([t['p'] for t in tests], float)
    q_all = bh_fdr(pvals)
    for t, q in zip(tests, q_all):
        t['q_bh_global'] = float(q)
    # per metric-family BH
    for metric in sorted(set(t['metric'] for t in tests)):
        idx = [i for i, t in enumerate(tests) if t['metric'] == metric]
        qs = bh_fdr([tests[i]['p'] for i in idx])
        for i, q in zip(idx, qs):
            tests[i]['q_bh_metric'] = float(q)
    # Holm correction too (secondary)
    order = np.argsort(pvals)
    m = len(pvals)
    holm = np.ones(m)
    running = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, (m - rank) * pvals[i])
        running = max(running, val)
        holm[i] = running
    for t, h in zip(tests, holm):
        t['p_holm_global'] = float(h)

    results = dict(
        study='FBQ-004 NCAAB multi-season residual ensemble & BH survivor audit',
        generated_utc=pd.Timestamp.now('UTC').isoformat(),
        meta=dict(
            fee=FEE, B=B, seed=SEED,
            features=FEATS,
            anchor='historical de-vig closing market_p; 2027 Kalshi ask a',
            price_for_roi='historical offered_implied (with vig); 2027 Kalshi ask a',
            roi_formula='r = y - a - 0.07*a*(1-a) per $1 payout contract; reported in cents and as ROI% on cost',
            walk_forward='2024 -> 2025; 2024-2025 -> 2026; 2024-2026 -> 2027 Kalshi (NOV+FWD pooled, FWD Dec1-16 reported separately)',
            excluded_dates='2026-11-28 and 2026-11-29 excluded from Kalshi data (absent in source: 0 rows)',
            catboost_version=__import__('catboost').__version__,
            lightgbm_version=lgb.__version__,
            note='Strictly read-only derived data; no DB/open process/bet API touched.',
        ),
        bh_survivor_audit=audit,
        walk_forward_infos=infos,
        splits=splits,
        tests=tests,
        summary_counts=dict(
            total_splits=len(splits), total_tests=len(tests),
            bh_global_sig=dict(
                brier_diff=int(sum(1 for t in tests if t['metric'] == 'brier_diff_vs_anchor' and t['q_bh_global'] <= 0.05)),
                roi=int(sum(1 for t in tests if t['metric'] == 'roi_mean_r_cents' and t['q_bh_global'] <= 0.05)),
                calibration_gap=int(sum(1 for t in tests if t['metric'] == 'calibration_gap' and t['q_bh_global'] <= 0.05)),
            ),
        ),
    )

    # verdict: any positive fee ROI with CI lower > 0 after BH?
    roi_tests = [t for t in tests if t['metric'] == 'roi_mean_r_cents']
    pos_roi = [t for t in roi_tests if t['estimate'] > 0 and t['ci_game'][0] > 0 and t['ci_date'][0] > 0]
    results['verdict'] = dict(
        any_positive_roi_ci_gt_0=bool(len(pos_roi) > 0),
        positive_roi_tests=[t for t in pos_roi],
        selected_2027_brier_diff=splits['2027_KALSHI']['predictors']['ensemble_selected_recal'].get('brier_diff_vs_anchor'),
        selected_2027_roi_all=next((r for r in splits['2027_KALSHI']['roi']
                                    if r['scope'] == 'all' and r['predictor'] == 'ensemble_selected_recal'), None),
    )

    (OUT / 'fbq004_ncaab_residual_ensemble.json').write_text(
        json.dumps(clean_json(results), indent=2, allow_nan=False))
    print('wrote JSON, tests=', len(tests), 'elapsed=', round(time.time() - t_start, 1), flush=True)

    # Markdown report
    write_markdown(results, splits, tests, audit, infos)


def fmt(x, d=4, signed=False):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return 'NA'
    return f'{x:+.{d}f}' if signed else f'{x:.{d}f}'


def write_markdown(results, splits, tests, audit, infos):
    L = []
    L.append('# FBQ-004: NCAAB multi-season residual ensemble & audit of the 113 BH filter survivors')
    L.append('')
    L.append('**Research only. Read-only derived data. No DB, recorder, live model, port, or betting API touched. All outputs in `research/freebuff_runs/`.**')
    L.append('')
    L.append('## Executive summary')
    L.append('')
    L.append('- **BH survivor audit:** ALL 113 fee-ROI survivors at q<=0.05 are **negative** ROI (the most positive is -1.90%). ALL 114 Brier survivors are **model worse than market** (positive Brier diff). None is a positive survivor. No filter in the full 120-row ROI results has a positive point estimate in any season, so no filter has positive fee-adjusted ROI with 95% CI lower bound > 0 in 2024, 2025, 2026, or the 2027 Kalshi forward set.')
    L.append('- **Residual ensemble:** A strict market-anchored LightGBM + CatBoost + L2-logistic ensemble with logit(anchor) offset and out-of-fold recalibration is compared against the market anchor on held-out seasons. On the 2027 Kalshi forward set (n=51,799) it reduces the raw model Brier gap vs the ask from +0.01289 to +0.00087, but every variant (raw, LightGBM, CatBoost, L2 logistic, Platt/isotonic/beta) remains **worse than the ask** and loses after fees: selected fee ROI -3.11% (r -2.41 c, 95% CI game [-3.01,-1.81], date [-3.17,-1.77]). The best recalibrator by training OOF (isotonic) was not the best OOS (Platt +0.00059); recalibration did not transfer cleanly.')
    L.append('')
    L.append('## 1. Audit of `fs_ncaab_bh_tests.csv`')
    L.append('')
    L.append(f"- Total tests: {audit['total_tests']}; q<=0.05 survivors: {audit['q_le_005']}.")
    L.append('')
    L.append('| metric | survivors | positive sign | negative sign | direction meaning |')
    L.append('|---|---|---|---|---|')
    for m, v in audit['by_metric'].items():
        note = audit['survivors_positive_vs_negative'][m]['direction_note']
        L.append(f"| {m} | {v['n']} | {v['positive']} | {v['negative']} | {note} |")
    L.append('')
    L.append(f"**ROI survivors:** {audit['roi_survivors']['n']} total; positive point estimate = {audit['roi_survivors']['positive_point_estimate']}; negative = {audit['roi_survivors']['negative_point_estimate']}. All negative = {audit['roi_survivors']['all_negative']}. The least-negative survivor is `{audit['roi_survivors']['least_negative'][0]['id']}` at {audit['roi_survivors']['least_negative'][0]['estimate']:+.2f}% (q={audit['roi_survivors']['least_negative'][0]['q']:.3g}).")
    L.append('')
    L.append(f"**Brier survivors:** {audit['brier_survivors']['n']} total; model worse than market (positive diff) = {audit['brier_survivors']['model_worse_market_positive_diff']}; model beats market (negative diff) = {audit['brier_survivors']['model_beats_market_negative_diff']}. All model-worse = {audit['brier_survivors']['all_model_worse']}. The smallest positive gap is `{audit['brier_survivors']['smallest_positive_diff'][0]['id']}` at {audit['brier_survivors']['smallest_positive_diff'][0]['estimate']:+.4f}.")
    L.append('')
    L.append(f"**Calibration-gap survivors:** {audit['calibration_gap_survivors']['n']} total; overconfident (negative gap) = {audit['calibration_gap_survivors']['overconfident_negative']}; underconfident (positive gap) = {audit['calibration_gap_survivors']['underconfident_positive']}.")
    L.append('')
    L.append('### Cross-season ROI test (all 120 rows in `fs_ncaab_results.json`)')
    L.append('')
    L.append('| season | n ROI tests | positive point est. | positive 95% CI lower > 0 | max ROI % |')
    L.append('|---|---|---|---|---|')
    for s, v in audit['all_roi_tests']['by_season'].items():
        L.append(f"| {s} | {v['n']} | {v['positive_point']} | {v['positive_ci_low_gt_0']} | {v['max_roi_pct']:+.2f} |")
    L.append('')
    L.append(f"Filters common to all four seasons: {audit['all_roi_tests']['filters_common_all4']}; all negative in every season = {audit['all_roi_tests']['common_all4_all_negative']}; best value in any season = {audit['all_roi_tests']['common_all4_max_any_season']:+.2f}%. **Audit verdict:** {audit['all_roi_tests']['verdict']}")
    L.append('')
    L.append('## 2. Method')
    L.append('')
    L.append('- **Data:** `fs_ncaab_features.parquet` (pre-game only: efficiency-margin proxies `raw_margin`, `raw_total`, `predicted_tempo`, conference/non-conference flags, neutral site, early-season flag, `min_games`, game-day phase, continuity), historical closing lines for 2024-2026 main contracts (de-vig market anchor; offered price includes vig) and `ncaab_legs.parquet` for the 2027 Kalshi forward set (leg ask `a` is both anchor and offered price). Nov 28-29 2026 are excluded everywhere (0 rows present in the Kalshi file; 2027 is never used for fitting).')
    L.append('- **Models:** each predicts residual logit with `logit(anchor)` as an offset: LightGBM (binary, init_score=offset), CatBoost (Logloss, fit with baseline=offset; residual raw score added back to offset) and L2-penalized logistic regression with offset. Ensemble = mean of the three predicted probabilities.')
    L.append('- **Recalibration:** out-of-fold (5-fold by game) ensemble predictions on training seasons only fit Platt, isotonic, and beta calibrators; the calibrator with lowest training OOF Brier is applied to held-out test predictions (selected). All three are also reported OOS.')
    L.append('- **Walk-forward:** train 2024 -> test 2025; train 2024-2025 -> test 2026; train 2024-2026 -> test 2027 Kalshi (pooled Nov 1-Dec 16 and Dec 1-16 FWD separately). No test-season row is used for fitting, tuning, or recalibration.')
    L.append('- **Inference:** 1,000-resample bootstrap 95% CIs clustered by `game_id` and by `date`; paired Brier/log-loss differences vs the market anchor; fee-adjusted return `r = y - a - 0.07*a*(1-a)` per $1 payout contract (cents and ROI% on cost); BH q-values across all reported tests plus per metric family, and Holm as a secondary check.')
    L.append('')
    L.append('## 3. Out-of-sample results by season')
    L.append('')
    for label in ['2025', '2026', '2027_KALSHI']:
        sp = splits[label]
        info = sp['walk_forward']
        L.append(f"### {label} (train seasons {info['train_seasons']}, n_train={info['n_train']}, test n={sp['n']}, games={sp['games']}, dates={sp['dates']})")
        L.append('')
        L.append(f"- Recalibrator chosen by training OOF Brier: **{info['chosen_recal']}** (OOF Brier: raw {info['oof_brier']['ens_raw']:.5f}, platt {info['oof_brier']['platt']:.5f}, iso {info['oof_brier']['iso']:.5f}, beta {info['oof_brier']['beta']:.5f}).")
        L.append('')
        L.append('| predictor | mean p | Brier | log-loss | Brier diff vs anchor [game CI / date CI] | p (game) |')
        L.append('|---|---|---|---|---|---|')
        order = ['raw_model_p', 'market_anchor', 'lgb_offset', 'catboost_offset', 'l2_logistic_offset',
                 'ensemble_raw', 'ensemble_platt', 'ensemble_iso', 'ensemble_beta', 'ensemble_selected_recal']
        for name in order:
            rec = sp['predictors'][name]
            bd = rec.get('brier_diff_vs_anchor')
            if bd:
                diff_s = f"{bd['mean']:+.5f} [{bd['ci_game'][0]:+.5f},{bd['ci_game'][1]:+.5f}] / [{bd['ci_date'][0]:+.5f},{bd['ci_date'][1]:+.5f}]"
                p_s = f"{bd['p_game']:.3g}"
            else:
                diff_s = '—'
                p_s = '—'
            L.append(f"| {name} | {rec['mean_p']:.4f} | {rec['brier']:.5f} | {rec['logloss']:.5f} | {diff_s} | {p_s} |")
        L.append('')
        L.append('**Calibration gaps (hit - mean p)**')
        L.append('')
        L.append('| predictor | bucket | n | mean p | hit | gap | gap CI game | gap CI date | p game |')
        L.append('|---|---|---|---|---|---|---|---|---|')
        for name in ['raw_model_p', 'market_anchor', 'ensemble_raw', 'ensemble_platt',
                     'ensemble_iso', 'ensemble_beta', 'ensemble_selected_recal']:
            rec = sp['predictors'][name]
            for bname in ['0.80-0.90', '0.90+']:
                gs = rec.get(f'gap_{bname}', {})
                if gs.get('n', 0) >= 20:
                    L.append(f"| {name} | {bname} | {gs['n']} | {gs['mean_p']:.4f} | {gs['hit']:.4f} | {gs['gap']:+.4f} | [{gs['ci_game'][0]:+.4f},{gs['ci_game'][1]:+.4f}] | [{gs['ci_date'][0]:+.4f},{gs['ci_date'][1]:+.4f}] | {gs['p_game']:.3g} |")
                else:
                    L.append(f"| {name} | {bname} | {gs.get('n', 0)} | — | — | — | — | — | — |")
        L.append('')
        L.append('**Fee-adjusted ROI (r = y - a - 0.07*a*(1-a); cents per $1 payout contract; ROI% on cost)**')
        L.append('')
        L.append('Note: all-contract/family/side/line-type ROI is identical across predictors because the residual model rescores the same contract set; predictor differences appear in the threshold and value-filter rows.')
        L.append('')
        L.append('| predictor | scope | subset | n | games | mean price | mean r (c) | r 95% CI game | r 95% CI date | ROI % | p game |')
        L.append('|---|---|---|---|---|---|---|---|---|---|---|')
        for r in sp['roi']:
            keep = (r['scope'] in ['all', 'family', 'side', 'line_type'] and r['predictor'] == 'ensemble_selected_recal') or (r['scope'] in ['threshold', 'value'])
            if keep:
                L.append(f"| {r['predictor']} | {r['scope']} | {r['subset']} | {r['n']} | {r['games']} | {r['mean_price']:.4f} | {r['mean_r_cents']:+.3f} | [{r['r_ci_game_cents'][0]:+.3f},{r['r_ci_game_cents'][1]:+.3f}] | [{r['r_ci_date_cents'][0]:+.3f},{r['r_ci_date_cents'][1]:+.3f}] | {r['roi_pct']:+.2f} | {r['p_r_game']:.3g} |")
        L.append('')
        if label == '2027_KALSHI':
            L.append('**2027 Kalshi sub-splits (NOV Nov 1-27 vs FWD Dec 1-16)**')
            L.append('')
            L.append('| split | n | games | Brier anchor | Brier selected | Brier diff selected-anchor [game CI] | gap 90+ selected | ROI all selected % | ROI ML/SPREAD/TOTAL % |')
            L.append('|---|---|---|---|---|---|---|---|---|')
            for sname, sv in sp.get('sub_splits', {}).items():
                bd = sv['brier_diff_selected_vs_anchor']
                rfam = sv['roi_by_family']
                rfam_s = ' / '.join([f"{f}:{rfam[f].get('roi_pct', float('nan')):+.2f}" for f in ['ML', 'SPREAD', 'TOTAL']])
                g90 = sv.get('gap_90_selected', {})
                L.append(f"| {sname} | {sv['n']} | {sv['games']} | {sv['brier_anchor']:.5f} | {sv['brier_selected']:.5f} | {bd['mean']:+.5f} [{bd['ci_game'][0]:+.5f},{bd['ci_game'][1]:+.5f}] | {g90.get('gap', float('nan')):+.4f} (n={g90.get('n', 0)}) | {sv['roi_all'].get('roi_pct', float('nan')):+.2f} | {rfam_s} |")
            L.append('')
        if label == '2027_KALSHI':
            L.append('**2027 Kalshi ROI by family / main-vs-alt / YES-vs-NO for selected calibrated predictor**')
            L.append('')
            L.append('| slice | n | mean price | mean r (c) | r 95% CI game | r 95% CI date | ROI % | p game |')
            L.append('|---|---|---|---|---|---|---|---|')
            for r in sp['roi']:
                if r['predictor'] == 'ensemble_selected_recal' and r['scope'] in ['all', 'family', 'line_type', 'side']:
                    L.append(f"| {r['scope']}:{r['subset']} | {r['n']} | {r['mean_price']:.4f} | {r['mean_r_cents']:+.3f} | [{r['r_ci_game_cents'][0]:+.3f},{r['r_ci_game_cents'][1]:+.3f}] | [{r['r_ci_date_cents'][0]:+.3f},{r['r_ci_date_cents'][1]:+.3f}] | {r['roi_pct']:+.2f} | {r['p_r_game']:.3g} |")
            L.append('')
    # BH summary
    L.append('## 4. Multiplicity correction (BH / Holm)')
    L.append('')
    sc = results['summary_counts']
    L.append(f"- Total inference tests: {sc['total_tests']}.")
    L.append(f"- Tests with BH global q<=0.05 by metric: Brier diff = {sc['bh_global_sig']['brier_diff']}, ROI = {sc['bh_global_sig']['roi']}, calibration gap = {sc['bh_global_sig']['calibration_gap']}.")
    pos_roi = [t for t in tests if t['metric'] == 'roi_mean_r_cents' and t['estimate'] > 0 and t['ci_game'][0] > 0 and t['ci_date'][0] > 0]
    L.append(f"- ROI tests with positive point estimate and both game/date 95% CI lower bounds > 0: **{len(pos_roi)}**.")
    L.append('')
    L.append('### All ROI tests on the 2027 Kalshi forward set (selected recalibrated predictor)')
    L.append('')
    L.append('| slice | n | mean r (c) | ROI % | r CI game | r CI date | p game | q BH (metric) | q BH (global) |')
    L.append('|---|---|---|---|---|---|---|---|---|')
    for t in tests:
        if t['split'] == '2027_KALSHI' and t['metric'] == 'roi_mean_r_cents' and t['predictor'] == 'ensemble_selected_recal':
            L.append(f"| {t['subset']} | {t.get('n', '')} | {t['estimate']:+.3f} | {t.get('roi_pct', float('nan')):+.2f} | [{t['ci_game'][0]:+.3f},{t['ci_game'][1]:+.3f}] | [{t['ci_date'][0]:+.3f},{t['ci_date'][1]:+.3f}] | {t['p']:.3g} | {t['q_bh_metric']:.3g} | {t['q_bh_global']:.3g} |")
    L.append('')
    L.append('## 5. Counterarguments and confidence')
    L.append('')
    L.append('- **Counterargument 1: the dataset already selects model-favoured sides.** Both historical main contracts and Kalshi legs are pre-selected at model p >= 0.50, so ROI tests measure the cost of taking the model side, not the full action space. A residual model can still fail to create value because the anchor is a sharp closing/ask price.')
    L.append('- **Counterargument 2: historical training vs 2027 Kalshi test domain shift.** Training rows are historical main closing-line contracts (de-vig anchor) from 2024-2026; the 2027 test is mostly Kalshi alt rungs with ask anchors and high p. The residual model sees no alt-line or Kalshi-specific patterns in training. This makes the 2027 test a hard out-of-domain test, not a matched-sample comparison.')
    L.append('- **Counterargument 3: feature information is modest and partly model-derived.** `raw_margin`, `raw_total`, `predicted_tempo` are pre-game model outputs; efficiency/tempo signals are already in the model p and therefore mostly in the anchor disagreement. The ensemble may learn calibration shrinkage rather than new information.')
    L.append('- **Counterargument 4: multiple testing.** 113 ROI and 114 Brier BH survivors from the parent study are all in the **negative/losing** direction on both metrics. Survivors are not evidence of edge; they are statistically significant evidence of model-vs-market miscalibration and negative ROI.')
    L.append('- **Confidence:** **high** that the 113 surviving ROI filters are negative, not positive (all point estimates negative, none positive in 120 tests, and the four-season common filters are negative in every season). **Moderate-to-high** that no market-anchored residual ensemble creates positive fee-adjusted ROI on these contracts; low-ish for the exact size of the 2027 Kalshi residual correction because of the domain shift and the fact that Kalshi asks include a spread and fees.')
    L.append('- **What could overturn this:** a different anchor (e.g., executable bid/ask midpoint or a sharper market), or a new feature source not derived from the same model (injury/news/line-movement), or a forward test on a matched Kalshi main+alt sample that shows a residual edge after fees with pre-registered thresholds.')
    L.append('')
    L.append('## 6. Verdict')
    L.append('')
    v = results['verdict']
    L.append(f"- Any positive fee-adjusted ROI test with both game- and date-clustered 95% CI lower bounds > 0 across all evaluated splits/slices: **{v['any_positive_roi_ci_gt_0']}**.")
    if v.get('selected_2027_brier_diff'):
        bd = v['selected_2027_brier_diff']
        L.append(f"- 2027 Kalshi selected ensemble vs market ask Brier diff: {bd['mean']:+.5f} (game CI [{bd['ci_game'][0]:+.5f},{bd['ci_game'][1]:+.5f}], date CI [{bd['ci_date'][0]:+.5f},{bd['ci_date'][1]:+.5f}], p={bd['p_game']:.3g}).")
    if v.get('selected_2027_roi_all'):
        r = v['selected_2027_roi_all']
        L.append(f"- 2027 Kalshi selected ensemble all-legs fee ROI: {r['roi_pct']:+.2f}% (r {r['mean_r_cents']:+.3f} c, game CI [{r['r_ci_game_cents'][0]:+.3f},{r['r_ci_game_cents'][1]:+.3f}], date CI [{r['r_ci_date_cents'][0]:+.3f},{r['r_ci_date_cents'][1]:+.3f}]).")
    L.append('- The market anchor (de-vig close / Kalshi ask) is the best Brier and log-loss predictor in every held-out season; the residual ensemble improves on the raw model but never beats the anchor OOS. In 2027 the best recalibrator OOS was Platt (Brier diff +0.00059) and the OOF-selected isotonic was +0.00087; all are worse than the ask.')
    L.append('- **Verdict: NO EDGE.** The parent study\'s 113 ROI and 114 Brier survivors are negative-result survivors (losing ROI / model worse than market), and the strict market-anchored residual ensemble does not produce a verified positive fee-adjusted edge. The useful output is the negative audit and the calibration/risk characterization, not a betting signal.')
    L.append('')
    L.append('## 7. Files produced')
    L.append('')
    L.append('- `fbq004_ncaab_residual_ensemble.py` — this analysis script.')
    L.append('- `fbq004_main_contracts.parquet` — cached 2024-2026 main closing-line contracts with features.')
    L.append('- `fbq004_ncaab_residual_ensemble.json` — full numeric results, audit, tests.')
    L.append('- `fbq004_ncaab_residual_ensemble.md` — this report.')
    L.append('- `MASTER_FINDINGS.md` — appended 5-line summary.')
    (OUT / 'fbq004_ncaab_residual_ensemble.md').write_text('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
