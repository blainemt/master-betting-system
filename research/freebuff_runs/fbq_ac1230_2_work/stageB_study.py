#!/usr/bin/env python3
"""Stage B (Agent37): FBQ-AC1230-2 attention-bias study.

Inputs in AGENT37_INPUT_DIR:
  kalshi_attn.parquet, hist_panel.parquet, hist_totals.parquet,
  league_game_flags.parquet, star_map.parquet
Outputs in AGENT37_OUTPUT_DIR:
  stageB_results.json, kalshi_scored.parquet, construction_tickets.parquet
"""
import json
import math
import os
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.stats import spearmanr

import lightgbm as lgb

warnings.filterwarnings('ignore')
SEED = 20261230
B = 2000
B_PRIMARY = 3000
H_REAL = 1.398903774125
FEE_PCT = 0.07
PLATT_A = -4.645344679399442e-05
PLATT_B = 1.0222075916245756

IN = Path(os.environ.get('AGENT37_INPUT_DIR', '.'))
OUT = Path(os.environ.get('AGENT37_OUTPUT_DIR', '.'))
OUT.mkdir(parents=True, exist_ok=True)


def fee_rule(p):
    p = min(max(float(p), 0.0), 1.0)
    return math.ceil(FEE_PCT * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def clean(obj):
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        if np.isnan(obj) or np.isinf(obj):
            return None
        return float(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    if isinstance(obj, (pd.Timestamp,)):
        return str(obj)
    return obj


def boot_mean(cluster, vals, B=B, seed=SEED):
    df = pd.DataFrame({'c': np.asarray(cluster), 'v': np.asarray(vals, float)})
    g = df.groupby('c', sort=True)['v'].agg(['sum', 'count']).to_numpy()
    if len(g) == 0:
        return None
    obs = float(g[:, 0].sum() / g[:, 1].sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(len(g), size=(B, len(g)))
    num = g[:, 0][idx].sum(axis=1)
    den = g[:, 1][idx].sum(axis=1)
    means = num / np.where(den > 0, den, np.nan)
    means = means[np.isfinite(means)]
    if len(means) == 0:
        return dict(mean=obs, ci_low=None, ci_high=None, p=None, n_clusters=int(len(g)), n_obs=int(g[:, 1].sum()))
    lo, hi = np.percentile(means, [2.5, 97.5])
    p = 2.0 * min(float(np.mean(means <= 0)), float(np.mean(means >= 0)))
    return dict(mean=obs, ci_low=float(lo), ci_high=float(hi),
                p=min(1.0, float(p)), n_clusters=int(len(g)), n_obs=int(g[:, 1].sum()))


def boot_ratio(cluster, profit, cost, B=B, seed=SEED):
    df = pd.DataFrame({'c': np.asarray(cluster), 'p': np.asarray(profit, float),
                       'cost': np.asarray(cost, float)})
    g = df.groupby('c', sort=True)[['p', 'cost']].sum().to_numpy()
    if len(g) == 0:
        return None
    obs = float(g[:, 0].sum() / g[:, 1].sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(len(g), size=(B, len(g)))
    ps = g[:, 0][idx].sum(axis=1)
    cs = g[:, 1][idx].sum(axis=1)
    rois = ps / np.where(cs > 0, cs, np.nan)
    rois = rois[np.isfinite(rois)]
    if len(rois) == 0:
        return dict(ratio=obs, ci_low=None, ci_high=None, p=None, n_clusters=int(len(g)))
    lo, hi = np.percentile(rois, [2.5, 97.5])
    p = 2.0 * min(float(np.mean(rois <= 0)), float(np.mean(rois >= 0)))
    return dict(ratio=obs, ci_low=float(lo), ci_high=float(hi),
                p=min(1.0, float(p)), n_clusters=int(len(g)))


def boot_diff(cluster, flag, vals, B=B, seed=SEED):
    flag = np.asarray(flag, bool)
    vals = np.asarray(vals, float)
    df = pd.DataFrame({'c': np.asarray(cluster), 'f': flag, 'v': vals})
    rows = []
    for c, g in df.groupby('c', sort=True):
        a = g[g['f']]
        b = g[~g['f']]
        rows.append((a['v'].sum(), len(a), b['v'].sum(), len(b)))
    tab = np.asarray(rows, float)
    if len(tab) == 0:
        return None
    sa, na, sb, nb = tab.T
    obs_a = sa.sum() / na.sum() if na.sum() else np.nan
    obs_b = sb.sum() / nb.sum() if nb.sum() else np.nan
    obs = float(obs_a - obs_b)
    rng = np.random.default_rng(seed)
    idx = rng.integers(len(tab), size=(B, len(tab)))
    SA = sa[idx].sum(axis=1); NA = na[idx].sum(axis=1)
    SB = sb[idx].sum(axis=1); NB = nb[idx].sum(axis=1)
    with np.errstate(divide='ignore', invalid='ignore'):
        diff = SA / NA - SB / NB
    diff = diff[np.isfinite(diff)]
    if len(diff) == 0:
        return dict(diff=obs, true_mean=float(obs_a), false_mean=float(obs_b),
                    ci_low=None, ci_high=None, p=None, n_clusters=int(len(tab)),
                    n_true=int(na.sum()), n_false=int(nb.sum()))
    lo, hi = np.percentile(diff, [2.5, 97.5])
    p = 2.0 * min(float(np.mean(diff <= 0)), float(np.mean(diff >= 0)))
    return dict(diff=obs, true_mean=float(obs_a), false_mean=float(obs_b),
                ci_low=float(lo), ci_high=float(hi), p=min(1.0, float(p)),
                n_clusters=int(len(tab)), n_true=int(na.sum()), n_false=int(nb.sum()))


def boot_qdiff(cluster, quint, vals, qa=5, qb=1, B=B, seed=SEED):
    quint = np.asarray(quint)
    vals = np.asarray(vals, float)
    df = pd.DataFrame({'c': np.asarray(cluster), 'q': quint, 'v': vals})
    rows = []
    for c, g in df.groupby('c', sort=True):
        a = g[g['q'] == qa]; b = g[g['q'] == qb]
        rows.append((a['v'].sum(), len(a), b['v'].sum(), len(b)))
    tab = np.asarray(rows, float)
    if len(tab) == 0:
        return None
    sa, na, sb, nb = tab.T
    obs_a = sa.sum() / na.sum() if na.sum() else np.nan
    obs_b = sb.sum() / nb.sum() if nb.sum() else np.nan
    obs = float(obs_a - obs_b)
    rng = np.random.default_rng(seed)
    idx = rng.integers(len(tab), size=(B, len(tab)))
    SA = sa[idx].sum(axis=1); NA = na[idx].sum(axis=1)
    SB = sb[idx].sum(axis=1); NB = nb[idx].sum(axis=1)
    with np.errstate(divide='ignore', invalid='ignore'):
        diff = SA / NA - SB / NB
    diff = diff[np.isfinite(diff)]
    if len(diff) == 0:
        return dict(diff=obs, q5_mean=float(obs_a), q1_mean=float(obs_b),
                    ci_low=None, ci_high=None, p=None, n_clusters=int(len(tab)),
                    n_q5=int(na.sum()), n_q1=int(nb.sum()))
    lo, hi = np.percentile(diff, [2.5, 97.5])
    p = 2.0 * min(float(np.mean(diff <= 0)), float(np.mean(diff >= 0)))
    return dict(diff=obs, q5_mean=float(obs_a), q1_mean=float(obs_b),
                ci_low=float(lo), ci_high=float(hi), p=min(1.0, float(p)),
                n_clusters=int(len(tab)), n_q5=int(na.sum()), n_q1=int(nb.sum()))


def boot_two_group(cluster, vals, mask_a, mask_b, B=B, seed=SEED):
    cluster = np.asarray(cluster); vals = np.asarray(vals, float)
    ma = np.asarray(mask_a, bool); mb = np.asarray(mask_b, bool)
    df = pd.DataFrame({'c': cluster, 'v': vals, 'a': ma, 'b': mb})
    rows = []
    for c, g in df.groupby('c', sort=True):
        ga = g[g['a']]; gb = g[g['b']]
        rows.append((ga['v'].sum(), len(ga), gb['v'].sum(), len(gb)))
    tab = np.asarray(rows, float)
    if len(tab) == 0:
        return None
    sa, na, sb, nb = tab.T
    obs_a = sa.sum() / na.sum() if na.sum() else np.nan
    obs_b = sb.sum() / nb.sum() if nb.sum() else np.nan
    obs = float(obs_a - obs_b)
    rng = np.random.default_rng(seed)
    idx = rng.integers(len(tab), size=(B, len(tab)))
    SA = sa[idx].sum(axis=1); NA = na[idx].sum(axis=1)
    SB = sb[idx].sum(axis=1); NB = nb[idx].sum(axis=1)
    with np.errstate(divide='ignore', invalid='ignore'):
        diff = SA / NA - SB / NB
    diff = diff[np.isfinite(diff)]
    if len(diff) == 0:
        return dict(diff=obs, a_mean=float(obs_a), b_mean=float(obs_b),
                    ci_low=None, ci_high=None, p=None, n_a=int(na.sum()), n_b=int(nb.sum()))
    lo, hi = np.percentile(diff, [2.5, 97.5])
    p = 2.0 * min(float(np.mean(diff <= 0)), float(np.mean(diff >= 0)))
    return dict(diff=obs, a_mean=float(obs_a), b_mean=float(obs_b),
                ci_low=float(lo), ci_high=float(hi), p=min(1.0, float(p)),
                n_a=int(na.sum()), n_b=int(nb.sum()))


def bh_qvalues(pvals):
    p = np.asarray([np.nan if x is None else float(x) for x in pvals], float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pp = p[ok]
    order = np.argsort(pp)
    ranked = pp[order]
    m = len(ranked)
    q_sorted = ranked * m / np.arange(1, m + 1)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q_sorted = np.clip(q_sorted, 0, 1)
    out = np.empty(m)
    out[order] = q_sorted
    q[ok] = out
    return q


def pct_cdf(train, val):
    t = np.sort(np.asarray(train, float)[np.isfinite(train)])
    v = np.asarray(val, float)
    if len(t) == 0:
        return np.full(len(v), np.nan)
    lo = np.searchsorted(t, v, side='left')
    hi = np.searchsorted(t, v, side='right')
    return (lo + hi) / (2.0 * len(t))


def raw_walk_quint(s, col, dates, warm=7, is_binary=False):
    """Walk-forward quintile 1..5 on one feature (for secondary proxies)."""
    n = len(s)
    q = np.full(n, np.nan)
    score = np.full(n, np.nan)
    for d in dates[warm:]:
        tr = s['et_date'] < d
        te = s['et_date'] == d
        x_tr = s.loc[tr, col].astype(float).to_numpy()
        x_te = s.loc[te, col].astype(float).to_numpy()
        if is_binary:
            s_tr = x_tr
            s_te = x_te
        else:
            med = np.nanmedian(x_tr) if np.isfinite(x_tr).any() else 0.0
            x_tr = np.where(np.isfinite(x_tr), x_tr, med)
            x_te = np.where(np.isfinite(x_te), x_te, med)
            s_tr = pct_cdf(x_tr, x_tr)
            s_te = pct_cdf(x_tr, x_te)
        cut = np.quantile(s_tr, [0.2, 0.4, 0.6, 0.8])
        q[te.to_numpy()] = np.searchsorted(cut, s_te, side='right') + 1
        score[te.to_numpy()] = s_te
    # full-sample descriptive
    x = s[col].astype(float).to_numpy()
    if is_binary:
        full_score = x
    else:
        med = np.nanmedian(x) if np.isfinite(x).any() else 0.0
        x = np.where(np.isfinite(x), x, med)
        full_score = pct_cdf(x, x)
    full_q = np.full(n, np.nan)
    if len(np.unique(full_score)) >= 5:
        try:
            full_q = pd.qcut(full_score, 5, labels=False, duplicates='drop') + 1
        except Exception:
            full_q = np.searchsorted(np.quantile(full_score, [0.2, 0.4, 0.6, 0.8]), full_score,
                                     side='right') + 1
    return score, q, full_score, full_q



def raw_walk_highlow(s, col, dates, warm=7):
    """Walk-forward top/bottom ~20% masks for a continuous proxy, tie-aware.
    Uses training q80/q20; zeros stay in the low group when q80>q20.
    """
    n = len(s)
    hi = np.zeros(n, dtype=bool)
    lo = np.zeros(n, dtype=bool)
    for d in dates[warm:]:
        tr = (s['et_date'] < d).to_numpy()
        te = (s['et_date'] == d).to_numpy()
        xtr = s.loc[tr, col].astype(float).to_numpy()
        xte = s.loc[te, col].astype(float).to_numpy()
        med = np.nanmedian(xtr) if np.isfinite(xtr).any() else 0.0
        xtr = np.where(np.isfinite(xtr), xtr, med)
        xte = np.where(np.isfinite(xte), xte, med)
        q20, q80 = np.quantile(xtr, [0.2, 0.8])
        if q80 <= q20:
            hi[te] = xte > q80
            lo[te] = xte <= q20
        else:
            hi[te] = xte >= q80
            lo[te] = xte <= q20
    return hi, lo

def main():
    m = pd.read_parquet(IN / 'kalshi_attn.parquet')
    m['et_date'] = m['et_date'].astype(str)
    for c in ['ask', 'bid', 'mid', 'hit', 'ask_q', 'market_vol', 'market_oi',
              'event_vol', 'event_oi', 'event_n_tickers']:
        if c in m.columns:
            m[c] = pd.to_numeric(m[c], errors='coerce')
    m['hit'] = pd.to_numeric(m['hit'], errors='coerce')
    s = m[(m['sec'] == 'no') & (m['ask'] >= 0.80) & (m['ask'] <= 0.97) &
          (m['quote_join'].astype(bool))].copy()
    s = s.sort_values(['et_date', 'sport', 'game_id', 'market_type', 'ticker']).reset_index(drop=True)
    s['edge'] = s['hit'] - s['ask']
    s['game_cluster'] = s['sport'].astype(str) + '|' + s['game_id'].astype(str)
    s['date_cluster'] = s['et_date'].astype(str)
    dates = sorted(s['et_date'].unique().tolist())
    warm = 7
    test_dates = dates[warm:]
    test_mask = s['et_date'].isin(test_dates).to_numpy()
    s['is_oos'] = test_mask

    # calibrated probability proxy from prior FBQ calibration JSON (Platt only; mid-anchored)
    midv = pd.to_numeric(s['mid'], errors='coerce')
    midv = midv.where(np.isfinite(midv), s['ask'])
    midv = midv.clip(1e-4, 1 - 1e-4)
    s['cal_p'] = expit(PLATT_A + PLATT_B * logit(midv.to_numpy()))

    cont = ['log_market_vol', 'log_market_oi', 'log_event_vol', 'log_event_oi', 'log_event_n_tickers']
    binaries = ['national_tv', 'holiday', 'star']
    for c in cont:
        s[c] = pd.to_numeric(s[c], errors='coerce')
        med = float(np.nanmedian(s[c])) if s[c].notna().any() else 0.0
        s[c] = s[c].fillna(med)
    for c in binaries:
        s[c] = s[c].fillna(False).astype(bool)

    # primary walk-forward composite
    attn_oos = np.full(len(s), np.nan)
    q_oos = np.full(len(s), np.nan)
    attn_full = np.full(len(s), np.nan)
    q_full = np.full(len(s), np.nan)
    fold_info = []
    for d in test_dates:
        tr = (s['et_date'] < d).to_numpy()
        te = (s['et_date'] == d).to_numpy()
        tr_scores = []
        te_scores = []
        for c in cont:
            xtr = s.loc[tr, c].to_numpy(float); xte = s.loc[te, c].to_numpy(float)
            tr_scores.append(pct_cdf(xtr, xtr))
            te_scores.append(pct_cdf(xtr, xte))
        for c in binaries:
            tr_scores.append(s.loc[tr, c].astype(float).to_numpy())
            te_scores.append(s.loc[te, c].astype(float).to_numpy())
        str_ = np.mean(np.vstack(tr_scores), axis=0)
        ste_ = np.mean(np.vstack(te_scores), axis=0)
        cut = np.quantile(str_, [0.2, 0.4, 0.6, 0.8])
        attn_oos[te] = ste_
        q_oos[te] = np.searchsorted(cut, ste_, side='right') + 1
        fold_info.append(dict(date=d, n_train=int(tr.sum()), n_test=int(te.sum()),
                              cutpoints=[float(x) for x in cut]))
    # full-sample descriptive composite
    fscores = []
    for c in cont:
        fscores.append(pct_cdf(s[c].to_numpy(float), s[c].to_numpy(float)))
    for c in binaries:
        fscores.append(s[c].astype(float).to_numpy())
    attn_full = np.mean(np.vstack(fscores), axis=0)
    qcut = np.quantile(attn_full, [0.2, 0.4, 0.6, 0.8])
    q_full = np.searchsorted(qcut, attn_full, side='right') + 1
    s['attn_score_oos'] = attn_oos
    s['attn_quint_oos'] = q_oos
    s['attn_score_full'] = attn_full
    s['attn_quint_full'] = q_full

    # secondary proxies walk-forward quintiles
    proxy_scores = {}
    for c in cont:
        sc, qq, fsc, fqq = raw_walk_quint(s, c, dates, warm=warm, is_binary=False)
        s[f'{c}_score_oos'] = sc
        s[f'{c}_quint_oos'] = qq
        s[f'{c}_quint_full'] = fqq
        proxy_scores[c] = dict(oos_quintile_valid=int(np.isfinite(qq).sum()),
                               full_quintile_valid=int(np.isfinite(fqq).sum()))
    for c in binaries:
        s[f'{c}_flag'] = s[c].astype(bool)

    # ---------- primary quintile tables ----------
    bands = [
        ('80_97', 0.80, 0.97, True),
        ('80_85', 0.80, 0.85, False),
        ('85_90', 0.85, 0.90, False),
        ('90_97', 0.90, 0.97, True),
    ]

    def cell_stats(sub, B_use):
        if len(sub) == 0:
            return dict(n=0, hit=None, ask=None, edge=None,
                        date_ci=None, game_ci=None)
        d_boot = boot_mean(sub['date_cluster'], sub['edge'], B=B_use)
        g_boot = boot_mean(sub['game_cluster'], sub['edge'], B=B_use)
        return dict(n=int(len(sub)), hit=float(sub['hit'].mean()),
                    ask=float(sub['ask'].mean()), edge=float(sub['edge'].mean()),
                    date_ci=d_boot, game_ci=g_boot)

    quint_tables = {'oos': {}, 'full': {}}
    cells_for_bh = []
    for scope, qcol, mask_scope in [('oos', 'attn_quint_oos', test_mask),
                                    ('full', 'attn_quint_full', np.ones(len(s), bool))]:
        for bname, lo, hi, incl in bands:
            bm = (s['ask'] >= lo) & ((s['ask'] <= hi) if incl else (s['ask'] < hi)) & mask_scope
            rows = []
            for qv in [1, 2, 3, 4, 5]:
                sub = s[bm & (s[qcol] == qv)]
                st = cell_stats(sub, B_PRIMARY if scope == 'oos' else 1000)
                row = dict(quintile=qv, band=bname, scope=scope,
                           n=st['n'], hit=st['hit'], ask=st['ask'], edge=st['edge'],
                           date_ci=st['date_ci'], game_ci=st['game_ci'])
                rows.append(row)
                if scope == 'oos' and bname == '80_97' or (scope == 'oos' and st['n'] >= 150):
                    if st['n'] >= 150 and st['date_ci'] is not None:
                        cells_for_bh.append(dict(band=bname, quintile=qv,
                                                 p=st['date_ci'].get('p'),
                                                 edge=st['edge'], n=st['n']))
            # Q5-Q1 test for band
            bsub = s[bm & (s[qcol].notna())]
            qd_date = boot_qdiff(bsub['date_cluster'], bsub[qcol], bsub['edge'],
                                 qa=5, qb=1, B=B_PRIMARY if scope == 'oos' else 1000)
            qd_game = boot_qdiff(bsub['game_cluster'], bsub[qcol], bsub['edge'],
                                 qa=5, qb=1, B=B_PRIMARY if scope == 'oos' else 1000)
            quint_tables[scope][bname] = dict(rows=rows, q5_minus_q1_date=qd_date,
                                              q5_minus_q1_game=qd_game,
                                              n_band=int(len(bsub)))
    # BH across all OOS quintile cells n>=150 (primary + subbands), dedupe primary cells
    # primary cells are 80_97; include all cells meeting n>=150 in cells_for_bh
    qvals = bh_qvalues([c['p'] for c in cells_for_bh])
    for c, qv in zip(cells_for_bh, qvals):
        c['bh_q'] = None if not np.isfinite(qv) else float(qv)
    # attach to tables
    cell_q = {(c['band'], c['quintile']): c for c in cells_for_bh}
    for scope in ['oos', 'full']:
        for b in bands:
            for row in quint_tables[scope][b[0]]['rows']:
                key = (b[0], row['quintile'])
                if scope == 'oos' and key in cell_q:
                    row['bh_q'] = cell_q[key].get('bh_q')
    # primary q5-q1 BH across bands (OOS)
    q5p = [quint_tables['oos'][b[0]]['q5_minus_q1_date'].get('p') if quint_tables['oos'][b[0]]['q5_minus_q1_date'] else None for b in bands]
    q5q = bh_qvalues(q5p)
    for b, qv in zip(bands, q5q):
        quint_tables['oos'][b[0]]['q5_minus_q1_bh_q'] = None if not np.isfinite(qv) else float(qv)

    # correlations / monotonicity OOS primary
    ss = s[test_mask & s['attn_quint_oos'].notna()]
    sp = spearmanr(ss['attn_quint_oos'].to_numpy(), ss['edge'].to_numpy())
    qmeans = [quint_tables['oos']['80_97']['rows'][i]['edge'] for i in range(5)]
    n_up = sum(qmeans[i + 1] > qmeans[i] for i in range(4))
    monotone = bool(all(qmeans[i + 1] > qmeans[i] for i in range(4)))
    primary_overview = dict(
        n=int(len(s)), n_oos=int(test_mask.sum()), n_dates=int(s['et_date'].nunique()),
        n_test_dates=len(test_dates), warmup_dates=dates[:warm],
        test_dates=test_dates, overall_edge=float(s['edge'].mean()),
        overall_hit=float(s['hit'].mean()), overall_ask=float(s['ask'].mean()),
        oos_edge=float(ss['edge'].mean()), oos_hit=float(ss['hit'].mean()),
        oos_ask=float(ss['ask'].mean()),
        oos_quintile_edges=qmeans, n_up_steps=int(n_up), monotone=monotone,
        spearman_quintile_vs_edge=dict(rho=float(sp.statistic), p=float(sp.pvalue),
                                       n=int(len(ss))),
        fold_info=fold_info,
        full_sample_overall=dict(hit=float(s['hit'].mean()), ask=float(s['ask'].mean()),
                                 edge=float(s['edge'].mean())),
    )

    # ---------- secondary proxies ----------
    proxy_tests = []
    for c in cont:
        hi, lo = raw_walk_highlow(s, c, dates, warm=warm)
        mask = test_mask & (hi | lo)
        sub = s.loc[mask]
        h_m = hi[mask]; l_m = lo[mask]
        dd = boot_two_group(sub['date_cluster'].to_numpy(), sub['edge'].to_numpy(),
                            h_m, l_m, B=B_PRIMARY)
        dg = boot_two_group(sub['game_cluster'].to_numpy(), sub['edge'].to_numpy(),
                            h_m, l_m, B=B_PRIMARY)
        proxy_tests.append(dict(proxy=c, type='continuous_high_low', n=int(len(sub)),
                                n_high=int(h_m.sum()), n_low=int(l_m.sum()),
                                n_top=int(h_m.sum()), n_bottom=int(l_m.sum()),
                                top_edge=float(sub.loc[h_m, 'edge'].mean()) if h_m.any() else None,
                                bottom_edge=float(sub.loc[l_m, 'edge'].mean()) if l_m.any() else None,
                                high_edge=float(sub.loc[h_m, 'edge'].mean()) if h_m.any() else None,
                                low_edge=float(sub.loc[l_m, 'edge'].mean()) if l_m.any() else None,
                                diff=dd['diff'] if dd else None,
                                date_ci=dd, game_ci=dg,
                                valid=bool(h_m.sum() >= 150 and l_m.sum() >= 150)))
    # binaries
    for c in binaries:
        if c == 'star':
            sub = s[test_mask & s['is_prop'].astype(bool)]
        else:
            sub = s[test_mask]
        flag = sub[c].astype(bool)
        dd = boot_diff(sub['date_cluster'], flag, sub['edge'], B=B_PRIMARY)
        dg = boot_diff(sub['game_cluster'], flag, sub['edge'], B=B_PRIMARY)
        proxy_tests.append(dict(proxy=c, type='binary',
                                n=int(len(sub)), n_true=int(flag.sum()),
                                n_false=int((~flag).sum()),
                                true_edge=float(sub.loc[flag, 'edge'].mean()) if flag.any() else None,
                                false_edge=float(sub.loc[~flag, 'edge'].mean()) if (~flag).any() else None,
                                diff=dd['diff'] if dd else None,
                                date_ci=dd, game_ci=dg,
                                valid=bool(flag.sum() >= 150 and (~flag).sum() >= 150)))
    # BH across valid proxy tests
    pv = [(pt['date_ci'].get('p') if pt['date_ci'] else None) if pt['valid'] else None for pt in proxy_tests]
    qv = bh_qvalues(pv)
    for pt, qq in zip(proxy_tests, qv):
        pt['bh_q'] = None if not np.isfinite(qq) else float(qq)

    # ---------- model comparison ----------
    feat_cont = cont
    feat_attn = cont + binaries + ['cal_p']
    feat_attn_ask = cont + binaries + ['cal_p', 'ask']
    models = {
        'ask_model': (['ask'], [1]),
        'attn_cal': (feat_attn, [1] * len(feat_attn)),
        'attn_cal_ask': (feat_attn_ask, [1] * len(feat_attn_ask)),
        'attn_cal_unconstrained': (feat_attn, None),
    }
    preds = {k: np.full(len(s), np.nan) for k in models}
    lgb_params = dict(objective='regression', n_estimators=150, learning_rate=0.03,
                      num_leaves=15, min_child_samples=40, subsample=0.8,
                      subsample_freq=1, colsample_bytree=0.8, reg_lambda=2.0,
                      random_state=SEED, verbosity=-1, n_jobs=1, deterministic=True)
    for d in test_dates:
        tr = (s['et_date'] < d).to_numpy()
        te = (s['et_date'] == d).to_numpy()
        ytr = s.loc[tr, 'edge'].to_numpy(float)
        for mname, (feats, mono) in models.items():
            Xtr = s.loc[tr, feats].astype(float).to_numpy()
            Xte = s.loc[te, feats].astype(float).to_numpy()
            # impute any residual NaN with train medians
            med = np.nanmedian(Xtr, axis=0)
            med = np.where(np.isfinite(med), med, 0.0)
            Xtr = np.where(np.isfinite(Xtr), Xtr, med)
            Xte = np.where(np.isfinite(Xte), Xte, med)
            est = lgb.LGBMRegressor(**lgb_params)
            if mono is not None:
                est.set_params(monotone_constraints=mono,
                               monotone_constraints_method='basic')
            est.fit(Xtr, ytr)
            preds[mname][te] = est.predict(Xte)
    model_eval = {}
    for mname in models:
        pr = preds[mname]
        ok = test_mask & np.isfinite(pr)
        y = s.loc[ok, 'hit'].to_numpy(float)
        ask = s.loc[ok, 'ask'].to_numpy(float)
        edge = s.loc[ok, 'edge'].to_numpy(float)
        pe = pr[ok]
        ph = np.clip(ask + pe, 0.001, 0.999)
        top_thr = np.quantile(pe, 0.90)
        top = pe >= top_thr
        top_boot = boot_mean(s.loc[ok, 'date_cluster'][top], edge[top], B=B_PRIMARY)
        top_boot_g = boot_mean(s.loc[ok, 'game_cluster'][top], edge[top], B=B_PRIMARY)
        model_eval[mname] = dict(
            n=int(ok.sum()), mae=float(np.mean(np.abs(edge - pe))),
            brier=float(np.mean((y - ph) ** 2)),
            mean_pred_edge=float(np.mean(pe)), mean_actual_edge=float(np.mean(edge)),
            top_decile=dict(n=int(top.sum()), threshold=float(top_thr),
                            mean_actual_edge=float(edge[top].mean()),
                            mean_hit=float(y[top].mean()), mean_ask=float(ask[top].mean()),
                            date_ci=top_boot, game_ci=top_boot_g),
        )
    # raw baselines
    ok = test_mask
    y = s.loc[ok, 'hit'].to_numpy(float); ask = s.loc[ok, 'ask'].to_numpy(float); edge = s.loc[ok, 'edge'].to_numpy(float)
    raw_ask_brier = float(np.mean((y - ask) ** 2))
    raw_ask_mae = float(np.mean(np.abs(edge)))
    calp = s.loc[ok, 'cal_p'].to_numpy(float)
    model_eval['raw_ask'] = dict(n=int(ok.sum()), mae=raw_ask_mae, brier=raw_ask_brier,
                                 mean_pred_edge=0.0, mean_actual_edge=float(edge.mean()))
    model_eval['cal_p_only'] = dict(n=int(ok.sum()),
                                    mae=float(np.mean(np.abs(edge - (calp - ask)))),
                                    brier=float(np.mean((y - calp) ** 2)),
                                    mean_pred_edge=float(np.mean(calp - ask)),
                                    mean_actual_edge=float(edge.mean()))
    # paired model comparisons
    def paired_model_eval(a, b):
        pa = preds[a][ok]; pb = preds[b][ok]
        pa_ok = np.isfinite(pa); pb_ok = np.isfinite(pb)
        good = pa_ok & pb_ok
        if good.sum() == 0:
            return None
        ee = edge[good]; yy = y[good]; aa = ask[good]
        pah = np.clip(aa + pa[good], .001, .999); pbh = np.clip(aa + pb[good], .001, .999)
        diff_mae = np.abs(ee - pa[good]) - np.abs(ee - pb[good])
        diff_brier = (yy - pah) ** 2 - (yy - pbh) ** 2
        dc = s.loc[ok, 'date_cluster'].to_numpy()[good]
        gc = s.loc[ok, 'game_cluster'].to_numpy()[good]
        return dict(n=int(good.sum()),
                    mae_diff_a_minus_b=float(diff_mae.mean()),
                    mae_diff_date_ci=boot_mean(dc, diff_mae, B=B_PRIMARY),
                    mae_diff_game_ci=boot_mean(gc, diff_mae, B=B_PRIMARY),
                    brier_diff_a_minus_b=float(diff_brier.mean()),
                    brier_diff_date_ci=boot_mean(dc, diff_brier, B=B_PRIMARY),
                    brier_diff_game_ci=boot_mean(gc, diff_brier, B=B_PRIMARY))
    model_pairs = {
        'attn_cal_minus_ask_model': paired_model_eval('attn_cal', 'ask_model'),
        'attn_cal_minus_attn_cal_ask': paired_model_eval('attn_cal', 'attn_cal_ask'),
        'attn_cal_unconstrained_minus_attn_cal': paired_model_eval('attn_cal_unconstrained', 'attn_cal'),
    }
    # top decile selected-set comparison
    def top_set(mname, frac=0.10):
        pr = preds[mname]
        okm = test_mask & np.isfinite(pr)
        thr = np.quantile(pr[okm], 1 - frac)
        return okm & (pr >= thr)
    ta = top_set('attn_cal'); tb = top_set('ask_model')
    model_pairs['top_decile_edge_attn_minus_ask'] = boot_two_group(
        s.loc[test_mask, 'date_cluster'].to_numpy(), s.loc[test_mask, 'edge'].to_numpy(),
        ta[test_mask], tb[test_mask], B=B_PRIMARY)
    model_pairs['top_decile_edge_attn_minus_ask_game'] = boot_two_group(
        s.loc[test_mask, 'game_cluster'].to_numpy(), s.loc[test_mask, 'edge'].to_numpy(),
        ta[test_mask], tb[test_mask], B=B_PRIMARY)

    s['model_ask_pred'] = preds['ask_model']
    s['model_attn_cal_pred'] = preds['attn_cal']
    s['model_attn_cal_ask_pred'] = preds['attn_cal_ask']
    s['model_attn_unconstrained_pred'] = preds['attn_cal_unconstrained']

    # ---------- CoS-052-style construction test ----------
    def select_ticket(cands, K, score_col, qcol=None, qval=None):
        c = cands
        if qcol is not None:
            c = c[c[qcol] == qval]
        c = c.sort_values([score_col, 'ask', 'ticker'], ascending=[False, False, True])
        chosen = []
        games = set()
        for idx, r in c.iterrows():
            if r['game_id'] in games:
                continue
            chosen.append(idx)
            games.add(r['game_id'])
            if len(chosen) == K:
                break
        if len(chosen) < K:
            return None
        return s.loc[chosen]

    def run_construction(scope_name, cands, score_col, qcol, dates_list):
        rows = []
        for K in [1, 2, 3, 4]:
            for method in ['attn_top', 'ask_top', 'q5_topask']:
                for d in dates_list:
                    cd = cands[cands['et_date'] == d]
                    if method == 'attn_top':
                        legs = select_ticket(cd, K, score_col, qcol=None)
                    elif method == 'ask_top':
                        legs = select_ticket(cd, K, 'ask', qcol=None)
                    else:
                        legs = select_ticket(cd, K, 'ask', qcol=qcol, qval=5)
                    if legs is None:
                        rows.append(dict(scope=scope_name, date=d, K=K, method=method,
                                         feasible=False, n_legs=0))
                        continue
                    prod_ask = float(np.prod(legs['ask'].to_numpy(float)))
                    gross = prod_ask * (H_REAL if K >= 2 else 1.0)
                    fee = fee_rule(gross)
                    allin = gross + fee
                    win = 1.0 if (legs['hit'].astype(float).to_numpy() >= 1).all() else 0.0
                    profit = win - allin
                    rows.append(dict(
                        scope=scope_name, date=d, K=K, method=method, feasible=True,
                        n_legs=int(len(legs)), n_games=int(legs['game_id'].nunique()),
                        prod_ask=prod_ask, gross_price=gross, fee=fee, allin_cost=allin,
                        win=win, profit=profit, roi=profit / allin,
                        mean_leg_edge=float(legs['edge'].mean()),
                        mean_leg_hit=float(legs['hit'].mean()),
                        mean_leg_ask=float(legs['ask'].mean()),
                        tickers='|'.join(legs['ticker'].astype(str).tolist()),
                    ))
        return pd.DataFrame(rows)

    s_oos = s[test_mask].copy()
    cons_oos = run_construction('oos', s_oos, 'attn_score_oos', 'attn_quint_oos', test_dates)
    cons_full = run_construction('full_descriptive', s, 'attn_score_full', 'attn_quint_full', dates)
    cons_all = pd.concat([cons_oos, cons_full], ignore_index=True)

    def summarize_cons(df, scope):
        out = {}
        for K in [1, 2, 3, 4]:
            out[str(K)] = {}
            for method in ['attn_top', 'ask_top', 'q5_topask']:
                sub = df[(df['scope'] == scope) & (df['K'] == K) & (df['method'] == method)]
                feas = sub[sub['feasible'] == True]
                if len(feas) == 0:
                    out[str(K)][method] = dict(n_feasible=0, n_infeasible=int((sub['feasible'] == False).sum()))
                    continue
                rec = dict(
                    n_feasible=int(len(feas)), n_infeasible=int((sub['feasible'] == False).sum()),
                    n_dates=int(feas['date'].nunique()), wins=int(feas['win'].sum()),
                    ticket_hit_rate=float(feas['win'].mean()),
                    mean_n_legs=float(feas['n_legs'].mean()),
                    mean_prod_ask=float(feas['prod_ask'].mean()),
                    mean_allin=float(feas['allin_cost'].mean()),
                    mean_leg_edge=float(feas['mean_leg_edge'].mean()),
                    total_profit=float(feas['profit'].sum()),
                    total_cost=float(feas['allin_cost'].sum()),
                    roi_cost_weighted=float(feas['profit'].sum() / feas['allin_cost'].sum()),
                    mean_ticket_roi=float(feas['roi'].mean()),
                    date_roi_ci=boot_ratio(feas['date'], feas['profit'], feas['allin_cost'], B=B_PRIMARY),
                )
                out[str(K)][method] = rec
            # paired attn vs ask per date
            a = df[(df['scope'] == scope) & (df['K'] == K) & (df['method'] == 'attn_top') & df['feasible']]
            b = df[(df['scope'] == scope) & (df['K'] == K) & (df['method'] == 'ask_top') & df['feasible']]
            mm = a.merge(b, on='date', suffixes=('_a', '_b'))
            if len(mm):
                dr = mm['roi_a'] - mm['roi_b']
                out[str(K)]['attn_minus_ask_roi_date_ci'] = boot_mean(mm['date'], dr, B=B_PRIMARY)
                dp = mm['profit_a'] - mm['profit_b']
                out[str(K)]['attn_minus_ask_profit_sum'] = float(dp.sum())
                out[str(K)]['attn_minus_ask_dates_better'] = int((dp > 0).sum())
                out[str(K)]['attn_minus_ask_n_pairs'] = int(len(mm))
            q = df[(df['scope'] == scope) & (df['K'] == K) & (df['method'] == 'q5_topask') & df['feasible']]
            mq = q.merge(b, on='date', suffixes=('_q', '_b'))
            if len(mq):
                out[str(K)]['q5_topask_minus_ask_roi_date_ci'] = boot_mean(
                    mq['date'], mq['roi_q'] - mq['roi_b'], B=B_PRIMARY)
        # pooled K1-4 per date (descriptive; dependent tickets)
        for scope_method, label in [('attn_top', 'attn_top'), ('ask_top', 'ask_top')]:
            sub = df[(df['scope'] == scope) & (df['method'] == scope_method) & df['feasible']]
            if len(sub):
                out.setdefault('pooled_K1_4', {})[label] = dict(
                    n_tickets=int(len(sub)), wins=int(sub['win'].sum()),
                    ticket_hit_rate=float(sub['win'].mean()),
                    roi_cost_weighted=float(sub['profit'].sum() / sub['allin_cost'].sum()),
                    date_roi_ci=boot_ratio(sub['date'], sub['profit'], sub['allin_cost'], B=B_PRIMARY),
                )
        return out
    construction = {
        'oos': summarize_cons(cons_oos, 'oos'),
        'full_descriptive': summarize_cons(cons_full, 'full_descriptive'),
        'definitions': {
            'H_REAL': H_REAL, 'fee_rule': 'ceil(0.07*p*(1-p)*100)/100',
            'gross_price': 'prod(ask) * (H_REAL if K>=2 else 1)',
            'allin': 'gross_price + fee(gross_price)', 'profit': 'win - allin',
            'roi': 'profit / allin', 'selection': 'distinct games per date; top attention score vs top ask vs top ask within OOS Q5',
        },
    }

    # ---------- historical context ----------
    hist = pd.read_parquet(IN / 'hist_panel.parquet')
    hist['date'] = hist['date'].astype(str)
    hist['side'] = hist['side'].astype(str).str.lower()
    hist['edge'] = hist['hit'].astype(float) - hist['ask'].astype(float)
    hist['game_cluster'] = hist['sport'].astype(str) + '|' + hist['gid'].astype(str)
    hist['date_cluster'] = hist['date'].astype(str)
    hv = hist[(hist['side'] == 'no') & (hist['ask'] >= 0.80) & (hist['ask'] <= 0.97)].copy()
    hist_all = hist[(hist['side'] == 'no') & hist['ask'].notna()].copy()

    def hist_proxy_tests(df, label, B_use=1000):
        tests = []
        # national tv only where flag source is available (NBA/NCAAB/NFL; NHL has no hist schedule)
        subn = df[(df['sport'].isin(['NBA', 'NCAAB', 'NFL'])) & (df['flags_matched'].astype(bool))]
        f = subn['national_tv'].astype(bool)
        if f.any() and (~f).any():
            tests.append(dict(sample=label, proxy='national_tv', n=int(len(subn)),
                              n_true=int(f.sum()), n_false=int((~f).sum()),
                              true_edge=float(subn.loc[f, 'edge'].mean()),
                              false_edge=float(subn.loc[~f, 'edge'].mean()),
                              diff=float(subn.loc[f, 'edge'].mean() - subn.loc[~f, 'edge'].mean()),
                              date_ci=boot_diff(subn['date_cluster'], f, subn['edge'], B=B_use),
                              game_ci=boot_diff(subn['game_cluster'], f, subn['edge'], B=B_use),
                              valid=bool(f.sum() >= 150 and (~f).sum() >= 150)))
        f = df['holiday'].astype(bool)
        if f.any() and (~f).any():
            tests.append(dict(sample=label, proxy='holiday', n=int(len(df)),
                              n_true=int(f.sum()), n_false=int((~f).sum()),
                              true_edge=float(df.loc[f, 'edge'].mean()),
                              false_edge=float(df.loc[~f, 'edge'].mean()),
                              diff=float(df.loc[f, 'edge'].mean() - df.loc[~f, 'edge'].mean()),
                              date_ci=boot_diff(df['date_cluster'], f, df['edge'], B=B_use),
                              game_ci=boot_diff(df['game_cluster'], f, df['edge'], B=B_use),
                              valid=bool(f.sum() >= 150 and (~f).sum() >= 150)))
        subs = df[df['is_prop'].astype(bool)]
        f = subs['star'].astype(bool)
        if f.any() and (~f).any():
            tests.append(dict(sample=label, proxy='star_props', n=int(len(subs)),
                              n_true=int(f.sum()), n_false=int((~f).sum()),
                              true_edge=float(subs.loc[f, 'edge'].mean()),
                              false_edge=float(subs.loc[~f, 'edge'].mean()),
                              diff=float(subs.loc[f, 'edge'].mean() - subs.loc[~f, 'edge'].mean()),
                              date_ci=boot_diff(subs['date_cluster'], f, subs['edge'], B=B_use),
                              game_ci=boot_diff(subs['game_cluster'], f, subs['edge'], B=B_use),
                              valid=bool(f.sum() >= 150 and (~f).sum() >= 150)))
        for t in tests:
            t['date_ci'] = t.get('date_ci')
            t['game_ci'] = t.get('game_ci')
            if t['date_ci']:
                t['date_ci'] = t['date_ci']
        return tests

    hist_tests = hist_proxy_tests(hv, '80_97') + hist_proxy_tests(hist_all, 'all_asks', B_use=800)
    pv = [(t['date_ci'].get('p') if t['date_ci'] else None) if t['valid'] else None for t in hist_tests]
    qv = bh_qvalues(pv)
    for t, qq in zip(hist_tests, qv):
        t['bh_q'] = None if not np.isfinite(qq) else float(qq)

    # historical season/sport summary
    hist_summary = dict(
        n_no_80_97=int(len(hv)), n_no_all=int(len(hist_all)),
        n_dates_80_97=int(hv['date'].nunique()), n_games_80_97=int(hv['game_cluster'].nunique()),
        overall_80_97=dict(hit=float(hv['hit'].mean()), ask=float(hv['ask'].mean()),
                           edge=float(hv['edge'].mean()),
                           date_ci=boot_mean(hv['date_cluster'], hv['edge'], B=B_PRIMARY),
                           game_ci=boot_mean(hv['game_cluster'], hv['edge'], B=B_PRIMARY)),
        actual_hit_all=float(hist_all['hit'].mean()) if len(hist_all) else None,
        by_sport={sp: dict(n=int(len(g)), hit=float(g['hit'].mean()), ask=float(g['ask'].mean()),
                           edge=float(g['edge'].mean()))
                  for sp, g in hv.groupby('sport')},
        by_season={str(k): dict(n=int(len(g)), hit=float(g['hit'].mean()), ask=float(g['ask'].mean()),
                                edge=float(g['edge'].mean()))
                   for k, g in hv.groupby('season')},
    )

    # historical totals context (under legs are ~0.52, not in 80-97 band)
    ht = pd.read_parquet(IN / 'hist_totals.parquet')
    ht['date'] = ht['date'].astype(str)
    ht['edge'] = ht['under_hit'].astype(float) - ht['under_ask'].astype(float)
    ht['game_cluster'] = ht['sport'].astype(str) + '|' + ht['gid'].astype(str)
    ht['date_cluster'] = ht['date'].astype(str)
    ht['flags_coverage'] = (
        ((ht['sport'] == 'NBA') & (ht['season_label'] >= '2021-22')) |
        ((ht['sport'] == 'NCAAB') & (ht['season_label'].isin(['2022-23', '2024-25', '2025-26']))) |
        (ht['sport'] == 'NFL')
    )
    hcov = ht[ht['flags_coverage'] & ht['under_ask'].notna()]
    totals_tests = []
    for proxy in ['national_tv', 'holiday']:
        f = hcov[proxy].astype(bool)
        if f.any() and (~f).any():
            dd = boot_diff(hcov['date_cluster'], f, hcov['edge'], B=1000)
            dg = boot_diff(hcov['game_cluster'], f, hcov['edge'], B=1000)
            totals_tests.append(dict(proxy=proxy, n=int(len(hcov)), n_true=int(f.sum()),
                                     n_false=int((~f).sum()),
                                     true_edge=float(hcov.loc[f, 'edge'].mean()),
                                     false_edge=float(hcov.loc[~f, 'edge'].mean()),
                                     diff=float(hcov.loc[f, 'edge'].mean() - hcov.loc[~f, 'edge'].mean()),
                                     date_ci=dd, game_ci=dg,
                                     valid=bool(f.sum() >= 150 and (~f).sum() >= 150)))
    totals_context = dict(
        note='Historical totals under asks are ~0.52, not the 80-97 NO band; context only for national TV/holiday direction.',
        n_rows=int(len(ht)), n_flag_coverage=int(len(hcov)),
        under_ask_mean=float(ht['under_ask'].mean()) if ht['under_ask'].notna().any() else None,
        overall_under=dict(hit=float(hcov['under_hit'].mean()), ask=float(hcov['under_ask'].mean()),
                           edge=float(hcov['edge'].mean())) if len(hcov) else None,
        tests=totals_tests,
        by_sport={sp: dict(n=int(len(g)), edge=float(g['edge'].mean()),
                           hit=float(g['under_hit'].mean()), ask=float(g['under_ask'].mean()))
                  for sp, g in hcov.groupby('sport')},
    )

    # ---------- results ----------
    pv_primary = quint_tables['oos']['80_97']['q5_minus_q1_date']
    verdict_inputs = dict(
        oos_q5_minus_q1=dict(
            diff=pv_primary['diff'] if pv_primary else None,
            ci_low=pv_primary['ci_low'] if pv_primary else None,
            ci_high=pv_primary['ci_high'] if pv_primary else None,
            p=pv_primary['p'] if pv_primary else None,
            bh_q=quint_tables['oos']['80_97'].get('q5_minus_q1_bh_q'),
            n_q5=pv_primary['n_q5'] if pv_primary else None,
            n_q1=pv_primary['n_q1'] if pv_primary else None,
        ),
        oos_monotone=monotone, n_up_steps=int(n_up),
        oos_quintile_edges=qmeans,
        n_oos=int(test_mask.sum()),
        n_total=int(len(s)),
        primary_sample=int(len(s)),
    )

    out = dict(
        meta=dict(
            study='FBQ-AC1230-2', seed=SEED, H_REAL=H_REAL,
            platt_a=PLATT_A, platt_b=PLATT_B,
            sample='Dec 2026 Kalshi settled NO/under legs, ask 80-97c',
            walk_forward='initial 7 ET dates warm-up; expanding train by date; OOS test dates 8-21',
            attention_components=cont + binaries,
            bootstrap='date- and game-cluster percentile bootstrap',
            primary_metric='hit - real ask (gross, NO side)',
        ),
        primary_overview=primary_overview,
        primary_quintiles=quint_tables,
        primary_bands=bands,
        secondary_proxies=proxy_tests,
        model_eval=model_eval,
        model_pairs=model_pairs,
        model_features=dict(ask_model=['ask'], attn_cal=feat_attn,
                            attn_cal_ask=feat_attn_ask,
                            attn_cal_unconstrained=feat_attn),
        construction=construction,
        historical=dict(panel=hist_summary, proxy_tests=hist_tests,
                        totals_context=totals_context),
        verdict_inputs=verdict_inputs,
        bh_primary_cells=cells_for_bh,
    )
    json.dump(clean(out), open(OUT / 'stageB_results.json', 'w'), indent=2, default=str)
    s.to_parquet(OUT / 'kalshi_scored.parquet', index=False)
    cons_all.to_parquet(OUT / 'construction_tickets.parquet', index=False)
    print(json.dumps(clean(verdict_inputs), indent=2, default=str))
    print('saved', OUT / 'stageB_results.json')


if __name__ == '__main__':
    main()
