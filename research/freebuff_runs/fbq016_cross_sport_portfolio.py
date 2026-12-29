#!/usr/bin/env python3
"""FBQ-016: Cross-sport / cross-slate portfolio correlation, variance decomposition,
3-sport RFQ tax decomposition, and portfolio construction simulation.

Read-only inputs (no DB, no live calls, writes only under research/freebuff_runs/):
  research/freebuff_runs/rfq_fills.csv
  research/freebuff_runs/fs_parlay_legs.parquet
  research/freebuff_runs/fs_parlay_forward_legs.parquet
  data/real_kalshi_combos.jsonl

All fitting uses pre-2025-26 / pre-rule dates and excludes Nov 28-29 (2026).
OOS = 2025-26 and 2026-27 forward (frozen rule, no refit).
"""
import collections
import json
import math
import os
import re
import warnings
from itertools import permutations

import numpy as np
import pandas as pd
from scipy import stats as sst

warnings.filterwarnings('ignore')

ROOT = '/workspace/master-betting'
OUT = f'{ROOT}/research/freebuff_runs'
SEED = 20261216
B = 1000
FEE_RATE = 0.07
FRAC = 0.05  # fixed fraction of bankroll per slate for log-wealth / drawdown

CSV_FILLS = f'{OUT}/rfq_fills.csv'
LEGS_FILES = [f'{OUT}/fs_parlay_legs.parquet', f'{OUT}/fs_parlay_forward_legs.parquet']
COMBOS = f'{ROOT}/data/real_kalshi_combos.jsonl'

RNG = np.random.default_rng(SEED)


def log(*a):
    print(*a, flush=True)


def finite(x):
    try:
        v = float(x)
    except Exception:
        return None
    return v if math.isfinite(v) else None


def sanitize(o):
    """Recursively make JSON-safe with no NaN/Inf tokens."""
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return finite(o)
    if o is None:
        return None
    if isinstance(o, str):
        return o
    if pd.isna(o):
        return None
    return str(o)


