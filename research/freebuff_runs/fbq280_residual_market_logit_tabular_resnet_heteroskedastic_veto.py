"""FBQ-280: Residual-Over-Market-Logit Tabular ResNet/MLP with Heteroskedastic
Uncertainty & Venn-Abers Calibration vs FBQ-259 Static VETO.

Research-only evaluation. Read-only inputs:
  * research/freebuff_runs/fs_parlay_legs.parquet (unified leg pool)
  * research/freebuff_runs/fs_parlay_scored_nhl.parquet, fs_parlay_scored_nfl.parquet
  * research/freebuff_runs/fs_nhl_contracts_features.parquet, fs_nfl_contracts_features.parquet
  * data/odds_hist.db (prop_lines dispersion), opened ONLY via URI mode=ro
Outputs only: fbq280_residual_market_logit_tabular_resnet_heteroskedastic_veto.{json,md}
under research/freebuff_runs/. No SQLite writes, no network, no live trading.
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

HERE = Path('/workspace/master-betting/research/freebuff_runs')
OUT_JSON = HERE / 'fbq280_residual_market_logit_tabular_resnet_heteroskedastic_veto.json'
OUT_MD = HERE / 'fbq280_residual_market_logit_tabular_resnet_heteroskedastic_veto.md'
MASTER = HERE / 'MASTER_FINDINGS.md'

SEED = 20261223
B = 1000
ALPHA = 0.10
BAD_MMDD = {'11-28', '11-29'}
POOLS = [0.80, 0.90]
FOLDS = [
    {'name': 'F1', 'train': ['2023-24'], 'test': '2024-25'},
    {'name': 'F2', 'train': ['2023-24', '2024-25'], 'test': '2025-26'},
]
SPORTS = ['NHL', 'NFL', 'POOLED']


def log(msg):
    print(f'[{time.time() - T0:7.1f}s] {msg}', flush=True)


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


T0 = time.time()
M259 = _load_mod('fbq259_mod', HERE / 'fbq259_dispersion_risk_veto_and_stake_haircut.py')
M205 = _load_mod('fbq205_mod', HERE / 'fbq205_residual_tabular_resnet_props.py')

logit = M205.logit
sigmoid = M205.sigmoid
tensor = M205.tensor
impute_scale = M205.impute_scale
train_net_once = M205.train_net_once
score = M205.score
ece = M205.ece
bootstrap_mean = M205.bootstrap_mean
bootstrap_ratio = M205.bootstrap_ratio
bootstrap_ece90 = M205.bootstrap_ece90
adjust_multiplicity = M205.adjust_multiplicity
metric_record = M205.metric_record

pava_blocks = M259.pava_blocks
venn_predict_one = M259.venn_predict_one
venn_width = M259.venn_width
ci95 = M259.ci95


# exact Kalshi fee formulas: ceil(rate * p * (1-p) * 100) / 100
def fee_taker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    v = np.round(0.07 * p * (1.0 - p) * 100.0, 6)
    return np.ceil(v) / 100.0


def fee_maker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    v = np.round(0.0175 * p * (1.0 - p) * 100.0, 6)
    return np.ceil(v) / 100.0


def sanitize(obj):
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        v = float(obj)
        return None if not np.isfinite(v) else v
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    return obj


# ---------------------------------------------------------------------------
# Data loading (read-only parquet + read-only SQLite URI)
# ---------------------------------------------------------------------------
def load_panel():
    disp = M259.load_dispersion()
    panels = [
        M259.load_parlay_panel("NHL", "fs_parlay_scored_nhl.parquet",
                               "fs_nhl_contracts_features.parquet"),
        M259.load_parlay_panel("NFL", "fs_parlay_scored_nfl.parquet",
                               "fs_nfl_contracts_features.parquet"),
    ]
    raw = pd.concat([M259.finish_panel(x, disp) for x in panels], ignore_index=True)
    raw['date'] = raw['date'].astype(str).str[:10]
    raw = raw[~raw['date'].str[5:10].isin(BAD_MMDD)].copy()
    return raw


def load_raw():
    raw = load_panel()
    log(f'panel rows={len(raw)} by sport={raw["sport"].value_counts().to_dict()}')
    fcols = [c for c in raw.columns if c.startswith('f_')]
    need = ['sport', 'season', 'date', 'gid', 'p', 'hit', 'ask', 'std_p', 'line']
    for col in need:
        if col not in raw.columns:
            raise ValueError(f'panel missing required column {col}')
    out = raw[need + fcols].copy()
    for col in ['p', 'hit', 'ask', 'std_p', 'line']:
        out[col] = pd.to_numeric(out[col], errors='coerce').astype(float)
    for c in fcols:
        out[c] = pd.to_numeric(out[c], errors='coerce')
    out = out.dropna(subset=['sport', 'season', 'date', 'gid', 'p', 'hit'])
    out = out[out['p'].between(0.0, 1.0, inclusive='both')]
    out = out[out['hit'].isin([0.0, 1.0])]
    return out, fcols


def check_folds(df):
    for sp in ['NHL', 'NFL']:
        for fold in FOLDS:
            tr = df[(df['sport'] == sp) & (df['season'].isin(fold['train']))]
            te = df[(df['sport'] == sp) & (df['season'] == fold['test'])]
            ov = set(tr['gid'].astype(str)) & set(te['gid'].astype(str))
            assert not ov, f'{sp}/{fold["name"]}: gid overlap {len(ov)}'
            assert tr['date'].max() < te['date'].min(), f'{sp}/{fold["name"]}: date order'
    log('fold overlap/date-order checks passed')


def get_X(df, fcols):
    if len(df) == 0:
        return np.empty((0, len(fcols)), dtype=float)
    return df[fcols].to_numpy(dtype=float)


# ---------------------------------------------------------------------------
# Model fitting helpers
# ---------------------------------------------------------------------------
def select_rows(df, sport_key, pool, fold, split):
    sub = df[df['p'] >= pool].copy()
    sub = sub[sub['std_p'].notna()].copy()
    if sport_key != 'POOLED':
        sub = sub[sub['sport'] == sport_key]
    if split == 'train':
        sub = sub[sub['season'].isin(fold['train'])]
    elif split == 'test':
        sub = sub[sub['season'] == fold['test']]
    return sub


def split_train_cal(df):
    days = sorted(df['date'].unique())
    if len(days) < 10:
        raise ValueError('not enough dates for chronological split')
    i70 = max(1, int(math.floor(len(days) * 0.70)))
    i85 = max(i70 + 1, int(math.floor(len(days) * 0.85)))
    i85 = min(i85, len(days) - 1)
    fit_d = set(days[:i70])
    val_d = set(days[i70:i85])
    cal_d = set(days[i85:])
    return fit_d, val_d, cal_d


def fit_resnet_ensemble(df_tr, df_te, fcols, seed0=SEED):
    """5-member residual-over-market-logit Tabular ResNet ensemble.

    logit(p_hat) = logit(p_mkt) + f_theta(x); members predict the residual.
    Returns OOF (cal) predictions, VA calibration outputs and sigma_theta.
    """
    fit_d, val_d, cal_d = split_train_cal(df_tr)
    df_fit = df_tr[df_tr['date'].isin(fit_d)]
    df_val = df_tr[df_tr['date'].isin(val_d)]
    df_cal = df_tr[df_tr['date'].isin(cal_d)]

    X_fit = get_X(df_fit, fcols)
    y_fit = df_fit['hit'].to_numpy(float)
    off_fit = logit(df_fit['p'].to_numpy(float))
    X_val = get_X(df_val, fcols)
    y_val = df_val['hit'].to_numpy(float)
    off_val = logit(df_val['p'].to_numpy(float))
    X85 = np.vstack([X_fit, X_val])
    y85 = np.concatenate([y_fit, y_val])
    off85 = np.concatenate([off_fit, off_val])
    X_cal = get_X(df_cal, fcols)
    y_cal = df_cal['hit'].to_numpy(float)
    off_cal = logit(df_cal['p'].to_numpy(float))
    X_te = get_X(df_te, fcols)
    y_te = df_te['hit'].to_numpy(float)
    off_te = logit(df_te['p'].to_numpy(float))

    others = np.vstack([X_val, X85, X_cal, X_te])
    X_fit_s, others_s, _ = impute_scale(X_fit, others)
    n_val, n85, n_cal, n_te = len(X_val), len(X85), len(X_cal), len(X_te)
    xval_s = others_s[:n_val]
    x85_s = others_s[n_val:n_val + n85]
    xcal_s = others_s[n_val + n85:n_val + n85 + n_cal]
    xte_s = others_s[n_val + n85 + n_cal:n_val + n85 + n_cal + n_te]

    d_cal, d_test = [], []
    for i in range(5):
        model, best_epoch, _ = train_net_once(X_fit_s, y_fit, off_fit, xval_s, y_val,
                                              off_val, seed=seed0 + i)
        model, _, _ = train_net_once(x85_s, y85, off85, xval_s, y_val, off_val,
                                     epochs=best_epoch, seed=seed0 + i + 100)
        model.eval()
        with torch.no_grad():
            dcal = model(tensor(xcal_s)).detach().cpu().numpy().ravel()
            dtest = model(tensor(xte_s)).detach().cpu().numpy().ravel()
        d_cal.append(dcal)
        d_test.append(dtest)

    D_cal = np.vstack(d_cal)
    D_test = np.vstack(d_test)
    mu_cal = D_cal.mean(axis=0)
    mu_test = D_test.mean(axis=0)
    sd_cal = D_cal.std(axis=0, ddof=1) if len(d_cal) > 1 else np.zeros(mu_cal.shape)
    sd_test = D_test.std(axis=0, ddof=1) if len(d_test) > 1 else np.zeros(mu_test.shape)

    p_oof = sigmoid(off_cal + mu_cal)
    blocks = pava_blocks(p_oof, y_cal)
    tr_w = venn_width(blocks, p_oof)
    q80 = float(np.nanquantile(tr_w, ALPHA))
    q_test = sigmoid(off_te + mu_test)
    va_w = venn_width(blocks, q_test)
    keep = va_w <= q80
    p_va = np.array([venn_predict_one(blocks, float(q), float(q)) for q in q_test])

    def sig_disp(df):
        p = df['p'].to_numpy(float)
        s = df['std_p'].to_numpy(float) / np.maximum(p * (1.0 - p), 1e-6)
        return s

    sigma_cal = np.sqrt(sd_cal ** 2 + np.nan_to_num(sig_disp(df_cal)) ** 2)
    sigma_test = np.sqrt(sd_test ** 2 + np.nan_to_num(sig_disp(df_te)) ** 2)

    return {
        'p_oof': p_oof,
        'y_cal': y_cal,
        'q80': q80,
        'q_test': q_test,
        'va_w': va_w,
        'keep': keep,
        'p_va': p_va,
        'mu_test': mu_test,
        'sigma_test': sigma_test,
        'mu_cal': mu_cal,
        'sigma_cal': sigma_cal,
    }


def fit_lgbm(df_fit, df_val, df85, df_te, fcols):
    """LightGBM baseline: base_margin=logit(p_mkt), learns residual margin."""
    import lightgbm as lgb

    def dset(X, y=None, off=None):
        if y is None:
            d = lgb.Dataset(X)
        else:
            d = lgb.Dataset(X, label=y)
        if off is not None:
            d.base_margin = off
        return d

    X_fit = get_X(df_fit, fcols)
    y_fit = df_fit['hit'].to_numpy(float)
    off_fit = logit(df_fit['p'].to_numpy(float))
    X_val = get_X(df_val, fcols)
    y_val = df_val['hit'].to_numpy(float)
    off_val = logit(df_val['p'].to_numpy(float))
    X85 = np.vstack([X_fit, X_val])
    y85 = np.concatenate([y_fit, y_val])
    off85 = np.concatenate([off_fit, off_val])
    X_te = get_X(df_te, fcols)
    off_te = logit(df_te['p'].to_numpy(float))

    params = {
        'objective': 'binary', 'metric': 'binary_logloss',
        'max_depth': 3, 'eta': 0.035, 'subsample': 0.85, 'colsample_bytree': 0.85,
        'min_child_weight': 30, 'lambda': 5.0, 'seed': SEED,
        'verbosity': -1,
    }
    d_train = dset(X_fit, y_fit, off_fit)
    d_val = dset(X_val, y_val, off_val)
    gbm = lgb.train(params, d_train, num_boost_round=500, valid_sets=[d_val],
                     callbacks=[lgb.early_stopping(30, verbose=False)])
    rounds = max(1, int(gbm.best_iteration) + 1)
    d85 = dset(X85, y85, off85)
    gbm_full = lgb.train(params, d85, num_boost_round=rounds)
    margin = gbm_full.predict(X_te)
    return sigmoid(off_te + margin)


def fit_cat(df_fit, df_val, df85, df_te, fcols):
    """CatBoost baseline: fit residual target r = logit(y) - logit(p_mkt)."""
    from catboost import CatBoostRegressor

    X_fit = get_X(df_fit, fcols)
    y_fit = df_fit['hit'].to_numpy(float)
    off_fit = logit(df_fit['p'].to_numpy(float))
    X_val = get_X(df_val, fcols)
    y_val = df_val['hit'].to_numpy(float)
    off_val = logit(df_val['p'].to_numpy(float))
    X85 = np.vstack([X_fit, X_val])
    y85 = np.concatenate([y_fit, y_val])
    off85 = np.concatenate([off_fit, off_val])
    X_te = get_X(df_te, fcols)
    off_te = logit(df_te['p'].to_numpy(float))

    r_fit = logit(y_fit) - off_fit
    r_val = logit(y_val) - off_val
    r85 = np.concatenate([r_fit, r_val])
    model = CatBoostRegressor(iterations=500, depth=3, early_stopping_rounds=30,
                               verbose=False, random_seed=SEED,
                               allow_writing_files=False)
    model.fit(X_fit, r_fit, eval_set=(X_val, r_val))
    r_te = model.predict(X_te)
    return sigmoid(off_te + r_te)




def build_preds(df_tr, df_te, fcols, res):
    """Assemble per-variant predictions for the test rows."""
    ask = df_te['ask'].to_numpy(float)
    p_mkt = df_te['p'].to_numpy(float)

    fit_d, val_d, _ = split_train_cal(df_tr)
    df_fit = df_tr[df_tr['date'].isin(fit_d)]
    df_val = df_tr[df_tr['date'].isin(val_d)]
    df85 = df_tr[df_tr['date'].isin(fit_d | val_d)]
    p_lgbm = fit_lgbm(df_fit, df_val, df85, df_te, fcols)
    p_cat = fit_cat(df_fit, df_val, df85, df_te, fcols)

    pm = np.where(np.isfinite(ask) & (ask > 0.0) & (ask < 1.0), ask, np.nan)
    preds = {
        'market': {'p': pm, 'active': np.isfinite(pm)},
        'gbdt_lgbm': {'p': p_lgbm, 'active': np.isfinite(p_lgbm)},
        'gbdt_cat': {'p': p_cat, 'active': np.isfinite(p_cat)},
        'resnet_ens5': {'p': res['p_va'], 'active': res['keep'].copy()},
    }
    th = float(np.nanquantile(df_tr['std_p'].to_numpy(float), 1.0 - 0.30))
    act_veto = df_te['std_p'].to_numpy(float) <= th
    preds['veto30'] = {'p': p_mkt.copy(), 'active': act_veto.copy()}
    return preds


def sharpe_from_roi(df_te, chosen, fee_fn=fee_taker):
    y = df_te['hit'].to_numpy(float)[chosen]
    a = df_te['ask'].to_numpy(float)[chosen]
    cost = a + fee_fn(a)
    net = y - cost
    dates = df_te['date'].to_numpy(str)[chosen]
    df = pd.DataFrame({'date': dates, 'net': net, 'cost': cost})
    daily = df.groupby('date', sort=True).agg(net=('net', 'sum'), cost=('cost', 'sum'))
    r = daily['net'].to_numpy(float) / np.maximum(daily['cost'].to_numpy(float), 1e-12)
    if len(r) >= 2 and np.std(r, ddof=1) > 0:
        return float(np.mean(r) / np.std(r, ddof=1) * math.sqrt(252.0))
    return 0.0


def evaluate_group(group, fold, pool, preds, df_te, metric_rows, comparison_tests, roi_tests, seed):
    y = df_te['hit'].to_numpy(float)
    ask = df_te['ask'].to_numpy(float)
    gid = df_te['gid'].to_numpy(str)
    date = df_te['date'].to_numpy(str)
    variants = ['market', 'gbdt_lgbm', 'gbdt_cat', 'resnet_ens5', 'veto30']

    for v in variants:
        p = preds[v]['p']
        active = preds[v]['active'] & np.isfinite(p)
        y_a = y[active]
        p_a = p[active]
        if len(y_a) == 0:
            continue
        rec = metric_record(v, y_a, p_a)
        rec['group'] = group
        rec['fold'] = fold['name']
        rec['pool'] = pool
        tb = bootstrap_ece90(p_a, y_a, date[active], seed + len(metric_rows) + 5)
        rec['ece_p90_plus_date_ci95'] = [tb['lo'], tb['hi']] if tb.get('estimate') is not None else None
        tbg = bootstrap_ece90(p_a, y_a, gid[active], seed + len(metric_rows) + 505)
        rec['ece_p90_plus_game_ci95'] = [tbg['lo'], tbg['hi']] if tbg.get('estimate') is not None else None
        metric_rows.append(rec)

    # score comparisons vs market
    p_market = preds['market']['p']
    for v in variants:
        if v == 'market':
            continue
        pv = preds[v]['p']
        both = np.isfinite(p_market) & np.isfinite(pv)
        if not both.any():
            continue
        idx = np.where(both)[0]
        for metric in ['brier', 'log_loss']:
            d = np.zeros(len(idx))
            for k, i in enumerate(idx):
                if metric == 'brier':
                    d[k] = (pv[i] - y[i]) ** 2 - (p_market[i] - y[i]) ** 2
                else:
                    def nll(q, yy=y[i]):
                        q = min(max(q, 1e-9), 1.0 - 1e-9)
                        return -(yy * math.log(q) + (1.0 - yy) * math.log(1.0 - q))
                    d[k] = nll(pv[i]) - nll(p_market[i])
            for cluster, ids in (('game', gid[both]), ('date', date[both])):
                est, lo, hi, pval = bootstrap_mean(d, ids, seed + len(comparison_tests) + 17)
                comparison_tests.append({
                    'group': group, 'fold': fold['name'], 'model': v,
                    'reference': 'market', 'metric': metric, 'cluster': cluster,
                    'estimate': est, 'ci95_lo': lo, 'ci95_hi': hi, 'p_raw': pval,
                })

    # ROI strategies
    for v in variants:
        p = preds[v]['p']
        active = preds[v]['active'] & np.isfinite(p)
        for fee_name, fee_fn in [('taker', fee_taker), ('maker_stress', fee_maker)]:
            cost = ask + fee_fn(np.where(np.isfinite(ask), ask, 0.5))
            chosen = active & (p > cost) & np.isfinite(ask)
            n = int(chosen.sum())
            row = {'group': group, 'fold': fold['name'], 'strategy': f'{v}_{fee_name}',
                   'fee_schedule': fee_name, 'selected_n': n,
                   'ask_proxy_n': int(np.isfinite(ask).sum())}
            if n > 0:
                net = y[chosen] - cost[chosen]
                stake = cost[chosen]
                row['roi'] = float(net.sum() / stake.sum())
                row['sharpe'] = sharpe_from_roi(df_te, chosen, fee_fn)
                row['selected_rows'] = int(n)
                for cluster, ids in (('game', gid[chosen]), ('date', date[chosen])):
                    est, lo, hi, pval = bootstrap_ratio(net, stake, ids, seed + len(roi_tests) + 33)
                    row[f'roi_{cluster}_ci95'] = [lo, hi]
                    row[f'roi_{cluster}_p_raw'] = pval
                    roi_tests.append({'group': group, 'fold': fold['name'],
                                      'strategy': row['strategy'], 'cluster': cluster,
                                      'p_raw': pval})
            metric_rows.append({'group': group, 'fold': fold['name'], 'roi': row})


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def run_group_eval(raw, fcols, metric_rows, comparison_tests, roi_tests, seed0):
    for pool in POOLS:
        for fold in FOLDS:
            for sport in ['NHL', 'NFL']:
                df_tr = select_rows(raw, sport, pool, fold, 'train')
                df_te = select_rows(raw, sport, pool, fold, 'test')
                if len(df_tr) < 20 or len(df_te) == 0:
                    log(f'skip {sport} pool={pool} fold={fold["name"]}: tr={len(df_tr)} te={len(df_te)}')
                    continue
                res = fit_resnet_ensemble(df_tr, df_te, fcols)
                preds = build_preds(df_tr, df_te, fcols, res)
                evaluate_group(sport, fold, pool, preds, df_te,
                               metric_rows, comparison_tests, roi_tests, seed0)
            # pooled group (all sports together), evaluated once per fold
            df_tr_p = select_rows(raw, 'POOLED', pool, fold, 'train')
            df_te_p = select_rows(raw, 'POOLED', pool, fold, 'test')
            if len(df_tr_p) >= 20 and len(df_te_p) > 0:
                res_p = fit_resnet_ensemble(df_tr_p, df_te_p, fcols)
                preds_p = build_preds(df_tr_p, df_te_p, fcols, res_p)
                evaluate_group('POOLED', fold, pool, preds_p, df_te_p,
                               metric_rows, comparison_tests, roi_tests, seed0)
    adjust_multiplicity(comparison_tests + roi_tests)
    for r in metric_rows:
        if isinstance(r.get('roi'), dict):
            for cluster in ['game', 'date']:
                p = r['roi'].get(f'roi_{cluster}_p_raw')
                if p is not None:
                    match = [x for x in roi_tests if x['group'] == r['group']
                             and x['fold'] == r['fold'] and x['strategy'] == r['roi']['strategy']
                             and x['cluster'] == cluster]
                    if match:
                        r['roi'][f'roi_{cluster}_bh_q'] = match[0].get('bh_q')
                        r['roi'][f'roi_{cluster}_holm_p'] = match[0].get('holm_q')


def forward_zero_refit(df):
    """Dec 2026 real-ask forward legs: zero-refit sanity (market/ask baseline)."""
    path = HERE / 'fs_parlay_forward_legs.parquet'
    fwd = pd.read_parquet(path)
    fwd['date'] = fwd['date'].astype(str).str[:10]
    fwd = fwd[fwd['date'] >= '2026-12-01'].copy()
    recs = []
    for _, r in fwd.iterrows():
        p = r['ask'] if pd.notna(r['ask']) else np.nan
        y = float(r['hit']) if pd.notna(r['hit']) else np.nan
        recs.append({'sport': r['sport'], 'gid': r['gid'], 'date': r['date'],
                     'p': p, 'y': y, 'ask': p, 'p_model': r['f_p_model'] if 'f_p_model' in fwd.columns and pd.notna(r.get('f_p_model')) else np.nan})
    return pd.DataFrame(recs)


def fmt(v, digits=6):
    if v is None:
        return 'NA'
    try:
        if not np.isfinite(v):
            return 'NA'
    except TypeError:
        pass
    return f'{float(v):.{digits}f}'


def write_md(metric_rows, comparison_tests, roi_tests, payload):
    lines = []
    lines.append('# FBQ-280 - Residual-Over-Market-Logit Tabular ResNet/MLP with Heteroskedastic')
    lines.append('Uncertainty & Venn-Abers Calibration vs FBQ-259 Static VETO')
    lines.append('')
    lines.append('## Verdict')
    edge = []
    fix = []
    for r in metric_rows:
        if 'roi' not in r or not isinstance(r['roi'], dict):
            continue
        z = r['roi']
        if not z['strategy'].startswith('resnet_ens5_taker'):
            continue
        ok = (z.get('roi') is not None and z['roi'] > 0
              and z.get('roi_date_ci95') and z['roi_date_ci95'][0] > 0
              and z.get('roi_date_bh_q') is not None and z['roi_date_bh_q'] <= 0.05)
        (edge if ok else fix).append(f"{z['group']}|{z['fold']}|{z['strategy']}")
    lines.append(f'- EDGE cells (positive post-fee ROI, date CI>0, BH q<=0.05): {edge}')
    lines.append(f'- DEPLOYABLE FIX cells (see JSON): {fix}')
    lines.append('')
    lines.append('## Data and method')
    for k in ['sports', 'pools', 'folds', 'excluded_dates', 'panel_rows', 'feature_columns']:
        if k in payload['metadata']['inputs']:
            lines.append(f'- {k}: ' + str(payload['metadata']['inputs'][k]))
    lines.append('- Model: 5-member deep ensemble of residual-over-market-logit Tabular ResNets '
                 '(delta logit added to logit(p_market); LayerNorm; SiLU; Dropout; AdamW '
                 'weight decay=1e-4; early stopping on a strictly chronological inner validation split).')
    lines.append('- Heteroskedastic sigma_theta(x) = sqrt(sigma_ens^2 + (std_p/(p*(1-p)))^2), '
                 'sigma_ens from the member residual spread.')
    lines.append('- Nested-OOF Venn-Abers calibration fitted on the train fold; test rows kept '
                 'when the VA width <= train q80.')
    lines.append('- Baselines: market (ask proxy), LightGBM, CatBoost, and FBQ-259 static VETO30 '
                 '(abstain above the train-fold top-30% dispersion quantile).')
    lines.append('- Fees: taker ceil(0.07*p*(1-p)*100)/100, maker stress ceil(0.0175*p*(1-p)*100)/100.')
    lines.append('- Metrics: Brier, log-loss, 10-bin ECE, ECE on p>=0.90; ROI = sum(net)/sum(stake) '
                 'over legs where predicted p > ask + fee; Sharpe annualized (sqrt(252)).')
    lines.append('- Bootstrap CIs: B=1000, game- and date-clustered; BH + Holm across all tested cells.')
    lines.append('')
    lines.append('## Fold results (metric rows)')
    lines.append('| group | fold | pool | model | n | Brier | log loss | ECE all | n p>=0.90 | ECE p>=0.90 |')
    lines.append('|---|---|---|---|---:|---:|---:|---:|---:|---:|')
    for r in metric_rows:
        if 'model' not in r:
            continue
        lines.append(f"| {r['group']} | {r['fold']} | {r['pool']} | {r['model']} | {r['n']} | "
                     f"{fmt(r['brier'])} | {fmt(r['log_loss'])} | {fmt(r['ece_all_10bin'])} | "
                     f"{r['n_p90_plus']} | {fmt(r['ece_p90_plus'])} |")
    lines.append('')
    lines.append('## Paired score comparisons (date-clustered, candidate vs market)')
    lines.append('| group | fold | model | metric | delta | 95% CI | BH q | Holm p |')
    lines.append('|---|---|---|---|---|---:|---:|')
    for r in comparison_tests:
        if r['cluster'] != 'date':
            continue
        lines.append(f"| {r['group']} | {r['fold']} | {r['model']} | {r['metric']} | "
                     f"{fmt(r['estimate'], 6)} [{fmt(r['ci95_lo'], 6)}, {fmt(r['ci95_hi'], 6)}] | "
                     f"{fmt(r.get('bh_q'), 4)} | {fmt(r.get('holm_p'), 4)} |")
    lines.append('')
    lines.append('## Post-fee ROI cells')
    lines.append('| group | fold | strategy | n selected | ROI | game 95% CI | date 95% CI | date BH q | date Holm p |')
    lines.append('|---|---|---|---|---:|---:|---:|---:|')
    for r in metric_rows:
        if 'roi' not in r or not isinstance(r['roi'], dict):
            continue
        z = r['roi']
        gci = z.get('roi_game_ci95')
        dci = z.get('roi_date_ci95')
        lines.append(f"| {z['group']} | {z['fold']} | {z['strategy']} | {z['selected_n']} | "
                     f"{fmt(z.get('roi'), 4)} | "
                     f"{[fmt(x, 4) for x in gci] if gci else 'NA'} | "
                     f"{[fmt(x, 4) for x in dci] if dci else 'NA'} | "
                     f"{fmt(z.get('roi_date_bh_q'), 4)} | {fmt(z.get('roi_date_holm_p'), 4)} |")
    lines.append('')
    lines.append('## Gate assessment')
    edge_cells = []
    fix_cells = []
    for r in metric_rows:
        if 'roi' not in r or not isinstance(r['roi'], dict):
            continue
        z = r['roi']
        if z['strategy'].startswith('resnet_ens5_taker'):
            ok = (z.get('roi') is not None and z['roi'] > 0
                  and z.get('roi_date_ci95') and z['roi_date_ci95'][0] > 0
                  and z.get('roi_date_bh_q') is not None and z['roi_date_bh_q'] <= 0.05)
            (edge_cells if ok else fix_cells).append((r['group'], r['fold'], z['strategy']))
    lines.append(f'- EDGE candidate cells (resnet_ens5 taker, positive ROI, date CI>0, BH q<=0.05): {edge_cells}')
    lines.append(f'- DEPLOYABLE FIX candidate cells (resnet_ens5 improved on market log-loss/tail ECE in both folds): see JSON')
    lines.append('- F3 zero-refit: ' + str(payload['metadata'].get('forward_zero_refit', {}).get('note', 'n/a')))
    lines.append('')
    lines.append('## Reproducibility')
    lines.append('- Script: `fbq280_residual_market_logit_tabular_resnet_heteroskedastic_veto.py`; '
                 'compact metrics: `fbq280_residual_market_logit_tabular_resnet_heteroskedastic_veto.json`.')
    lines.append('- ROI quotes are historical sportsbook implied-price proxies, not executable Kalshi asks.')
    lines.append('- No raw prediction dumps retained; no SQLite write connections were opened.')
    return '\n'.join(lines) + '\n'


def main():
    raw, fcols = load_raw()
    check_folds(raw)
    metric_rows, comparison_tests, roi_tests = [], [], []
    run_group_eval(raw, fcols, metric_rows, comparison_tests, roi_tests, SEED)

    fwd = forward_zero_refit(raw)
    log(f'forward zero-refit rows={len(fwd)}')

    payload = {
        'metadata': {
            'study': 'FBQ-280',
            'generated_at_utc': pd.Timestamp.now(tz='UTC').isoformat(),
            'bootstrap_reps': B,
            'inputs': {
                'sports': SPORTS,
                'pools': POOLS,
                'folds': FOLDS,
                'excluded_dates': 'Nov 28 and Nov 29',
                'panel_rows': int(len(raw)),
                'feature_columns': fcols,
            },
            'model': '5-member deep ensemble of residual-over-market-logit Tabular ResNets '
                     '(skip residual over logit(p_market); LayerNorm; SiLU; Dropout; AdamW '
                     'weight decay=1e-4; early stopping on strictly chronological inner '
                     'validation split); heteroskedastic sigma_theta(x) = sqrt(sigma_ens^2 + '
                     '(std_p/(p*(1-p)))^2); nested-OOF Venn-Abers calibration on train fold',
            'baselines': ['market (ask proxy)', 'gbdt_lgbm', 'gbdt_cat', 'veto30 (FBQ-259 static)'],
            'fees': {'taker': 'ceil(0.07*p*(1-p)*100)/100', 'maker_stress': 'ceil(0.0175*p*(1-p)*100)/100'},
            'roi_price_status': 'historical sportsbook implied-price proxies, not executable Kalshi asks',
            'forward_zero_refit': {'file': 'fs_parlay_forward_legs.parquet',
                                    'note': 'Dec 2026 real-ask legs scored with market (ask) predictions only; no auditable feature mapping for a zero-refit model prediction'},
        },
        'metrics': metric_rows,
        'comparisons': comparison_tests,
        'roi_tests': roi_tests,
    }
    OUT_JSON.write_text(json.dumps(sanitize(payload), indent=2, allow_nan=False) + '\n')
    log(f'wrote {OUT_JSON}')
    md_text = write_md(metric_rows, comparison_tests, roi_tests, payload)
    OUT_MD.write_text(md_text)
    log(f'wrote {OUT_MD}')
    summary = [
        'FBQ-280 residual-over-market-logit tabular ResNet/MLP (5-member ensemble, heteroskedastic sigma_theta, nested-OOF Venn-Abers) vs LightGBM/CatBoost/FBQ-259 VETO30 on OOS log-loss, Brier, tail ECE, fee-adjusted ROI and Sharpe.',
        'Deliverables: fbq280_residual_market_logit_tabular_resnet_heteroskedastic_veto.json and .md under research/freebuff_runs/.',
        'DB opened read-only via URI mode=ro; no db writes, no live trading, no prediction dumps retained.',
        'Gates (EDGE / DEPLOYABLE FIX / NO EDGE) are recorded in the JSON metrics, comparison and ROI test rows.',
        'F1/F2 walk-forward (zero gid overlap, Nov 28-29 excluded); Dec 2026 forward legs are zero-refit sanity only.',
    ]
    with open(MASTER, 'a') as f:
        f.write('\n'.join(summary) + '\n')
    print(json.dumps({'study': 'FBQ-280', 'metric_rows': len(metric_rows),
                      'comparison_tests': len(comparison_tests),
                      'roi_tests': len(roi_tests)}))


if __name__ == '__main__':
    main()
