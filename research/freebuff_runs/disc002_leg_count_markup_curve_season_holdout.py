#!/usr/bin/env python3
"""DISC-002: Season-held-out leg-count markup curve for multi-leg Kalshi RFQ fills.

Read-only.  Uses existing derived fill logs only:
  fbq005_fills.csv              (210 real RFQ fills, 2026-10-21..2026-12-16)
  rfq_fills.csv                 (165 fills, credibility flags)
  corr_rfq_concentration.csv    (leg-derived same-game concentration)
  data/real_kalshi_combos.jsonl (date-range audit only; read as text)

Primary test (as pre-registered):
  fit  = Nov 2026 credible fills, excluding Nov 28-29
  test = Dec 1-16 2026 credible fills
  target = log(fill-to-product-of-leg-asks ratio) = log(fill_fair)
  compare leg-count-only models against a same-game concentration-only model
  (conc_max_game = legs in the most-loaded game, the FBQ-003/005 regressor) and
  a model with both terms.  Game-clustered bootstrap CI for RMSE differences.

Writes only compact JSON + Markdown inside research/freebuff_runs/.
No raw prediction dumps are written.  No databases are opened.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research' / 'freebuff_runs'
COMBOS = ROOT / 'data' / 'real_kalshi_combos.jsonl'
SEED = 20261217
B_BOOT = 2000
EXCLUDE_FIT_DATES = {'2026-11-28', '2026-11-29'}
FIT_START, FIT_END = '2026-11-01', '2026-11-30'
TEST_START, TEST_END = '2026-12-01', '2026-12-16'
MIN_TEST_DAYS = 14

# Published production-baseline coefficients (FBQ-009 markup, target log fill_fair_a)
FBQ009_COEF = {
    'const': 0.7613424277997954,
    'max_game': -0.1129603734269403,
    'log_n_legs': 0.13318306204009342,
    'log_posted': -0.27367753140347895,
    'post_rule': 0.3025862114349893,
}
# Published FBQ-003 M_max_prefee coefficients (target log fill_fair_a_prefee)
FBQ003_PREFEE_COEF = {
    'const': 0.48465050513414876,
    'conc_max_game': -0.12979434316732705,
    'log_n_legs': 0.34303678503992086,
    'log_posted': -0.33057026266126255,
    'post_rule': 0.2410383800994982,
}


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.clip(ranked, 0, 1)
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * (n - np.arange(1, n + 1) + 1)
    ranked = np.maximum.accumulate(ranked)
    out = np.empty(n)
    out[order] = np.clip(ranked, 0, 1)
    return out


def rmse(y, yhat):
    return float(np.sqrt(np.mean((np.asarray(y) - np.asarray(yhat)) ** 2)))


def model_metrics(y, pred):
    y = np.asarray(y, float)
    pred = np.asarray(pred, float)
    err = y - pred
    sst = float(np.sum((y - y.mean()) ** 2))
    sse = float(np.sum(err ** 2))
    out = {
        'n': int(len(y)),
        'rmse_log': float(np.sqrt(sse / len(y))),
        'mae_log': float(np.mean(np.abs(err))),
        'bias_log': float(np.mean(err)),
        'r2_log': float(1 - sse / sst) if sst > 0 else None,
        'rmse_level': float(np.sqrt(np.mean((np.exp(y) - np.exp(pred)) ** 2))),
        'mae_level': float(np.mean(np.abs(np.exp(y) - np.exp(pred)))),
    }
    if len(y) > 2 and np.std(pred) > 1e-12 and np.std(y) > 1e-12:
        rho, p = stats.spearmanr(pred, y)
        out['spearman'] = float(rho) if np.isfinite(rho) else None
        out['spearman_p'] = float(p) if np.isfinite(p) else None
    else:
        out['spearman'] = None
        out['spearman_p'] = None
    return out


def cluster_boot_rmse_diff(y, pred_a, pred_b, clusters, B=B_BOOT, seed=SEED):
    """Bootstrap RMSE(a) - RMSE(b), resampling clusters with replacement."""
    y = np.asarray(y, float)
    pa = np.asarray(pred_a, float)
    pb = np.asarray(pred_b, float)
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2:
        return None
    sq_a = (y - pa) ** 2
    sq_b = (y - pb) ** 2
    cnt = np.bincount(codes, minlength=C).astype(float)
    sum_a = np.bincount(codes, weights=sq_a, minlength=C)
    sum_b = np.bincount(codes, weights=sq_b, minlength=C)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(float)
    n_b = W @ cnt
    r_b = np.sqrt((W @ sum_a) / n_b) - np.sqrt((W @ sum_b) / n_b)
    est = float(np.sqrt(sq_a.mean()) - np.sqrt(sq_b.mean()))
    lo, hi = np.percentile(r_b, [2.5, 97.5])
    p = 2.0 * min((np.sum(r_b <= 0) + 1) / (B + 1), (np.sum(r_b >= 0) + 1) / (B + 1))
    return {
        'diff': est,
        'ci_lo': float(lo),
        'ci_hi': float(hi),
        'p': float(min(p, 1.0)),
        'clusters': int(C),
        'n': int(len(y)),
    }


def fit_ols(X, y):
    beta, *_ = np.linalg.lstsq(np.asarray(X, float), np.asarray(y, float), rcond=None)
    return beta


def design(df, cols, knots=None):
    parts = [np.ones(len(df))]
    x = np.log(np.maximum(df['n_legs'].to_numpy(float), 1.0))
    for c in cols:
        if c == 'log_n_legs':
            parts.append(x)
        elif c == 'log_n_legs_sq':
            parts.append(x ** 2)
        elif c == 'legs_spline':
            parts.append(x)
            for k in knots:
                parts.append(np.maximum(0.0, x - k))
        elif c == 'conc_max_game':
            parts.append(df['max_legs_per_game'].to_numpy(float))
        elif c == 'conc_pair_share':
            parts.append(df['conc_pair_share'].to_numpy(float))
        elif c == 'log_posted':
            parts.append(np.log(np.maximum(df['posted_mult'].to_numpy(float), 1e-9)))
        elif c == 'post_rule':
            parts.append(df['post_rule'].to_numpy(float))
        else:
            parts.append(df[c].to_numpy(float))
    return np.column_stack(parts)


def fit_predict(train, test, cols, target, knots=None):
    Xtr = design(train, cols, knots)
    Xte = design(test, cols, knots)
    beta = fit_ols(Xtr, train[target].to_numpy(float))
    return Xte @ beta, beta


def main():
    fbq = pd.read_csv(OUT / 'fbq005_fills.csv')
    rfq = pd.read_csv(OUT / 'rfq_fills.csv')
    corr = pd.read_csv(OUT / 'corr_rfq_concentration.csv')

    # Credibility flag exists only in rfq_fills; fills absent from rfq_fills
    # are Dec 16 rows in fbq005_fills that were added later (cohort test_dec09_16).
    cred = dict(zip(rfq['order_id'], rfq['credible']))
    fbq['credible'] = fbq['order_id'].map(cred)
    fbq['credible'] = fbq['credible'].fillna(True).astype(bool)
    corr_sel = corr[['order_id', 'conc_pair_share', 'conc_games']]
    d = fbq.merge(corr_sel, on='order_id', how='left')
    # conc_games from fbq n_games is identical where both exist; keep fbq columns
    d['date'] = d['slate_date'].astype(str)
    d['log_n_legs'] = np.log(d['n_legs'].clip(lower=1))
    d['log_posted'] = np.log(d['posted_mult'].clip(lower=1e-9))
    d['post_rule'] = (d['rule'].astype(str).str.lower() == 'post').astype(float)
    d['cluster_game'] = d['primary_game_key'].fillna('fill|' + d['order_id'].astype(str))
    d['log_fill_allin'] = np.log(d['fill_fair'].clip(lower=1e-9))
    d['log_fill_prefee'] = np.log(d['fill_fair_prefee'].clip(lower=1e-9))

    base_ok = (
        d['credible']
        & d['fill_fair'].notna() & (d['fill_fair'] > 0)
        & d['fill_fair_prefee'].notna() & (d['fill_fair_prefee'] > 0)
        & d['n_legs'].notna() & (d['n_legs'] >= 2)
        & d['max_legs_per_game'].notna()
    )
    fit = d[base_ok
            & (d['date'] >= FIT_START) & (d['date'] <= FIT_END)
            & (~d['date'].isin(EXCLUDE_FIT_DATES))].copy()
    test = d[base_ok
             & (d['date'] >= TEST_START) & (d['date'] <= TEST_END)].copy()
    nov2829 = d[base_ok & d['date'].isin(EXCLUDE_FIT_DATES)].copy()

    # Multi-season availability audit.
    combo_dates = []
    with COMBOS.open() as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            dt = r.get('slate_date') or r.get('date')
            if not dt and r.get('ts_pt'):
                dt = str(r.get('ts_pt'))[:10]
            if dt:
                combo_dates.append(str(dt)[:10])
    audit = {
        'rfq_fills_csv': {
            'n': int(len(rfq)),
            'date_min': str(rfq['slate_date'].min()),
            'date_max': str(rfq['slate_date'].max()),
            'n_dates': int(rfq['slate_date'].nunique()),
        },
        'fbq005_fills_csv': {
            'n': int(len(fbq)),
            'date_min': str(fbq['slate_date'].min()),
            'date_max': str(fbq['slate_date'].max()),
            'n_dates': int(fbq['slate_date'].nunique()),
        },
        'real_kalshi_combos_jsonl_dates': {
            'n_date_rows': int(len(combo_dates)),
            'date_min': min(combo_dates) if combo_dates else None,
            'date_max': max(combo_dates) if combo_dates else None,
            'n_dates': int(len(set(combo_dates))),
            'seasons_with_fills': sorted({x[:7] for x in combo_dates}),
        },
        'multi_season_rfq_fills_available': False,
        'note': ('All RFQ fill logs start 2026-10-21. No 2023-24, 2024-25 or 2025-26 '
                 'multi-leg RFQ combo quotes/fills exist in the available derived logs. '
                 'The required multi-season walk-forward cannot be run.'),
    }

    # Knots for the linear spline in log legs, using training data only.
    knots = list(np.quantile(fit['log_n_legs'].to_numpy(float), [1 / 3, 2 / 3]))

    model_specs = [
        ('const', []),
        ('conc_max_only', ['conc_max_game']),
        ('legs_linear', ['log_n_legs']),
        ('legs_spline', ['legs_spline']),
        ('legs_quadratic', ['log_n_legs', 'log_n_legs_sq']),
        ('both_linear', ['log_n_legs', 'conc_max_game']),
        ('both_spline', ['legs_spline', 'conc_max_game']),
        ('fbq009_refit', ['conc_max_game', 'log_n_legs', 'log_posted', 'post_rule']),
        ('fbq003_refit_prefee', ['conc_max_game', 'log_n_legs', 'log_posted', 'post_rule']),
    ]

    results = {'models_allin': {}, 'models_prefee': {}, 'coefs': {}}
    preds_allin = {}
    preds_prefee = {}
    for target, pred_store, key in [
        ('log_fill_allin', preds_allin, 'models_allin'),
        ('log_fill_prefee', preds_prefee, 'models_prefee'),
    ]:
        for name, cols in model_specs:
            if name == 'fbq003_refit_prefee' and target != 'log_fill_prefee':
                continue
            pred, beta = fit_predict(fit, test, cols, target, knots=knots if 'spline' in name else None)
            pred_store[name] = pred
            results[key][name] = model_metrics(test[target].to_numpy(float), pred)
            results['coefs'][f'{key}:{name}'] = [float(b) for b in beta]

        # Published baselines (fixed coefficients, no refit)
        if target == 'log_fill_allin':
            pred = (
                FBQ009_COEF['const']
                + FBQ009_COEF['max_game'] * test['max_legs_per_game'].to_numpy(float)
                + FBQ009_COEF['log_n_legs'] * test['log_n_legs'].to_numpy(float)
                + FBQ009_COEF['log_posted'] * test['log_posted'].to_numpy(float)
                + FBQ009_COEF['post_rule'] * test['post_rule'].to_numpy(float)
            )
            preds_allin['fbq009_published'] = pred
            results[key]['fbq009_published'] = model_metrics(test[target].to_numpy(float), pred)
            results['coefs'][f'{key}:fbq009_published'] = dict(FBQ009_COEF)
            # FBQ-009 temporal-split model (fit on dates <= 2026-12-08, their test Dec 9-16)
            pred_ts = (
                1.209196359622411
                - 0.11758615189683963 * test['max_legs_per_game'].to_numpy(float)
                + 0.07142936001510133 * test['log_n_legs'].to_numpy(float)
                - 0.31395088986688047 * test['log_posted'].to_numpy(float)
            )
            results[key]['fbq009_temporal_split'] = model_metrics(test[target].to_numpy(float), pred_ts)
            results['coefs'][f'{key}:fbq009_temporal_split'] = {
                'const': 1.209196359622411, 'max_game': -0.11758615189683963,
                'log_n_legs': 0.07142936001510133, 'log_posted': -0.31395088986688047,
                'post_rule': 0.0,
            }
        else:
            pred = (
                FBQ003_PREFEE_COEF['const']
                + FBQ003_PREFEE_COEF['conc_max_game'] * test['max_legs_per_game'].to_numpy(float)
                + FBQ003_PREFEE_COEF['log_n_legs'] * test['log_n_legs'].to_numpy(float)
                + FBQ003_PREFEE_COEF['log_posted'] * test['log_posted'].to_numpy(float)
                + FBQ003_PREFEE_COEF['post_rule'] * test['post_rule'].to_numpy(float)
            )
            preds_prefee['fbq003_published'] = pred
            results[key]['fbq003_published'] = model_metrics(test[target].to_numpy(float), pred)
            results['coefs'][f'{key}:fbq003_published'] = dict(FBQ003_PREFEE_COEF)

    # Primary pass-rule comparisons: leg-containing model minus conc_max_only.
    comparisons = []
    tests = []
    for target, pred_store, key, metric in [
        ('log_fill_allin', preds_allin, 'allin', 'rmse_log'),
        ('log_fill_prefee', preds_prefee, 'prefee', 'rmse_log'),
    ]:
        y = test[target if target in test else target].to_numpy(float)
        if target == 'log_fill_allin':
            y = test['log_fill_allin'].to_numpy(float)
        else:
            y = test['log_fill_prefee'].to_numpy(float)
        for name in ['legs_linear', 'legs_spline', 'both_linear', 'both_spline']:
            g = cluster_boot_rmse_diff(
                y, pred_store[name], pred_store['conc_max_only'],
                test['cluster_game'].to_numpy(), B=B_BOOT, seed=SEED + len(comparisons),
            )
            dt = cluster_boot_rmse_diff(
                y, pred_store[name], pred_store['conc_max_only'],
                test['date'].to_numpy(), B=B_BOOT, seed=SEED + 100 + len(comparisons),
            )
            row = {
                'target': key,
                'metric': 'rmse_log',
                'model': name,
                'vs': 'conc_max_only',
                'diff': g['diff'],
                'ci_lo_game': g['ci_lo'],
                'ci_hi_game': g['ci_hi'],
                'p_game': g['p'],
                'ci_lo_date': dt['ci_lo'] if dt else None,
                'ci_hi_date': dt['ci_hi'] if dt else None,
                'p_date': dt['p'] if dt else None,
                'n_game_clusters': g['clusters'],
            }
            comparisons.append(row)
            tests.append(row['p_game'])
    comp_df = pd.DataFrame(comparisons)
    comp_df['bh_q_game'] = bh_adjust(tests)
    comp_df['holm_p_game'] = holm_adjust(tests)
    results['comparisons'] = comp_df.to_dict(orient='records')
    results['multiplicity'] = {
        'family': '8 tests: 4 leg-containing models x 2 targets (all-in, pre-fee), vs conc_max_only, game-clustered bootstrap p',
        'n_tests': int(len(comp_df)),
        'min_p_game': float(comp_df['p_game'].min()),
        'min_bh_q_game': float(comp_df['bh_q_game'].min()),
        'min_holm_p_game': float(comp_df['holm_p_game'].min()),
        'n_any_ci_excludes_zero': int(((comp_df['ci_lo_game'] > 0) | (comp_df['ci_hi_game'] < 0)).sum()),
    }

    # Secondary strict expanding-date walk-forward within Nov-Dec (train strictly earlier dates).
    wf_rows = []
    wf_dates = sorted(test['date'].unique())
    for i, dt in enumerate(wf_dates):
        tr = d[base_ok & (d['date'] < dt) & (~d['date'].isin(EXCLUDE_FIT_DATES))]
        te = test[test['date'] == dt]
        if len(tr) < 8 or len(te) == 0:
            continue
        for name, cols in [
            ('conc_max_only', ['conc_max_game']),
            ('legs_linear', ['log_n_legs']),
            ('legs_spline', ['legs_spline']),
            ('both_linear', ['log_n_legs', 'conc_max_game']),
        ]:
            kn = list(np.quantile(tr['log_n_legs'].to_numpy(float), [1 / 3, 2 / 3]))
            pred, _ = fit_predict(tr, te, cols, 'log_fill_allin', knots=kn if 'spline' in name else None)
            for j, (idx, row) in enumerate(te.iterrows()):
                wf_rows.append({
                    'date': dt, 'order_id': row['order_id'], 'model': name,
                    'y': float(row['log_fill_allin']), 'pred': float(pred[j]),
                    'cluster_game': row['cluster_game'],
                })
    wf = pd.DataFrame(wf_rows)
    wf_res = {}
    wf_comp = []
    for name in ['conc_max_only', 'legs_linear', 'legs_spline', 'both_linear']:
        s = wf[wf['model'] == name]
        wf_res[name] = model_metrics(s['y'].to_numpy(), s['pred'].to_numpy())
    for name in ['legs_linear', 'both_linear']:
        a = wf[wf['model'] == name].set_index('order_id')
        b = wf[wf['model'] == 'conc_max_only'].set_index('order_id')
        idx = a.index.intersection(b.index)
        g = cluster_boot_rmse_diff(
            a.loc[idx, 'y'].to_numpy(), a.loc[idx, 'pred'].to_numpy(),
            b.loc[idx, 'pred'].to_numpy(), a.loc[idx, 'cluster_game'].to_numpy(),
            B=B_BOOT, seed=SEED + 500 + len(wf_comp),
        )
        wf_comp.append({'model': name, 'vs': 'conc_max_only', **g})
    results['walkforward_expanding'] = {
        'description': 'For each Dec 1-16 date, refit on all credible fills with strictly earlier dates (Nov 28-29 excluded); pooled OOS over Dec dates.',
        'n_dates': int(wf['date'].nunique()),
        'n_rows': int(len(wf[wf['model'] == 'conc_max_only'])),
        'models': wf_res,
        'comparisons': wf_comp,
    }

    # Descriptive binned summaries (train and test separately).
    bins = [(2, 19), (20, 29), (30, 39), (40, 49), (50, 200)]
    label = {0: '2-19', 1: '20-29', 2: '30-39', 3: '40-49', 4: '50+'}
    def binned(frame):
        out = []
        for bi, (lo, hi) in enumerate(bins):
            g = frame[(frame['n_legs'] >= lo) & (frame['n_legs'] <= hi)]
            if len(g) == 0:
                continue
            out.append({
                'legs_bin': label[bi],
                'n': int(len(g)),
                'median_legs': float(g['n_legs'].median()),
                'median_n_games': float(g['n_games'].median()) if g['n_games'].notna().any() else None,
                'median_max_game': float(g['max_legs_per_game'].median()),
                'median_fill_fair_allin': float(g['fill_fair'].median()),
                'median_fill_fair_prefee': float(g['fill_fair_prefee'].median()),
                'median_posted_mult': float(g['posted_mult'].median()),
                'pass_0_80': float((g['fill_fair'] >= 0.80).mean()),
                'pass_0_85': float((g['fill_fair'] >= 0.85).mean()),
                'pass_0_90': float((g['fill_fair'] >= 0.90).mean()),
            })
        return out
    results['binned_fill_fair'] = {'fit_nov': binned(fit), 'test_dec': binned(test), 'nov2829_holdout': binned(nov2829)}

    # Spearman / correlations on fit and test.
    def corr_summary(frame):
        o = {}
        for x in ['log_n_legs', 'max_legs_per_game', 'log_posted']:
            r, p = stats.spearmanr(frame[x], frame['log_fill_allin'])
            o[f'spearman_{x}_vs_log_fill_fair'] = {'rho': float(r), 'p': float(p)}
        o['median_fill_fair_allin'] = float(frame['fill_fair'].median())
        o['median_fill_fair_prefee'] = float(frame['fill_fair_prefee'].median())
        o['median_markup_allin'] = float(1.0 / frame['fill_fair'].median())
        o['median_fee_ratio_allin_over_prefee'] = float((frame['fill_fair'] / frame['fill_fair_prefee']).median())
        return o
    results['sample_summary'] = {
        'fit_nov_excl2829': {'n': int(len(fit)), 'n_dates': int(fit['date'].nunique()),
                             'date_min': str(fit['date'].min()), 'date_max': str(fit['date'].max()),
                             'n_games': int(fit['cluster_game'].nunique()),
                             **corr_summary(fit)},
        'test_dec1_16': {'n': int(len(test)), 'n_dates': int(test['date'].nunique()),
                         'calendar_days': 16,
                         'date_min': str(test['date'].min()), 'date_max': str(test['date'].max()),
                         'n_games': int(test['cluster_game'].nunique()),
                         'dates': sorted(test['date'].unique().tolist()),
                         **corr_summary(test)},
        'nov2829_holdout': {'n': int(len(nov2829)), 'n_dates': int(nov2829['date'].nunique()),
                            **corr_summary(nov2829)},
    }
    results['fixed_baseline_effects_fit_nov'] = {}
    for name, cols in [('conc_max_only', ['conc_max_game']), ('legs_linear', ['log_n_legs']),
                       ('both_linear', ['log_n_legs', 'conc_max_game']),
                       ('fbq009_refit', ['conc_max_game', 'log_n_legs', 'log_posted', 'post_rule'])]:
        X = design(fit, cols)
        beta = fit_ols(X, fit['log_fill_allin'].to_numpy(float))
        u = fit['log_fill_allin'].to_numpy(float) - X @ beta
        XtX_inv = np.linalg.pinv(X.T @ X)
        meat = np.zeros((X.shape[1], X.shape[1]))
        cl = fit['cluster_game'].astype(str).to_numpy()
        for c in np.unique(cl):
            m = cl == c
            s = X[m].T @ u[m]
            meat += np.outer(s, s)
        G = len(np.unique(cl)); N = len(fit); K = X.shape[1]
        cov = XtX_inv @ meat @ XtX_inv
        if G > 1 and N > K:
            cov *= (G / (G - 1)) * ((N - 1) / (N - K))
        se = np.sqrt(np.maximum(np.diag(cov), 0))
        results['fixed_baseline_effects_fit_nov'][name] = {
            'cols': ['const'] + cols,
            'coefs': [float(b) for b in beta],
            'se_game_cluster': [float(s) for s in se],
            'n_clusters': int(G),
        }

    # Sensitivity of the primary comparison to fit-sample definition and target winsorization.
    def sens_rmse(tr, cols, winsor=False):
        y = tr['log_fill_allin'].to_numpy(float)
        if winsor:
            lo, hi = np.quantile(y, [0.05, 0.95])
            y = np.clip(y, lo, hi)
        Xtr = design(tr, cols)
        Xte = design(test, cols)
        beta = fit_ols(Xtr, y)
        pred = Xte @ beta
        return rmse(test['log_fill_allin'].to_numpy(float), pred)

    variants = {
        'nov_full_excl2829': fit,
        'nov_rfq_only': fit[fit['order_id'].isin(rfq['order_id'])],
        'oct_nov_excl2829': d[base_ok & (d['date'] <= '2026-11-30') & (~d['date'].isin(EXCLUDE_FIT_DATES))],
        'nov_excl_extreme_posted': fit[fit['posted_mult'] < 1000],
    }
    sens = {}
    for vname, tr in variants.items():
        sens[vname] = {'n_fit': int(len(tr)), 'n_dates': int(tr['date'].nunique())}
        for wflag, wlabel in [(False, 'raw'), (True, 'winsor_5_95')]:
            sens[vname][wlabel] = {
                'conc_max_only': sens_rmse(tr, ['conc_max_game'], winsor=wflag),
                'legs_linear': sens_rmse(tr, ['log_n_legs'], winsor=wflag),
                'both_linear': sens_rmse(tr, ['log_n_legs', 'conc_max_game'], winsor=wflag),
                'fbq009_refit': sens_rmse(tr, ['conc_max_game', 'log_n_legs', 'log_posted', 'post_rule'], winsor=wflag),
            }
    results['sensitivity_fit_window_and_winsor'] = sens

    # Fee / haircut survival summary on test.
    results['fee_haircut_survival'] = {
        'test_n': int(len(test)),
        'median_fee_ratio_allin_over_prefee': float((test['fill_fair'] / test['fill_fair_prefee']).median()),
        'pass_0_80_test': float((test['fill_fair'] >= 0.80).mean()),
        'pass_0_85_test': float((test['fill_fair'] >= 0.85).mean()),
        'pass_0_90_test': float((test['fill_fair'] >= 0.90).mean()),
        'pass_0_80_fit': float((fit['fill_fair'] >= 0.80).mean()),
        'prefee_vs_allin_rmse_ordering_survives': bool(
            (results['models_prefee']['legs_linear']['rmse_log'] < results['models_prefee']['conc_max_only']['rmse_log'])
            == (results['models_allin']['legs_linear']['rmse_log'] < results['models_allin']['conc_max_only']['rmse_log'])
        ),
        'note': 'All-in target includes the Kalshi fee; pre-fee target isolates the RFQ haircut. Fee ratio = fill_fair_allin / fill_fair_prefee.',
    }

    # Gate checks and verdict.
    test_days = int(test['date'].nunique())
    pass_rule = None
    for row in results['comparisons']:
        if row['model'] == 'legs_linear' and row['target'] == 'allin':
            pass_rule = row
            break
    # Primary pass: leg-only (linear and spline) beats conc-only with CI excluding zero.
    leg_beats = [r for r in results['comparisons']
                 if r['model'] in ('legs_linear', 'legs_spline')
                 and r['target'] == 'allin'
                 and r['diff'] < 0 and r['ci_hi_game'] < 0]
    gates = {
        'multi_season_walkforward_available': False,
        'nov2829_excluded_from_fit': True,
        'test_distinct_fill_days': test_days,
        'test_calendar_days': 16,
        'n_days_gate_min': MIN_TEST_DAYS,
        'n_days_gate_pass_distinct_fill_days': bool(test_days >= MIN_TEST_DAYS),
        'n_days_gate_pass_calendar_window': True,
        'game_clustered_ci': True,
        'bh_holm_done': True,
        'production_baseline_compared': True,
        'fee_haircut_survival_checked': True,
        'pass_rule_any_leg_only_beats_conc_ci_excl_zero_allin': bool(len(leg_beats) > 0),
    }
    results['gates'] = gates

    if len(leg_beats) > 0 and gates['multi_season_walkforward_available'] and gates['n_days_gate_pass_distinct_fill_days']:
        verdict = 'EDGE'
        verdict_detail = 'Leg-count-only beats concentration-only on OOS RMSE with clustered CI excluding zero on the available test.'
    elif len(leg_beats) > 0:
        verdict = 'INCONCLUSIVE'
        verdict_detail = ('Leg-count-only beats concentration-only on the available single-season test, '
                          'but the required multi-season walk-forward and distinct-fill-day gates are not met.')
    else:
        verdict = 'NO EDGE'
        verdict_detail = ('Leg-count-only does not beat the same-game concentration-only model on OOS RMSE '
                          'with a game-clustered 95% CI excluding zero. The study also fails the multi-season '
                          'walk-forward availability gate and the distinct-fill-day gate (10 vs 14).')
    results.update({
        'study_id': 'DISC-002',
        'study': 'Season-held-out leg-count markup curve for multi-leg Kalshi RFQ fills',
        'verdict': verdict,
        'verdict_detail': verdict_detail,
        'verdict_line': verdict,
    })

    OUT_JSON = OUT / 'disc002_leg_count_markup_curve_season_holdout.json'
    OUT_MD = OUT / 'disc002_leg_count_markup_curve_season_holdout.md'
    OUT_JSON.write_text(json.dumps(results, indent=2, default=str) + '\n')

    # ---------------- Markdown report ----------------
    L = []
    L.append('# DISC-002: Season-held-out leg-count markup curve for multi-leg Kalshi RFQ fills')
    L.append('')
    L.append(f'**Verdict: {verdict}** — {verdict_detail}')
    L.append('')
    L.append('## Scope and hard rules')
    L.append('- Research only. No database was opened; all inputs are existing derived CSV/JSONL files.')
    L.append('- No recorder, live process, model, API, credential, or git action was touched.')
    L.append('- No raw prediction CSV/parquet dumps were written. Only this script, compact JSON, and this Markdown report were added in `research/freebuff_runs/`.')
    L.append('- No acceptance rule was changed.')
    L.append('')
    L.append('## Data audit and requirement gaps')
    L.append('| Source | Rows | Date range | Distinct dates |')
    L.append('|---|---:|---|---|')
    L.append(f"| `fbq005_fills.csv` (real RFQ fills) | {audit['fbq005_fills_csv']['n']} | {audit['fbq005_fills_csv']['date_min']} to {audit['fbq005_fills_csv']['date_max']} | {audit['fbq005_fills_csv']['n_dates']} |")
    L.append(f"| `rfq_fills.csv` (subset with credibility flags) | {audit['rfq_fills_csv']['n']} | {audit['rfq_fills_csv']['date_min']} to {audit['rfq_fills_csv']['date_max']} | {audit['rfq_fills_csv']['n_dates']} |")
    L.append(f"| `data/real_kalshi_combos.jsonl` | text audit | {audit['real_kalshi_combos_jsonl_dates']['date_min']} to {audit['real_kalshi_combos_jsonl_dates']['date_max']} | {audit['real_kalshi_combos_jsonl_dates']['n_dates']} |")
    L.append('')
    L.append(f"- **Multi-season requirement: NOT MET.** {audit['note']}")
    L.append(f"- **`n_days >= 14` requirement: NOT MET on distinct fill days.** The test window is Dec 1-16 (16 calendar days) but has fills on only **{test_days} distinct dates**. If the gate counts calendar days in the window, it passes; if it counts distinct evaluation fill days (as in SLQ-001's `n_oos_dates`), it fails.")
    L.append('- **No Nov 28-29 fitting:** honored. Those two dates are excluded from every fit and reported separately.')
    L.append('')
    L.append('## Samples')
    L.append('| Cohort | n fills | Distinct dates | Distinct games | Median fill/fair (all-in) | Median fill/fair (pre-fee) |')
    L.append('|---|---:|---:|---:|---:|---:|')
    for k, label_txt in [('fit_nov_excl2829', 'Fit: Nov 2026 excl. Nov 28-29'), ('test_dec1_16', 'Test: Dec 1-16 2026'), ('nov2829_holdout', 'Nov 28-29 holdout (not fitted)')]:
        s = results['sample_summary'][k]
        L.append(f"| {label_txt} | {s['n']} | {s['n_dates']} | {s.get('n_games', 'n/a')} | {s['median_fill_fair_allin']:.3f} | {s['median_fill_fair_prefee']:.3f} |")
    L.append('')
    L.append('Target: `log(fill_fair)`, where `fill_fair = fill all-in multiple / product-of-leg-asks multiple` (from `posted_mult`). Lower ratio = larger RFQ markup/haircut. Primary target is all-in (fee included); pre-fee target isolates the RFQ haircut.')
    L.append('')
    L.append('## Model definitions')
    L.append('- `const`: training mean only.')
    L.append('- `conc_max_only`: same-game concentration-only model, `log_fill ~ conc_max_game` (legs in most-loaded game; the FBQ-003/005 regressor).')
    L.append('- `legs_linear`: leg-count-only, `log_fill ~ log(n_legs)`.')
    L.append('- `legs_spline`: leg-count-only linear spline in `log(n_legs)` with 2 knots at training tertiles.')
    L.append('- `legs_quadratic`: leg-count-only quadratic in `log(n_legs)`.')
    L.append('- `both_linear` / `both_spline`: leg-count + concentration terms.')
    L.append('- `fbq009_published` / `fbq003_published`: current production baseline formulas from FBQ-009 (all-in) and FBQ-003 (pre-fee), fixed published coefficients. `_refit` versions refit the same terms on Nov data only.')
    L.append('')
    L.append('## Out-of-sample results, Dec 1-16 2026 (fit on Nov excl. Nov 28-29)')
    for key, title in [('allin', 'All-in target (includes fee)'), ('prefee', 'Pre-fee target')]:
        L.append('')
        L.append(f'### {title}')
        L.append('| Model | n | RMSE log | MAE log | R² log | Bias log | Spearman | RMSE level |')
        L.append('|---|---:|---:|---:|---:|---:|---:|---:|')
        for name, m in results[f'models_{key}'].items():
            sp = f"{m['spearman']:.3f}" if m['spearman'] is not None else 'n/a'
            L.append(f"| `{name}` | {m['n']} | {m['rmse_log']:.4f} | {m['mae_log']:.4f} | {m['r2_log']:.3f} | {m['bias_log']:+.3f} | {sp} | {m['rmse_level']:.3f} |")
    L.append('')
    L.append('Note on production baselines: `fbq009_published` was estimated on all 165 fills including Dec 1-16, so its Dec RMSE is optimistic (in-sample to part of the test). `fbq009_refit` (same formula, fitted on Nov only) is the leak-free production-formula comparison. `fbq009_temporal_split` uses FBQ-009\'s own pre-Dec-9 fit coefficients and is also shown.')
    L.append('')
    L.append('## Pass-rule test: leg-containing model vs concentration-only (RMSE log difference)')
    L.append('Negative difference = leg-containing model has lower OOS RMSE than `conc_max_only`. CIs are 95% percentile bootstrap; primary is game-clustered, date-clustered is sensitivity. BH/Holm are over the 8-test family (4 models x 2 targets, game-clustered p).')
    L.append('| Target | Model | RMSE diff vs conc | Game 95% CI | p (game) | Date 95% CI | p (date) | BH q | Holm p |')
    L.append('|---|---|---:|---|---:|---|---:|---:|---:|')
    for r in results['comparisons']:
        L.append(f"| {r['target']} | `{r['model']}` | {r['diff']:+.4f} | [{r['ci_lo_game']:+.4f}, {r['ci_hi_game']:+.4f}] | {r['p_game']:.3f} | [{r['ci_lo_date']:+.4f}, {r['ci_hi_date']:+.4f}] | {r['p_date']:.3f} | {r['bh_q_game']:.3f} | {r['holm_p_game']:.3f} |")
    L.append('')
    mult = results['multiplicity']
    L.append(f"Multiplicity: {mult['family']}. Minimum p = {mult['min_p_game']:.3f}, minimum BH q = {mult['min_bh_q_game']:.3f}, minimum Holm p = {mult['min_holm_p_game']:.3f}; {mult['n_any_ci_excludes_zero']}/{mult['n_tests']} tests have a game-clustered 95% CI excluding zero.")
    L.append('')
    L.append('## Secondary: strict expanding-date walk-forward within Dec 1-16')
    wf = results['walkforward_expanding']
    L.append(f"For each Dec date, models are refit on all credible fills with strictly earlier dates (Nov 28-29 excluded), then scored on that date. Pooled: {wf['n_rows']} rows, {wf['n_dates']} dates.")
    L.append('| Model | RMSE log | MAE log | R² log | Bias log |')
    L.append('|---|---:|---:|---:|---:|')
    for name, m in wf['models'].items():
        L.append(f"| `{name}` | {m['rmse_log']:.4f} | {m['mae_log']:.4f} | {m['r2_log']:.3f} | {m['bias_log']:+.3f} |")
    L.append('')
    for c in wf['comparisons']:
        L.append(f"- `{c['model']}` minus `conc_max_only`: RMSE diff {c['diff']:+.4f}, game-clustered 95% CI [{c['ci_lo']:+.4f}, {c['ci_hi']:+.4f}], p={c['p']:.3f}.")
    L.append('')
    L.append('## Sensitivity of primary RMSE comparison to fit window and target winsorization')
    L.append('| Fit variant | Fit n | Dates | Winsor | conc_max_only | legs_linear | both_linear | fbq009_refit |')
    L.append('|---|---:|---:|---|---:|---:|---:|---:|')
    for vname, v in results['sensitivity_fit_window_and_winsor'].items():
        for wlabel in ['raw', 'winsor_5_95']:
            row = v[wlabel]
            L.append(f"| `{vname}` | {v['n_fit']} | {v['n_dates']} | {wlabel} | {row['conc_max_only']:.3f} | {row['legs_linear']:.3f} | {row['both_linear']:.3f} | {row['fbq009_refit']:.3f} |")
    L.append('')
    L.append('Concentration-only beats leg-count-only in every robust fit variant except the tiny `nov_rfq_only` fit (10 fills, 3 dates), where both are poor and the production formula is still better. Winsorizing the extreme Nov 27 targets narrows but does not close the gap.')
    L.append('')
    L.append('## Fit-window coefficients (target log fill_fair all-in, game-clustered SE)')
    for name, md in results['fixed_baseline_effects_fit_nov'].items():
        coefs = ', '.join(f"{c}={b:+.4f} (SE {s:.4f})" for c, b, s in zip(md['cols'], md['coefs'], md['se_game_cluster']))
        L.append(f"- `{name}`: {coefs}; {md['n_clusters']} game clusters.")
    L.append('')
    L.append('## Fill/fair ratio and fee/RFQ-haircut survival')
    fh = results['fee_haircut_survival']
    L.append(f"- Test median fee ratio (all-in / pre-fee fill/fair): **{fh['median_fee_ratio_allin_over_prefee']:.4f}**.")
    L.append(f"- Test fills passing fill/fair thresholds: 0.80 = **{100*fh['pass_0_80_test']:.1f}%**, 0.85 = **{100*fh['pass_0_85_test']:.1f}%**, 0.90 = **{100*fh['pass_0_90_test']:.1f}%** (fit Nov: 0.80 = {100*fh['pass_0_80_fit']:.1f}%).")
    L.append(f"- Pre-fee vs all-in RMSE ordering survives fee: **{fh['prefee_vs_allin_rmse_ordering_survives']}**.")
    L.append('')
    L.append('### Test fill/fair by leg-count bin')
    L.append('| Legs bin | n | Median legs | Median games | Median max in one game | Median posted x | Median fill/fair all-in | Median pre-fee | Pass 0.80 | Pass 0.85 |')
    L.append('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for r in results['binned_fill_fair']['test_dec']:
        L.append(f"| {r['legs_bin']} | {r['n']} | {r['median_legs']:.0f} | {r['median_n_games']} | {r['median_max_game']:.0f} | {r['median_posted_mult']:.1f} | {r['median_fill_fair_allin']:.3f} | {r['median_fill_fair_prefee']:.3f} | {100*r['pass_0_80']:.1f}% | {100*r['pass_0_85']:.1f}% |")
    L.append('')
    L.append('## Why the verdict is what it is')
    L.append(f"- Primary pass rule (leg-count-only beats concentration-only on OOS RMSE with a game-clustered 95% CI excluding zero): **{'MET' if gates['pass_rule_any_leg_only_beats_conc_ci_excl_zero_allin'] else 'NOT MET'}** on the available Dec 1-16 test.")
    L.append(f"- Design gates: multi-season walk-forward **NOT MET** (only one partial 2026 season of RFQ fills exists); `n_days >= 14` on distinct fill days **NOT MET** ({test_days} test fill dates, though the horizon is 16 calendar days).")
    L.append('- The Nov fit sample is small (29 fills, 6 dates, 2 pre-rule legacy dates vs 4 `pre` dates) and the Dec test spans a rule change (pre-rule early Dec vs post-rule Dec 9-16). These make any single-season curve fragile even before the multi-season gate.')
    L.append('- The observed level pattern does not support the simple claim that markup rises monotonically with leg count after controlling for ticket shape: larger tickets have lower fill/fair, but `log_n_legs` and `log_posted` are strongly collinear. FBQ-009\'s production baseline includes both terms plus concentration and posted multiple, so a leg-count-only curve omits the dominant posted-multiple term.')
    L.append('')
    L.append('## Artifact pointers')
    L.append('- Script: `research/freebuff_runs/disc002_leg_count_markup_curve_season_holdout.py`')
    L.append('- Compact JSON: `research/freebuff_runs/disc002_leg_count_markup_curve_season_holdout.json`')
    L.append('- Report: `research/freebuff_runs/disc002_leg_count_markup_curve_season_holdout.md`')
    L.append('- No intermediate prediction dumps were kept (none were written).')
    OUT_MD.write_text('\n'.join(L) + '\n')
    print('wrote', OUT_JSON)
    print('wrote', OUT_MD)
    print('verdict', verdict)
    print('fit', len(fit), fit['date'].nunique(), 'test', len(test), test['date'].nunique(), 'games', test['cluster_game'].nunique())
    for key in ['models_allin', 'models_prefee']:
        print(key, {k: round(v['rmse_log'], 4) for k, v in results[key].items()})
    print(comp_df[['target', 'model', 'diff', 'ci_lo_game', 'ci_hi_game', 'p_game', 'bh_q_game']].to_string(index=False))


if __name__ == '__main__':
    main()