def fee_per_contract(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return FEE_RATE * p * (1.0 - p)


def boot_ci_stat(vals, clusters, stat_fn, B=B, seed=SEED):
    """Percentile bootstrap over clusters (dates). Returns (lo, hi)."""
    df = pd.DataFrame({'v': np.asarray(vals, float), 'c': np.asarray(clusters).astype(str)})
    groups = [g['v'].to_numpy(float) for _, g in df.groupby('c', sort=False)]
    G = len(groups)
    if G < 4:
        return None, None
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        ix = rng.integers(0, G, G)
        arr = np.concatenate([groups[i] for i in ix])
        try:
            out[b] = float(stat_fn(arr))
        except Exception:
            out[b] = np.nan
    ok = np.isfinite(out)
    if ok.sum() < 20:
        return None, None
    return float(np.nanpercentile(out[ok], 2.5)), float(np.nanpercentile(out[ok], 97.5))


def boot_paired_ci(a, b, dates, stat_fn, B=B, seed=SEED):
    """Date-cluster paired bootstrap CI for stat_fn(a,b) and two-sided p."""
    df = pd.DataFrame({'a': np.asarray(a, float), 'b': np.asarray(b, float),
                       'c': np.asarray(dates).astype(str)})
    groups = [(g['a'].to_numpy(float), g['b'].to_numpy(float)) for _, g in df.groupby('c', sort=False)]
    G = len(groups)
    if G < 4:
        return None, None, None
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for i in range(B):
        ix = rng.integers(0, G, G)
        aa = np.concatenate([groups[j][0] for j in ix])
        bb = np.concatenate([groups[j][1] for j in ix])
        try:
            out[i] = float(stat_fn(aa, bb))
        except Exception:
            out[i] = np.nan
    ok = np.isfinite(out)
    if ok.sum() < 20:
        return None, None, None
    lo = float(np.percentile(out[ok], 2.5))
    hi = float(np.percentile(out[ok], 97.5))
    # two-sided bootstrap p for difference from 0 (or 1 for ratios)
    p = float(2 * min((out[ok] <= 0).mean(), (out[ok] >= 0).mean()))
    return lo, hi, p


def bh_q(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    order = np.argsort(pv)
    m = len(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    ranked = np.clip(ranked, 0, 1)
    out = np.empty(m)
    out[order] = ranked
    q[ok] = out
    return q


def holm_adj(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    m = len(pv)
    ranked = pv[order] * (m - np.arange(m))
    for i in range(1, m):
        ranked[i] = max(ranked[i], ranked[i - 1])
    ranked = np.clip(ranked, 0, 1)
    res = np.empty(m)
    res[order] = ranked
    out[ok] = res
    return out


def ols_cluster(y, X, cluster, names):
    """OLS with cluster-robust covariance and date-bootstrap coefficient CIs."""
    y = np.asarray(y, float)
    X = np.asarray(X, float)
    cl = np.asarray(cluster).astype(str)
    n, k = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)
    beta = XtX_inv @ (X.T @ y)
    resid = y - X @ beta
    uniq, inv = np.unique(cl, return_inverse=True)
    G = len(uniq)
    meat = np.zeros((k, k))
    for g in range(G):
        m = inv == g
        Xg = X[m]
        ug = resid[m]
        s = Xg.T @ ug
        meat += np.outer(s, s)
    scale = (G / max(G - 1, 1)) * ((n - 1) / max(n - k, 1))
    cov = scale * (XtX_inv @ meat @ XtX_inv)
    se = np.sqrt(np.maximum(np.diag(cov), 0))
    dof = max(G - 1, 1)
    tval = beta / np.where(se > 0, se, np.nan)
    pval = 2 * sst.t.sf(np.abs(tval), dof)
    r2 = 1 - float(np.sum(resid ** 2) / np.sum((y - y.mean()) ** 2))
    # date bootstrap CIs
    rng = np.random.default_rng(SEED)
    boots = np.full((300, k), np.nan)
    idx_groups = [np.where(inv == g)[0] for g in range(G)]
    for b in range(300):
        pick = rng.integers(0, G, G)
        idx = np.concatenate([idx_groups[j] for j in pick])
        Xb, yb = X[idx], y[idx]
        try:
            boots[b] = np.linalg.pinv(Xb.T @ Xb) @ (Xb.T @ yb)
        except Exception:
            pass
    out = []
    for j, nm in enumerate(names):
        okb = np.isfinite(boots[:, j])
        lo = float(np.percentile(boots[okb, j], 2.5)) if okb.sum() > 20 else None
        hi = float(np.percentile(boots[okb, j], 97.5)) if okb.sum() > 20 else None
        out.append(dict(term=nm, coef=finite(beta[j]), se_cluster=finite(se[j]),
                        p=finite(pval[j]), ci_lo=lo, ci_hi=hi))
    return beta, resid, r2, out, G


def ticket_return(asks, hits):
    """Return per $1 staked on a parlay ticket, with Kalshi taker fee."""
    p = float(np.prod(np.asarray(asks, float)))
    cost = p + float(fee_per_contract(p))
    win = bool(np.all(np.asarray(hits, float) > 0.5))
    return (1.0 / cost - 1.0) if win else -1.0, cost - p


def max_drawdown(returns, frac=FRAC):
    r = np.asarray(returns, float)
    w = np.cumprod(1.0 + frac * r)
    peak = np.maximum.accumulate(np.concatenate([[1.0], w]))[1:]
    dd = 1.0 - w / peak
    return float(np.max(dd)) if len(dd) else 0.0


def sharpe(r):
    r = np.asarray(r, float)
    s = np.std(r, ddof=1)
    return float(np.mean(r) / s * math.sqrt(252)) if s > 1e-12 else None


# ----------------------------------------------------------------------------
# PART 1: Cross-sport date-level return correlations
# ----------------------------------------------------------------------------
def part1_correlations():
    log('Part 1: load legs and build date x sport returns')
    frames = []
    for f in LEGS_FILES:
        cols = ['sport', 'season', 'date', 'gid', 'ask', 'fair', 'hit']
        df = pd.read_parquet(f, columns=cols)
        if 'legs_source' not in df.columns:
            pass
        # normalize season label for forward file
        if 'forward' in os.path.basename(f):
            df['season'] = '2026-27-Dec'
            df['source_file'] = 'fs_parlay_forward_legs'
        else:
            df['source_file'] = 'fs_parlay_legs'
        frames.append(df)
    legs = pd.concat(frames, ignore_index=True)
    legs['date'] = legs['date'].astype(str)
    legs = legs.dropna(subset=['ask', 'fair', 'hit'])
    legs['ask'] = legs['ask'].astype(float)
    legs['fair'] = legs['fair'].astype(float)
    legs['hit'] = legs['hit'].astype(float)
    # exclude Nov 28-29 from every computation to respect no-fit rule
    excl = legs['date'].isin(['2026-11-28', '2026-11-29'])
    legs = legs[~excl].copy()
    legs['fee'] = fee_per_contract(legs['ask'].to_numpy())
    legs['cost'] = legs['ask'] + legs['fee']
    legs['profit'] = legs['hit'] - legs['cost']
    legs['ret'] = legs['profit'] / legs['cost']
    legs['resid'] = legs['hit'] - legs['fair']
    legs['weekday'] = pd.to_datetime(legs['date']).dt.dayofweek

    agg = legs.groupby(['season', 'date', 'sport'], as_index=False).agg(
        n=('ret', 'size'), ret=('ret', 'mean'), resid=('resid', 'mean'),
        hit=('hit', 'mean'), ask=('ask', 'mean'), fair=('fair', 'mean'),
        weekday=('weekday', 'first'))
    log(f'  legs rows={len(legs):,} date-sport cells={len(agg):,} seasons={sorted(legs.season.unique())}')

    sports = ['NBA', 'NHL', 'NCAAB', 'NFL']
    seasons = ['2023-24', '2024-25', '2025-26', '2026-27-Dec']
    tests = []
    corr_rows = []
    for metric in ['ret', 'resid']:
        for season in seasons + ['ALL']:
            sub = agg if season == 'ALL' else agg[agg.season == season]
            pv = sub.pivot_table(index='date', columns='sport', values=metric)
            for i in range(len(sports)):
                for j in range(i + 1, len(sports)):
                    a, b = sports[i], sports[j]
                    if a not in pv.columns or b not in pv.columns:
                        continue
                    x = pv[[a, b]].dropna()
                    n = len(x)
                    if n < 10:
                        continue
                    r, p = sst.pearsonr(x[a], x[b])
                    dates = x.index.to_numpy()
                    # date-cluster bootstrap on correlation
                    xa = x[a].to_numpy(); xb = x[b].to_numpy()
                    rng = np.random.default_rng(SEED)
                    bs = []
                    for _ in range(B):
                        ix = rng.integers(0, n, n)
                        va, vb = xa[ix], xb[ix]
                        if np.std(va) > 1e-12 and np.std(vb) > 1e-12:
                            bs.append(np.corrcoef(va, vb)[0, 1])
                    lo = float(np.percentile(bs, 2.5)) if len(bs) > 30 else None
                    hi = float(np.percentile(bs, 97.5)) if len(bs) > 30 else None
                    spearman = float(sst.spearmanr(xa, xb).statistic)
                    corr_rows.append(dict(metric=metric, season=season, pair=f'{a}-{b}',
                                          n_dates=int(n), pearson=finite(r), p=finite(p),
                                          ci_lo=finite(lo), ci_hi=finite(hi),
                                          spearman=finite(spearman)))
                    tests.append(dict(test=f'corr_{metric}_{season}_{a}-{b}', p=finite(p)))
            # equal-weight 3-sport variance decomposition (NBA, NHL, NCAAB)
            tri = ['NBA', 'NHL', 'NCAAB']
            if all(s in pv.columns for s in tri):
                x = pv[tri].dropna()
                if len(x) >= 10:
                    w = np.ones(3) / 3.0
                    R = x.to_numpy()
                    port = R @ w
                    var_port = float(np.var(port, ddof=1))
                    var_ind = float(np.sum((w ** 2) * np.var(R, axis=0, ddof=1)))
                    cov_share = 1.0 - var_ind / var_port if var_port > 0 else None
                    rng = np.random.default_rng(SEED)
                    bs = []
                    for _ in range(B):
                        ix = rng.integers(0, len(R), len(R))
                        Rb = R[ix]
                        vp = float(np.var(Rb @ w, ddof=1))
                        vi = float(np.sum((w ** 2) * np.var(Rb, axis=0, ddof=1)))
                        if vp > 0:
                            bs.append(1.0 - vi / vp)
                    lo = float(np.percentile(bs, 2.5)) if len(bs) > 30 else None
                    hi = float(np.percentile(bs, 97.5)) if len(bs) > 30 else None
                    # pairwise average
                    corr_rows.append(dict(metric=metric, season=season, pair='3sport_equal_weight',
                                          n_dates=int(len(x)), pearson=None, p=None,
                                          ci_lo=None, ci_hi=None, spearman=None,
                                          variance_cov_share=finite(cov_share),
                                          cov_share_ci_lo=finite(lo), cov_share_ci_hi=finite(hi),
                                          var_port=finite(var_port), var_independent=finite(var_ind)))
    # FDR across correlation tests
    cdf = pd.DataFrame(corr_rows)
    pv = cdf['p'].to_numpy(float)
    cdf['q_bh'] = bh_q(pv)
    cdf['q_holm'] = holm_adj(pv)
    # weekday / weekend correlations (pooled ret, pairs available)
    weekday_rows = []
    for metric in ['ret', 'resid']:
        pv = agg[agg.season != '2026-27-Dec'].pivot_table(index=['date', 'weekday'], columns='sport', values=metric).reset_index()
        for a, b in [('NBA', 'NHL'), ('NBA', 'NCAAB'), ('NHL', 'NCAAB'), ('NBA', 'NFL'), ('NCAAB', 'NFL')]:
            if a not in pv.columns or b not in pv.columns:
                continue
            x = pv.dropna(subset=[a, b]).copy()
            for label, mask in [('weekend', x.weekday >= 5), ('weekday', x.weekday < 5)]:
                y = x[mask]
                if len(y) >= 10:
                    r, p = sst.pearsonr(y[a], y[b])
                    weekday_rows.append(dict(metric=metric, pair=f'{a}-{b}', slice=label,
                                             n_dates=int(len(y)), pearson=finite(r), p=finite(p)))
    # public-side / weekday return bias by sport
    bias_rows = []
    for sport in sports:
        for season in ['2023-24', '2024-25', '2025-26', '2026-27-Dec', 'ALL']:
            sub = legs if season == 'ALL' else legs[legs.season == season]
            sub = sub[sub.sport == sport]
            if len(sub) < 50:
                continue
            for label, mask in [('all', np.ones(len(sub), bool)),
                                ('weekend', sub['weekday'].to_numpy() >= 5),
                                ('weekday', sub['weekday'].to_numpy() < 5)]:
                y = sub[mask]
                if len(y) < 30:
                    continue
                bias_rows.append(dict(sport=sport, season=season, slice=label, n_legs=int(len(y)),
                                      mean_ret=finite(y['ret'].mean()), mean_resid=finite(y['resid'].mean()),
                                      mean_fair=finite(y['fair'].mean()), hit=finite(y['hit'].mean())))
    # raw combo overlap: same-date repeated legs across RFQ fills
    fills = pd.read_csv(CSV_FILLS)
    id2date = dict(zip(fills['order_id'], fills['slate_date']))
    raw = {}
    with open(COMBOS) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            oid = o.get('order_id')
            if oid and isinstance(o.get('legs'), list):
                tick = [x.get('ticker') for x in o['legs']
                        if isinstance(x, dict) and x.get('ticker')]
                if tick:
                    raw.setdefault(oid, tick)
    by_slate = collections.defaultdict(list)
    for oid, tick in raw.items():
        d = id2date.get(oid)
        if d:
            by_slate[d].append(tick)
    overlap_rows = []
    for d, tickets in sorted(by_slate.items()):
        if d in ('2026-11-28', '2026-11-29'):
            continue
        c = collections.Counter(t for x in tickets for t in x)
        tot = sum(c.values())
        extra = sum(v - 1 for v in c.values() if v > 1)
        uniq = len(c)
        overlap_rows.append(dict(slate_date=d, tickets=len(tickets), total_legs=int(tot),
                                 unique_legs=int(uniq), extra_leg_exposure=int(extra),
                                 extra_exposure_share=finite(extra / tot) if tot else None,
                                 max_leg_multiple=int(max(c.values())) if c else 0,
                                 pair_share_duplicate_legs=finite(1 - uniq / tot) if tot else None))
    ov_df = pd.DataFrame(overlap_rows)
    overlap_summary = dict(
        n_slates=int(len(ov_df)),
        total_tickets=int(ov_df['tickets'].sum()) if len(ov_df) else 0,
        total_legs=int(ov_df['total_legs'].sum()) if len(ov_df) else 0,
        unique_legs=int(ov_df['unique_legs'].sum()) if len(ov_df) else 0,
        extra_exposure_share=finite(ov_df['extra_leg_exposure'].sum() / ov_df['total_legs'].sum())
        if len(ov_df) and ov_df['total_legs'].sum() else None,
        max_leg_multiple=int(ov_df['max_leg_multiple'].max()) if len(ov_df) else 0,
        by_slate=overlap_rows,
    )
    return dict(correlations=corr_rows, corr_table=cdf.to_dict(orient='records'),
                test_list=tests, weekday=weekday_rows, bias=bias_rows,
                overlap=overlap_summary, n_legs_rows=int(len(legs)),
                n_dates=int(legs['date'].nunique()))


# ----------------------------------------------------------------------------
# PART 2: 3-sport RFQ fill/fair penalty decomposition
# ----------------------------------------------------------------------------
def part2_rfq():
    log('Part 2: RFQ decomposition')
    d = pd.read_csv(CSV_FILLS)
    d = d[d['credible'].astype(str).str.lower() == 'true'].copy()
    d['slate_date'] = d['slate_date'].astype(str)
    # Dec 1-16 study cohort; excludes Nov 28-29 by construction
    d = d[d['slate_date'] >= '2026-12-01'].copy()
    d['three_sport'] = (d['n_sports'] >= 3).astype(float)
    d['two_sport'] = (d['n_sports'] == 2).astype(float)
    d['log_fill'] = np.log(np.clip(d['fill_fair_a'].fillna(1e-6), 1e-6, 20.0))
    d['log_legs'] = np.log(d['n_legs'].clip(lower=1))
    d['log_posted'] = np.log(d['posted_mult'].clip(lower=1e-3))
    ttt = d['time_to_tip_min'].astype(float)
    d['ttt_missing'] = ttt.isna().astype(float)
    d['log_ttt'] = np.log1p(ttt.clip(lower=0).fillna(0))
    d['post_rule'] = (d['rule'] == 'post').astype(float)
    d['log_stake'] = np.log(d['stake_allin'].astype(float).clip(lower=1e-3))

    # descriptive buckets with date-bootstrapped medians
    desc = []
    for key in ['n_sports', 'sport_composition', 'rule']:
        for val, g in d.groupby(key, sort=False):
            if len(g) < 5:
                continue
            med = float(g['fill_fair_a'].median())
            lo, hi = boot_ci_stat(g['fill_fair_a'], g['slate_date'], np.median, B=B)
            desc.append(dict(field=key, value=str(val), n=int(len(g)), dates=int(g.slate_date.nunique()),
                             median_fill_fair=finite(med), median_ci_lo=finite(lo),
                             median_ci_hi=finite(hi), mean_fill_fair=finite(g['fill_fair_a'].mean()),
                             median_n_legs=finite(g['n_legs'].median()),
                             median_posted=finite(g['posted_mult'].median()),
                             median_ttt=finite(g['time_to_tip_min'].median())))
    # headline raw 3 vs 1
    g3 = d[d.three_sport == 1]
    g1 = d[d.n_sports == 1]
    raw = dict(
        n=int(len(d)), dates=int(d.slate_date.nunique()),
        n_three=int(len(g3)), n_two=int((d.n_sports == 2).sum()), n_one=int(len(g1)),
        three_median=finite(g3['fill_fair_a'].median()),
        one_median=finite(g1['fill_fair_a'].median()),
        three_mean_log=finite(g3['log_fill'].mean()),
        one_mean_log=finite(g1['log_fill'].mean()),
        raw_log_gap=finite(g3['log_fill'].mean() - g1['log_fill'].mean()),
        raw_ratio_medians=finite(g3['fill_fair_a'].median() / g1['fill_fair_a'].median()),
    )
    raw['three_median_ci'] = list(boot_ci_stat(g3['fill_fair_a'], g3['slate_date'], np.median, B=B))
    raw['one_median_ci'] = list(boot_ci_stat(g1['fill_fair_a'], g1['slate_date'], np.median, B=B))

    # primary controlled OLS: log_fill ~ sport dummies + controls
    feat = ['three_sport', 'two_sport', 'log_legs', 'log_posted', 'log_ttt',
            'ttt_missing', 'post_rule']
    X = np.column_stack([np.ones(len(d))] + [d[f].astype(float).to_numpy() for f in feat])
    y = d['log_fill'].to_numpy(float)
    beta, resid, r2, terms, G = ols_cluster(y, X, d['slate_date'], ['intercept'] + feat)
    # Oaxaca-style decomposition of 3-sport vs 1-sport mean log gap
    x3 = np.array([g3[f].astype(float).mean() for f in feat])
    x1 = np.array([g1[f].astype(float).mean() for f in feat])
    bcoef = np.array([t['coef'] for t in terms[1:]])
    contrib = dict(zip(feat, (bcoef * (x3 - x1)).tolist()))
    gap_pred = terms[0]['coef'] + float(np.sum(bcoef * (x3 - x1)))  # intercept not meaningful; rebuild
    # gap in means from model = beta_three*1 + sum controls*(x3-x1) + intercept cancels
    gap_model = float(bcoef[0] * 1.0 + np.sum(bcoef[1:] * (x3[1:] - x1[1:])))
    decomposition = coef_decomp = dict(
        raw_gap_log_mean=finite(y[d.three_sport == 1].mean() - y[d.n_sports == 1].mean()),
        model_predicted_gap=finite(gap_model),
        sport_mix_residual=finite(bcoef[0]),
        explained_by_legs=finite(contrib['log_legs']),
        explained_by_posted=finite(contrib['log_posted']),
        explained_by_horizon=finite(contrib['log_ttt'] + contrib['ttt_missing']),
        explained_by_rule=finite(contrib['post_rule']),
        explained_by_two_sport=finite(contrib['two_sport']),
        xbar_diff=dict(zip(feat, (x3 - x1).tolist())),
        beta=dict(zip(feat, bcoef.tolist())),
    )
    # Shapley R2 decomposition over 5 predictor groups
    groups = {
        'sport_mix': ['three_sport', 'two_sport'],
        'leg_count': ['log_legs'],
        'posted_multiple': ['log_posted'],
        'horizon': ['log_ttt', 'ttt_missing'],
        'rule_cohort': ['post_rule'],
    }
    def r2_of(group_names):
        cols = [c for g in group_names for c in groups[g]]
        Xg = np.column_stack([np.ones(len(d))] + [d[c].astype(float).to_numpy() for c in cols])
        b = np.linalg.pinv(Xg.T @ Xg) @ (Xg.T @ y)
        r = y - Xg @ b
        return 1 - float(np.sum(r ** 2) / np.sum((y - y.mean()) ** 2))
    gnames = list(groups)
    shapley = collections.defaultdict(float)
    perms = list(permutations(gnames))
    for perm in perms:
        cur = []
        prev_r2 = 0.0
        for g in perm:
            cur.append(g)
            r2n = r2_of(cur)
            shapley[g] += (r2n - prev_r2) / len(perms)
            prev_r2 = r2n
    shapley = {k: finite(v) for k, v in shapley.items()}
    full_r2 = finite(r2_of(gnames))
    partial_r2 = {}
    for g in gnames:
        rest = [x for x in gnames if x != g]
        partial_r2[g] = finite(r2_of(gnames) - r2_of(rest))

    # robustness models
    def fit_spec(extra_feats, target='log_fill', label=''):
        Xs = np.column_stack([np.ones(len(d))] + [d[f].astype(float).to_numpy() for f in extra_feats])
        ys = d[target].to_numpy(float)
        b, r, rr2, tm, gg = ols_cluster(ys, Xs, d['slate_date'], ['intercept'] + extra_feats)
        return dict(model=label, n=int(len(d)), r2=finite(rr2), clusters=int(gg),
                    terms=tm, coef_three_sport=next((t['coef'] for t in tm if t['term'] == 'three_sport'), None),
                    p_three_sport=next((t['p'] for t in tm if t['term'] == 'three_sport'), None),
                    ci_lo_three=next((t['ci_lo'] for t in tm if t['term'] == 'three_sport'), None),
                    ci_hi_three=next((t['ci_hi'] for t in tm if t['term'] == 'three_sport'), None))
    robust = [
        fit_spec(feat, 'log_fill', 'log_fill_primary'),
        fit_spec(feat + ['log_stake'], 'log_fill', 'log_fill_plus_stake'),
        fit_spec(['three_sport', 'two_sport', 'log_legs', 'log_posted', 'post_rule'], 'log_fill', 'log_fill_no_horizon'),
        fit_spec(feat, 'fill_fair_a', 'level_fill_fair'),
    ]
    # winsorized level regression to limit outlier influence
    d['fill_wins'] = d['fill_fair_a'].clip(0.02, 2.0)
    Xw = np.column_stack([np.ones(len(d))] + [d[f].astype(float).to_numpy() for f in feat])
    bw, rw, r2w, tw, Gw = ols_cluster(d['fill_wins'], Xw, d['slate_date'], ['intercept'] + feat)
    robust.append(dict(model='level_fill_winsor_0.02_2.0', n=int(len(d)), r2=finite(r2w), clusters=int(Gw),
                       terms=tw, coef_three_sport=next((t['coef'] for t in tw if t['term'] == 'three_sport'), None),
                       p_three_sport=next((t['p'] for t in tw if t['term'] == 'three_sport'), None),
                       ci_lo_three=next((t['ci_lo'] for t in tw if t['term'] == 'three_sport'), None),
                       ci_hi_three=next((t['ci_hi'] for t in tw if t['term'] == 'three_sport'), None)))

    # Walk-forward RFQ validation: train Dec 1-8, test Dec 9-16
    tr = d[d.slate_date <= '2026-12-08'].copy()
    te = d[d.slate_date >= '2026-12-09'].copy()
    Xtr = np.column_stack([np.ones(len(tr))] + [tr[f].astype(float).to_numpy() for f in feat])
    Xte = np.column_stack([np.ones(len(te))] + [te[f].astype(float).to_numpy() for f in feat])
    ytr = tr['log_fill'].to_numpy(float)
    btr = np.linalg.pinv(Xtr.T @ Xtr) @ (Xtr.T @ ytr)
    pred = Xte @ btr
    yte = te['log_fill'].to_numpy(float)
    base = np.full(len(te), ytr.mean())
    oos = dict(
        n_train=int(len(tr)), n_test=int(len(te)),
        train_dates=int(tr.slate_date.nunique()), test_dates=int(te.slate_date.nunique()),
        rmse_model=finite(np.sqrt(np.mean((yte - pred) ** 2))),
        rmse_baseline=finite(np.sqrt(np.mean((yte - base) ** 2))),
        mae_model=finite(np.mean(np.abs(yte - pred))),
        mae_baseline=finite(np.mean(np.abs(yte - base))),
        beta_three_train=finite(btr[1]),
    )
    # actual vs predicted medians on test by n_sports
    te = te.copy()
    te['pred_fill'] = np.exp(pred)
    for ns, g in te.groupby('n_sports'):
        oos[f'actual_median_{ns}sport'] = finite(g['fill_fair_a'].median())
        oos[f'pred_median_{ns}sport'] = finite(g['pred_fill'].median())
        oos[f'n_{ns}sport'] = int(len(g))
    # leave-one-date-out OLS coefficient for three_sport
    lodo = []
    for date in sorted(d.slate_date.unique()):
        sub = d[d.slate_date != date]
        Xs = np.column_stack([np.ones(len(sub))] + [sub[f].astype(float).to_numpy() for f in feat])
        ys = sub['log_fill'].to_numpy(float)
        bs = np.linalg.pinv(Xs.T @ Xs) @ (Xs.T @ ys)
        lodo.append(dict(date=date, coef_three_sport=finite(bs[1])))
    # p-values for regression terms for multiplicity
    reg_tests = [dict(test=f'rfq_ols_{t["term"]}', p=t['p']) for t in terms]
    return dict(raw=raw, desc=desc, ols_terms=terms, r2=finite(r2), clusters=int(G),
                decomposition=decomposition, shapley_r2=shapley, partial_r2=partial_r2,
                full_r2=full_r2, robust=robust, oos_validation=oos,
                leave_one_date_out=lodo, regression_tests=reg_tests,
                predictors=feat)


# ----------------------------------------------------------------------------
# PART 3: Portfolio simulation
# ----------------------------------------------------------------------------
def part3_portfolio():
    log('Part 3: portfolio simulation')
    frames = []
    for f in LEGS_FILES:
        df = pd.read_parquet(f, columns=['sport', 'season', 'date', 'gid', 'ask', 'fair', 'hit'])
        if 'forward' in os.path.basename(f):
            df['season'] = '2026-27-Dec'
        frames.append(df)
    legs = pd.concat(frames, ignore_index=True)
    legs['date'] = legs['date'].astype(str)
    legs = legs.dropna(subset=['ask', 'fair', 'hit'])
    for c in ['ask', 'fair', 'hit']:
        legs[c] = legs[c].astype(float)
    legs = legs[~legs['date'].isin(['2026-11-28', '2026-11-29'])].copy()
    legs = legs[(legs.ask >= 0.30) & (legs.ask <= 0.98)].copy()
    legs['edge'] = legs['fair'] - legs['ask']
    # frozen selection: per date x sport, top 3 legs by ex-ante fair probability
    # (mirrors the observed RFQ leg mix: median ask 0.88, 82% of legs >= 0.80)
    legs = legs.sort_values(['date', 'sport', 'fair'], ascending=[True, True, False])
    picks = []
    for (date, sport), g in legs.groupby(['date', 'sport'], sort=False):
        # prefer distinct games first, then fill to 3 legs from same game if needed
        g = g.sort_values('fair', ascending=False)
        chosen_idx = []
        seen = set()
        for idx, row in g.iterrows():
            if row['gid'] not in seen:
                chosen_idx.append(idx)
                seen.add(row['gid'])
                if len(chosen_idx) == 3:
                    break
        if len(chosen_idx) < 3:
            for idx in g.index:
                if idx not in chosen_idx:
                    chosen_idx.append(idx)
                    if len(chosen_idx) == 3:
                        break
        if len(chosen_idx) == 3:
            picks.append(g.loc[chosen_idx])
    pool = pd.concat(picks, ignore_index=True) if picks else pd.DataFrame()
    # keep dates with at least 3 sports having 3 legs each
    counts = pool.groupby(['date', 'sport']).size().unstack(fill_value=0)
    good_dates = counts.index[(counts >= 3).sum(axis=1) >= 3]
    pool = pool[pool['date'].isin(good_dates)].copy()
    log(f'  pool legs={len(pool):,}, dates={pool.date.nunique()}, '
        f'seasons={pool.groupby("season").date.nunique().to_dict()}')

    strategies = ['mega3', 'sep0', 'cap1', 'cap2', 'cap3']
    rows = []
    for date, g in pool.groupby('date', sort=True):
        sports_avail = g['sport'].unique().tolist()
        if len(sports_avail) < 3:
            continue
        # pick 3 sports deterministically: prefer NBA, NHL, NCAAB, else fill by leg count
        pref = [s for s in ['NBA', 'NHL', 'NCAAB', 'NFL'] if s in sports_avail]
        chosen = pref[:3]
        if len(chosen) < 3:
            extra = [s for s in sports_avail if s not in chosen]
            chosen = chosen + extra[:3 - len(chosen)]
        sport_legs = {}
        ok = True
        for s in chosen:
            gg = g[g.sport == s].sort_values('fair', ascending=False).head(3)
            if len(gg) < 3:
                ok = False
                break
            sport_legs[s] = gg.reset_index(drop=True)
        if not ok:
            continue
        season = str(g['season'].iloc[0])
        # ordered leg lists per sport
        S = chosen
        all_legs = pd.concat([sport_legs[s] for s in S], ignore_index=True)
        # mega3: one 9-leg ticket
        ret_mega, fee_mega = ticket_return(all_legs['ask'], all_legs['hit'])
        # sep0: 3 single-sport 3-leg tickets, equal stake
        sep_rets = []; sep_fees = []
        for s in S:
            rr, ff = ticket_return(sport_legs[s]['ask'], sport_legs[s]['hit'])
            sep_rets.append(rr); sep_fees.append(ff)
        # cap1: 3 mixed 3-leg tickets, rank j from each sport (each leg used once)
        cap1_rets = []; cap1_fees = []
        for j in range(3):
            picked = pd.concat([sport_legs[s].iloc[[j]] for s in S], ignore_index=True)
            rr, ff = ticket_return(picked['ask'], picked['hit'])
            cap1_rets.append(rr); cap1_fees.append(ff)
        # cap2: 3 mixed tickets with rank pattern (0,1), (1,2), (2,0); each leg 2x
        patterns2 = [[0, 1], [1, 2], [2, 0]]
        cap2_rets = []; cap2_fees = []
        for pat in patterns2:
            picked = pd.concat([sport_legs[s].iloc[pat] for s in S], ignore_index=True)
            rr, ff = ticket_return(picked['ask'], picked['hit'])
            cap2_rets.append(rr); cap2_fees.append(ff)
        # cap3: 3 mixed tickets all using rank 0 from each sport; rank0 leg 3x
        cap3_rets = []; cap3_fees = []
        for _ in range(3):
            picked = pd.concat([sport_legs[s].iloc[[0]] for s in S], ignore_index=True)
            rr, ff = ticket_return(picked['ask'], picked['hit'])
            cap3_rets.append(rr); cap3_fees.append(ff)
        rec = dict(date=date, season=season, sports='+'.join(S))
        vals = {
            'mega3': ret_mega,
            'sep0': float(np.mean(sep_rets)),
            'cap1': float(np.mean(cap1_rets)),
            'cap2': float(np.mean(cap2_rets)),
            'cap3': float(np.mean(cap3_rets)),
        }
        fees = {
            'mega3': float(fee_mega),
            'sep0': float(np.mean(sep_fees)),
            'cap1': float(np.mean(cap1_fees)),
            'cap2': float(np.mean(cap2_fees)),
            'cap3': float(np.mean(cap3_fees)),
        }
        # expected under independence for mega3 (product of marginals using fair probs approx)
        rec['expected_mega_fair_price'] = finite(float(np.prod(all_legs['fair'])))
        rec['posted_mult_mega'] = finite(1.0 / max(float(np.prod(all_legs['ask'])), 1e-9))
        rec['posted_mult_sep_mean'] = finite(float(np.mean([1.0 / max(float(np.prod(sport_legs[s]['ask'])), 1e-9) for s in S])))
        for s in strategies:
            rec[f'ret_{s}'] = float(vals[s])
            rec[f'fee_{s}'] = float(fees[s])
        rec['mega_n_fair_legs'] = int((all_legs['fair'] > 0.5).sum())
        rows.append(rec)
    pdf = pd.DataFrame(rows)
    log(f'  portfolio slates={len(pdf)}, seasons={pdf.season.value_counts().to_dict()}')

    def metrics_for_series(r):
        r = np.asarray(r, float)
        return dict(
            n_dates=int(len(r)),
            mean_ret=finite(np.mean(r)),
            sd_ret=finite(np.std(r, ddof=1)) if len(r) > 1 else None,
            variance=finite(np.var(r, ddof=1)) if len(r) > 1 else None,
            sharpe=finite(sharpe(r)) if len(r) > 1 else None,
            max_drawdown=finite(max_drawdown(r, FRAC)),
            median_log_growth=finite(np.median(np.log1p(FRAC * r))) if len(r) else None,
            total_log_growth=finite(np.sum(np.log1p(FRAC * r))) if len(r) else None,
            win_rate=finite(np.mean(r > 0)),
        )

    # season metrics
    season_metrics = []
    for season in ['2023-24', '2024-25', '2025-26', '2026-27-Dec', 'OOS_POOLED', 'ALL_POOLED']:
        if season == 'OOS_POOLED':
            sub = pdf[pdf.season.isin(['2025-26', '2026-27-Dec'])]
        elif season == 'ALL_POOLED':
            sub = pdf
        else:
            sub = pdf[pdf.season == season]
        if len(sub) == 0:
            continue
        for s in strategies:
            m = metrics_for_series(sub[f'ret_{s}'])
            m.update(season=season, strategy=s,
                     mean_fee=finite(sub[f'fee_{s}'].mean()),
                     mean_ret_minus_no_fee=finite(sub[f'ret_{s}'].mean()))
            season_metrics.append(m)
    # primary OOS comparisons vs mega3, with date-cluster bootstrap CIs and p-values
    oos_pdf = pdf[pdf.season.isin(['2025-26', '2026-27-Dec'])].copy()
    tests = []
    comps = []
    for s in ['sep0', 'cap1', 'cap2', 'cap3']:
        a = oos_pdf[f'ret_{s}'].to_numpy(float)
        b = oos_pdf['ret_mega3'].to_numpy(float)
        dates = oos_pdf['date'].to_numpy()
        var_diff = lambda aa, bb: float(np.var(aa, ddof=1) - np.var(bb, ddof=1))
        var_ratio = lambda aa, bb: float(np.var(aa, ddof=1) / np.var(bb, ddof=1)) if np.var(bb, ddof=1) > 0 else np.nan
        mean_diff = lambda aa, bb: float(np.mean(aa) - np.mean(bb))
        vdlo, vdhi, vdp = boot_paired_ci(a, b, dates, var_diff, B=B)
        vrlo, vrhi, vrp = boot_paired_ci(a, b, dates, var_ratio, B=B)
        mdlo, mdhi, mdp = boot_paired_ci(a, b, dates, mean_diff, B=B)
        # variance reduction % = (var_mega - var_s)/var_mega
        vr = lambda aa, bb: float((np.var(bb, ddof=1) - np.var(aa, ddof=1)) / np.var(bb, ddof=1)) if np.var(bb, ddof=1) > 0 else np.nan
        rlo, rhi, rp = boot_paired_ci(a, b, dates, vr, B=B)
        comps.append(dict(
            strategy=s, n_dates=int(len(a)),
            variance_strategy=finite(np.var(a, ddof=1)), variance_mega=finite(np.var(b, ddof=1)),
            variance_reduction_pct=finite(vr(a, b)),
            variance_reduction_ci_lo=finite(rlo), variance_reduction_ci_hi=finite(rhi),
            p_variance_reduction=finite(rp),
            variance_ratio=finite(var_ratio(a, b)),
            variance_ratio_ci_lo=finite(vrlo), variance_ratio_ci_hi=finite(vrhi),
            mean_diff_vs_mega=finite(mean_diff(a, b)),
            mean_diff_ci_lo=finite(mdlo), mean_diff_ci_hi=finite(mdhi),
            p_mean_diff=finite(mdp),
            sharpe=finite(sharpe(a)), max_drawdown=finite(max_drawdown(a, FRAC)),
            median_log_growth=finite(np.median(np.log1p(FRAC * a))),
            mean_fee=finite(oos_pdf[f'fee_{s}'].mean()),
        ))
        tests.append(dict(test=f'portfolio_var_reduction_{s}_vs_mega3', p=finite(rp)))
        tests.append(dict(test=f'portfolio_mean_diff_{s}_vs_mega3', p=finite(mdp)))
    # variance decomposition of equal-weight cross-sport daily portfolio (from pool picks? use leg ret from sheet)
    # fee savings / RFQ haircut using rfq decomposition predictions and observed medians
    fills = pd.read_csv(CSV_FILLS)
    fills = fills[fills['credible'].astype(str).str.lower() == 'true'].copy()
    fills = fills[fills['slate_date'].astype(str) >= '2026-12-01'].copy()
    fills['three_sport'] = (fills.n_sports >= 3).astype(float)
    fills['two_sport'] = (fills.n_sports == 2).astype(float)
    fills['log_legs'] = np.log(fills.n_legs.clip(lower=1))
    fills['log_posted'] = np.log(fills.posted_mult.clip(lower=1e-3))
    ttt = fills.time_to_tip_min.astype(float)
    fills['ttt_missing'] = ttt.isna().astype(float)
    fills['log_ttt'] = np.log1p(ttt.clip(lower=0).fillna(0))
    fills['post_rule'] = (fills.rule == 'post').astype(float)
    fills['log_fill'] = np.log(np.clip(fills.fill_fair_a.fillna(1e-6), 1e-6, 20.0))
    feat = ['three_sport', 'two_sport', 'log_legs', 'log_posted', 'log_ttt', 'ttt_missing', 'post_rule']
    Xf = np.column_stack([np.ones(len(fills))] + [fills[f].astype(float).to_numpy() for f in feat])
    yf = fills.log_fill.to_numpy(float)
    bf = np.linalg.pinv(Xf.T @ Xf) @ (Xf.T @ yf)
    # Representative RFQ tickets matched to observed RFQ specs (n_sports medians):
    # 3-sport fills: median 35.5 legs, posted 145.2x, time-to-tip 87.8 min;
    # 1-sport fills: median 33 legs, posted 307.2x, time-to-tip 13.2 min.
    med_mega_posted = float(fills[fills.n_sports >= 3].posted_mult.median())
    med_sep_posted = float(fills[fills.n_sports == 1].posted_mult.median())
    med_ttt = float(fills.time_to_tip_min.median())
    med_mega_legs = float(fills[fills.n_sports >= 3].n_legs.median())
    med_sep_legs = float(fills[fills.n_sports == 1].n_legs.median())
    med_mega_ttt = float(fills[fills.n_sports >= 3].time_to_tip_min.median())
    med_sep_ttt = float(fills[fills.n_sports == 1].time_to_tip_min.median())
    def predict_fill(n_sports, n_legs, posted, ttt_val, post_rule=0.0, two=False, three=False):
        xv = np.array([1.0, 1.0 if three else 0.0, 1.0 if two else 0.0,
                       math.log(max(n_legs, 1)), math.log(max(posted, 1e-3)),
                       math.log1p(max(ttt_val, 0)), 0.0, post_rule])
        return float(math.exp(xv @ bf))
    h_mega = predict_fill(3, med_mega_legs, med_mega_posted, med_mega_ttt, three=True)
    h_sep = predict_fill(1, med_sep_legs, med_sep_posted, med_sep_ttt, three=False)
    h_cap1 = predict_fill(3, med_sep_legs, med_sep_posted, med_sep_ttt, three=True)
    # observed medians by n_sports
    obs_3 = float(fills[fills.n_sports >= 3].fill_fair_a.median())
    obs_1 = float(fills[fills.n_sports == 1].fill_fair_a.median())
    # explicit fee comparison from simulation (mean fee per $1 stake)
    fee_mega = float(pdf['fee_mega3'].mean())
    fee_sep = float(pdf['fee_sep0'].mean())
    fee_cap1 = float(pdf['fee_cap1'].mean())
    haircut = dict(
        predicted_fill_fair_mega3=finite(h_mega),
        predicted_fill_fair_sep0=finite(h_sep),
        predicted_fill_fair_cap1_3leg_3sport=finite(h_cap1),
        observed_median_fill_fair_3sport=finite(obs_3),
        observed_median_fill_fair_1sport=finite(obs_1),
        haircut_cost_per_1_mega=finite(1 - h_mega),
        haircut_cost_per_1_sep=finite(1 - h_sep),
        haircut_savings_per_1_sep_vs_mega=finite(h_sep - h_mega),
        observed_haircut_savings_1sport_vs_3sport=finite(obs_1 - obs_3),
        sim_mean_fee_per_1_mega3=finite(fee_mega),
        sim_mean_fee_per_1_sep0=finite(fee_sep),
        sim_extra_explicit_fee_sep_vs_mega=finite(fee_sep - fee_mega),
        net_savings_per_1_sep_vs_mega_pred=finite((h_sep - h_mega) - (fee_sep - fee_mega)),
        net_savings_per_1_sep_vs_mega_obs=finite((obs_1 - obs_3) - (fee_sep - fee_mega)),
        representative_posted_mult_mega3=finite(med_mega_posted),
        representative_posted_mult_sep0=finite(med_sep_posted),
        representative_n_legs_mega3=finite(med_mega_legs),
        representative_n_legs_sep0=finite(med_sep_legs),
        representative_ttt_min_mega3=finite(med_mega_ttt),
        representative_ttt_min_sep0=finite(med_sep_ttt),
        sim_posted_mult_mega3_median=finite(pdf['posted_mult_mega'].median()),
        sim_posted_mult_sep0_median=finite(pdf['posted_mult_sep_mean'].median()),
    )
    # observed vs mega date-clustered CI for 3 vs 1 median difference from rfq fills
    g3 = fills[fills.n_sports >= 3]; g1 = fills[fills.n_sports == 1]
    diff_dates = pd.DataFrame({'v': list(g3.fill_fair_a) + list(g1.fill_fair_a),
                               'g': [1] * len(g3) + [0] * len(g1),
                               'c': list(g3.slate_date) + list(g1.slate_date)})
    rng = np.random.default_rng(SEED)
    bs = []
    for _ in range(B):
        pick = rng.integers(0, len(diff_dates), len(diff_dates))
        # cluster bootstrap properly
    # do cluster bootstrap
    dd = diff_dates.groupby(['c', 'g'])['v'].apply(list).to_dict()
    clusters = sorted(diff_dates.c.unique())
    for _ in range(B):
        pick = rng.integers(0, len(clusters), len(clusters))
        v3 = []; v1 = []
        for j in pick:
            key = clusters[j]
            v3 += dd.get((key, 1), [])
            v1 += dd.get((key, 0), [])
        if len(v3) >= 1 and len(v1) >= 1:
            bs.append(np.median(v3) - np.median(v1))
    haircut['observed_median_diff_ci_lo'] = finite(np.percentile(bs, 2.5)) if len(bs) > 30 else None
    haircut['observed_median_diff_ci_hi'] = finite(np.percentile(bs, 97.5)) if len(bs) > 30 else None

    # multiplicity for portfolio comparisons
    ptests = [t['p'] for t in tests]
    qbh = bh_q(ptests); qholm = holm_adj(ptests)
    for t, qb, qh in zip(tests, qbh, qholm):
        t['q_bh'] = finite(qb); t['q_holm'] = finite(qh)
    qmap = {t['test']: (t['q_bh'], t['q_holm']) for t in tests}
    for c in comps:
        qb, qh = qmap.get(f'portfolio_var_reduction_{c["strategy"]}_vs_mega3', (None, None))
        qb2, qh2 = qmap.get(f'portfolio_mean_diff_{c["strategy"]}_vs_mega3', (None, None))
        c['q_bh_variance_reduction'] = qb
        c['q_holm_variance_reduction'] = qh
        c['q_bh_mean_diff'] = qb2
        c['q_holm_mean_diff'] = qh2

    # save daily portfolio csv
    daily_cols = ['date', 'season', 'sports'] + [f'ret_{s}' for s in strategies] + [f'fee_{s}' for s in strategies]
    pdf[daily_cols].to_csv(f'{OUT}/fbq016_portfolio_daily.csv', index=False)
    return dict(pool=dict(n_dates=int(len(pdf)), seasons=pdf.season.value_counts().to_dict() if len(pdf) else {},
                          n_pool_legs=int(len(pool)), n_slates_all=int(pdf.date.nunique())),
                metrics=season_metrics, comparisons_vs_mega_oos=comps,
                portfolio_tests=tests, haircut=haircut,
                n_dates_oos=int(len(oos_pdf)),
                strategies=strategies)


def main():
    res = dict(study='FBQ-016', generated='2026-12-16', seed=SEED, B=B, frac=FRAC)
    p1 = part1_correlations()
    res['part1_cross_sport'] = p1
    p2 = part2_rfq()
    res['part2_rfq_decomposition'] = p2
    p3 = part3_portfolio()
    res['part3_portfolio'] = p3

    # Cross-study multiplicity summary across all hypothesis tests
    all_tests = []
    for t in p1['test_list']:
        all_tests.append(dict(domain='correlation', **t))
    for t in p2['regression_tests']:
        all_tests.append(dict(domain='rfq_regression', **t))
    for t in p3['portfolio_tests']:
        all_tests.append(dict(domain='portfolio', test=t['test'], p=t['p']))
    pv = np.array([t['p'] if t['p'] is not None else np.nan for t in all_tests], float)
    qb = bh_q(pv); qh = holm_adj(pv)
    for t, a, b in zip(all_tests, qb, qh):
        t['q_bh'] = finite(a); t['q_holm'] = finite(b)
    res['multiplicity'] = dict(n_tests=int(len(all_tests)), tests=all_tests,
                               n_bh_sig_05=int(np.sum(qb <= 0.05)),
                               n_holm_sig_05=int(np.sum(qh <= 0.05)))
    out_json = f'{OUT}/fbq016_cross_sport_portfolio.json'
    with open(out_json, 'w') as fh:
        json.dump(sanitize(res), fh, indent=2)
    log('Wrote', out_json)


if __name__ == '__main__':
    main()
