#!/usr/bin/env python3
"""GH-028: Injury-report timing and late-scratch hazard conditioning for 80-98% NBA/NHL alt legs.

Offloaded to Agent37 (CoS-108). Reads compact derived inputs from AGENT37_INPUT_DIR and writes
compact evaluation outputs (JSON + small OOS prediction files for frozen_evaluator/blind_recompute)
to AGENT37_OUTPUT_DIR. Read-only on all inputs.

Design summary
- Historical NBA 80-98% fair-prob legs: gh011_hist_hp_legs (2023-24..2025-26).
  Primary calibration panel = played legs (price_source translated_main_fair + consensus_main).
  Synthetic DNP-translated legs (played=0, ask==fair) are reported as a separate non-executable stratum
  and excluded from model fits / ROI claims (CoS-064 synthetic-ask ban).
- Status at horizon (T-24h, T-1h, pre-tip) is rebuilt from official NBA injury report editions
  (gh011_injury_snapshots) with strict coverage: absent player = Not Listed only when an edition exists
  at/before the horizon for that ET game date; otherwise status_unknown and EXCLUDED (never imputed).
  Tip times come from data/nba_factors/team_games.pkl (tip_et_hour) for historical games.
- Walk-forward: fit status-blind and status-conditioned logistic/isotonic recalibrators on
  2023-24 + 2024-25, validate on 2025-26. Final OOS 2026-27 uses Dec-2026 F3 NBA real Kalshi asks
  (fbq795_work/f3_panel; quote-time injury_status from quote_time_log), zero refit (plus expanding
  refit sensitivity). Nov 28-29 excluded everywhere.
- Real-ask EV/Kelly with exact taker fee ceil(0.07*C*p*(1-p)*100)/100; RFQ haircut scenario grid
  reported separately (no certified single-leg empirical RFQ haircut exists; maker ROI not claimed).
- Cluster bootstrap 95% CIs by game (gid) and ET slate date; BH/Holm across buckets.
- NHL: coverage audit only; historical NHL injury timestamps absent and F3 NHL quote_time_log
  injury_status is null -> status_unknown excluded, status-conditioned arm non-estimable.
"""
import json
import math
import os
import re

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

BASE_IN = os.environ.get('AGENT37_INPUT_DIR', '/workspace/master-betting/research/freebuff_runs/gh028_work/agent37_input')
IN = BASE_IN
for _cand in (BASE_IN, os.path.join(BASE_IN, 'agent37_input')):
    if os.path.exists(os.path.join(_cand, 'hist_hp_legs.parquet')):
        IN = _cand
        break
OUT = os.environ.get('AGENT37_OUTPUT_DIR', '/workspace/master-betting/research/freebuff_runs/gh028_work/agent37_out')
os.makedirs(OUT, exist_ok=True)
B_BOOT = 2000
SEED = 20261227
EPS = 1e-6


# ----------------------------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------------------------
def norm_name_simple(s):
    s = str(s).lower().replace('.', '').replace("'", '').replace('-', ' ')
    s = re.sub(r'\b(jr|sr|ii|iii|iv|v)\b', '', s)
    s = re.sub(r'[^a-z ]', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def norm_name(x):
    if x is None:
        return ''
    if ',' in str(x):
        last, first = [p.strip() for p in str(x).split(',', 1)]
        return norm_name_simple(first + ' ' + last)
    return norm_name_simple(x)


def oarr(s):
    return np.asarray(pd.Series(s).astype(str), dtype=object)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


def expit(x):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(x, dtype=float), -40, 40)))


def ceil_cent(x):
    cents = np.asarray(x, dtype=float) * 100.0
    r = np.round(cents, 6)
    out = np.ceil(r - 1e-9) / 100.0
    return float(out) if np.ndim(out) == 0 else out


def kalshi_taker_fee(contracts, price):
    c = np.asarray(contracts, dtype=float)
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return ceil_cent(0.07 * c * p * (1.0 - p))


def py(o):
    if isinstance(o, dict):
        return {str(k): py(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [py(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not math.isfinite(o) else o
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def rnd(x, nd=6):
    if x is None:
        return None
    try:
        v = float(x)
    except Exception:
        return x
    if not math.isfinite(v):
        return None
    return round(v, nd)


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def log_loss(p, y):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece_bins(p, y, edges):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    edges = np.asarray(edges, float)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, len(edges) - 2)
    tot = 0.0
    for b in range(len(edges) - 1):
        m = idx == b
        nb = int(m.sum())
        if nb == 0:
            continue
        tot += nb / len(p) * abs(float(y[m].mean()) - float(p[m].mean()))
    return float(tot)


def ece10(p, y):
    return ece_bins(p, y, np.linspace(0.0, 1.0, 11))


def ece_high(p, y):
    # 9 bins over the 0.80-0.98 evaluation range (0.02 width)
    return ece_bins(p, y, np.linspace(0.80, 0.98, 10))


def calib_slope(p, y):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    if len(np.unique(y)) < 2 or len(p) < 20:
        return None, None
    try:
        lr = LogisticRegression(C=1e6, max_iter=2000, solver='lbfgs')
        X = logit(p).reshape(-1, 1)
        lr.fit(X, y.astype(int))
        return float(lr.coef_[0][0]), float(lr.intercept_[0])
    except Exception:
        return None, None


def point_metrics(y, p):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    sl, ic = calib_slope(p, y)
    return {
        'n': int(len(y)),
        'hit_rate': float(y.mean()),
        'miss_rate': float(1 - y.mean()),
        'mean_p': float(p.mean()),
        'brier': brier(p, y),
        'log_loss': log_loss(p, y),
        'ece_10bin': ece10(p, y),
        'ece_highprob_0p80_0p98': ece_high(p, y),
        'calibration_slope': sl,
        'calibration_intercept': ic,
    }


def cluster_codes(values):
    codes, uniq = pd.factorize(pd.Series(values).astype(str), sort=True)
    return codes.astype(np.int64), len(uniq)


def boot_index(clusters, B=B_BOOT, seed=SEED):
    codes, C = cluster_codes(clusters)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    return codes, C, idx


def boot_ratio(idx, sums_num, sums_den):
    num = idx @ sums_num
    den = idx @ sums_den
    out = np.full(len(idx), np.nan, dtype=float)
    ok = den != 0
    out[ok] = num[ok] / den[ok]
    return out


def cluster_sum(codes, C, w):
    return np.bincount(codes, weights=np.asarray(w, float), minlength=C).astype(float)


def boot_mean_metric(idx, codes, C, w):
    sn = cluster_sum(codes, C, w)
    sd = cluster_sum(codes, C, np.ones(len(codes)))
    return boot_ratio(idx, sn, sd)


def ci_pct(x, lo=2.5, hi=97.5):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return [None, None]
    return [float(np.percentile(x, lo)), float(np.percentile(x, hi))]


def p_le0(boot):
    b = np.asarray(boot, float)
    b = b[np.isfinite(b)]
    if len(b) == 0:
        return None
    return float((np.sum(b <= 0) + 1) / (len(b) + 1))


def p_two_sided_zero(boot):
    b = np.asarray(boot, float)
    b = b[np.isfinite(b)]
    if len(b) == 0:
        return None
    p_lo = (np.sum(b <= 0) + 1) / (len(b) + 1)
    p_hi = (np.sum(b >= 0) + 1) / (len(b) + 1)
    return float(min(1.0, 2.0 * min(p_lo, p_hi)))


def bh_holm(labels, pvals):
    pairs = [(lab, p) for lab, p in zip(labels, pvals) if p is not None and np.isfinite(p)]
    m = len(pairs)
    out = {}
    if m == 0:
        return out
    order = sorted(range(m), key=lambda i: pairs[i][1])
    bh = [None] * m
    holm = [None] * m
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        q = min(prev, pairs[i][1] * m / (rank + 1))
        prev = q
        bh[i] = min(1.0, q)
    prev = 0.0
    for rank in range(m):
        i = order[rank]
        h = min(1.0, max(prev, pairs[i][1] * (m - rank)))
        prev = h
        holm[i] = h
    for i, (lab, p) in enumerate(pairs):
        out[lab] = {'p': float(p), 'bh_q': float(bh[i]), 'holm_p': float(holm[i])}
    return out


# ----------------------------------------------------------------------------------------------
# Status construction / bucket helpers
# ----------------------------------------------------------------------------------------------
BUCKET_ORDER = ['confirmed_out', 'questionable', 'confirmed_starter', 'confirmed_other', 'status_unknown']


def status_to_bucket(status, starter_share):
    s = str(status)
    if s == 'status_unknown':
        return 'status_unknown'
    if s == 'Out':
        return 'confirmed_out'
    if s in ('Questionable', 'Doubtful'):
        return 'questionable'
    # Available / Probable / Not Listed
    if starter_share is not None and np.isfinite(starter_share) and starter_share >= 0.5:
        return 'confirmed_starter'
    return 'confirmed_other'


def build_hist_status(h, snap, tg):
    """Attach status_T24h/T1h/pretip from official reports to historical leg rows."""
    h = h.reset_index(drop=True)
    snap = snap.copy()
    snap['rd'] = pd.to_datetime(snap['report_utc'], utc=True).dt.tz_convert(None).values.astype('datetime64[ns]')
    snap['pn'] = snap['player'].map(norm_name)
    snap = snap.dropna(subset=['rd'])
    snap = snap.sort_values('rd').drop_duplicates(['game_date', 'pn', 'rd'], keep='last')

    tg = tg.copy()
    tg['gid'] = tg['gid'].astype(str)
    tg['date_s'] = pd.to_datetime(tg['date']).dt.strftime('%Y-%m-%d')
    base = pd.to_datetime(tg['date_s']).dt.tz_localize('America/New_York')
    tip = base + pd.to_timedelta(tg['tip_et_hour'].astype(float), unit='h')
    tg['tip_dt'] = tip.dt.tz_convert('UTC').dt.tz_convert(None)
    tip_map = tg.drop_duplicates('gid').set_index('gid')['tip_dt'].to_dict()

    h = h.copy()
    h['gid'] = h['gid'].astype(str)
    h['pn'] = h['player_norm'].astype(str).map(norm_name)
    h['date_s'] = pd.to_datetime(h['date']).dt.strftime('%Y-%m-%d')
    h['tip_dt'] = h['gid'].map(tip_map)
    tip_dt = h['tip_dt']
    tip_ns = pd.Series(pd.to_datetime(tip_dt, utc=True).dt.tz_convert(None)).astype('datetime64[ns]').values
    tip_missing = pd.isna(tip_dt).values

    n = len(h)
    status_cols = {}
    for name, off_h in [('T24h', 24), ('T1h', 1), ('pretip', 0)]:
        status_cols[name] = np.full(n, 'status_unknown', dtype=object)

    snap_by_date = {d: g for d, g in snap.groupby('game_date', sort=False)}
    off_ns = {'T24h': int(24 * 3600 * 1e9), 'T1h': int(3600 * 1e9), 'pretip': 0}
    unknown_counts = {}
    for date_s, idx in h.groupby('date_s', sort=False).groups.items():
        idx = np.asarray(idx)
        g = snap_by_date.get(date_s)
        if g is None or len(g) == 0:
            for name in ('T24h', 'T1h', 'pretip'):
                status_cols[name][idx] = 'status_unknown'
                unknown_counts[name] = unknown_counts.get(name, 0) + len(idx)
            continue
        times = np.sort(g['rd'].values.astype('datetime64[ns]')).astype('datetime64[ns]')
        # unique edition times
        times = np.unique(times)
        tns = times.astype('datetime64[ns]').view('int64')
        codes, uniq = pd.factorize(oarr(g['pn']), sort=False)
        t_index = np.searchsorted(tns, g['rd'].values.astype('datetime64[ns]').view('int64'))
        smat = np.full((len(uniq), len(tns)), 'Not Listed', dtype=object)
        smat[codes, t_index] = oarr(g['status'])
        pn_map = pd.Series(np.arange(len(uniq)), index=uniq)
        pn_all = oarr(h['pn'])
        leg_pidx = pn_map.reindex(pn_all[idx]).fillna(-1).astype(int).to_numpy()
        leg_tip = tip_ns[idx]
        leg_tip_missing = tip_missing[idx]
        for name in ('T24h', 'T1h', 'pretip'):
            cut = leg_tip - off_ns[name]
            j = np.searchsorted(tns, cut, side='right') - 1
            valid = (j >= 0) & (~leg_tip_missing)
            vals = np.full(len(idx), 'status_unknown', dtype=object)
            if valid.any():
                jj = j[valid]
                pp = leg_pidx[valid]
                listed = pp >= 0
                vv = np.full(len(jj), 'Not Listed', dtype=object)
                if listed.any():
                    vv[listed] = smat[pp[listed], jj[listed]]
                vals[valid] = vv
            status_cols[name][idx] = vals
            unknown_counts[name] = unknown_counts.get(name, 0) + int((vals == 'status_unknown').sum())

    h['status_T24h'] = status_cols['T24h']
    h['status_T1h'] = status_cols['T1h']
    h['status_pretip'] = status_cols['pretip']
    h['tip_utc_hist'] = tip_dt.astype(str)
    # late scratch diagnostic (post-quote realized, not a quote-time feature)
    h['late_scratch_from_T1h'] = ((~h['status_T1h'].isin(['Out', 'status_unknown'])) & (h['status_pretip'] == 'Out')).astype(int)
    h['late_scratch_from_T24h'] = ((~h['status_T24h'].isin(['Out', 'status_unknown'])) & (h['status_pretip'] == 'Out')).astype(int)
    return h, unknown_counts, int(tip_missing.sum())


# ----------------------------------------------------------------------------------------------
# Features and model fitting
# ----------------------------------------------------------------------------------------------
FEATURE_NAMES = ['logit_p', 'd_questionable', 'd_confirmed_out', 'd_confirmed_other',
                 'starter_share_z', 'min_ewm10_z', 'logit_x_q', 'logit_x_other', 'logit_x_out']


def make_design(df, stats=None, fit=False):
    p = np.clip(df['p_input'].astype(float).values, EPS, 1 - EPS)
    x1 = logit(p)
    b = oarr(df['bucket'])
    dq = (b == 'questionable').astype(float)
    dout = (b == 'confirmed_out').astype(float)
    dother = (b == 'confirmed_other').astype(float)
    ss = df['role_starter_share'].astype(float).values
    mn = df['role_min_ewm10'].astype(float).values
    if fit or stats is None:
        ss_med = float(np.nanmedian(ss)) if np.isfinite(ss).any() else 0.0
        mn_med = float(np.nanmedian(mn)) if np.isfinite(mn).any() else 0.0
        ss = np.where(np.isfinite(ss), ss, ss_med)
        mn = np.where(np.isfinite(mn), mn, mn_med)
        ss_mean, ss_std = float(ss.mean()), float(ss.std())
        mn_mean, mn_std = float(mn.mean()), float(mn.std())
        if not np.isfinite(ss_std) or ss_std < 1e-9:
            ss_std = 1.0
        if not np.isfinite(mn_std) or mn_std < 1e-9:
            mn_std = 1.0
        stats = {
            'starter_share_median': ss_med, 'starter_share_mean': ss_mean, 'starter_share_std': ss_std,
            'min_ewm10_median': mn_med, 'min_ewm10_mean': mn_mean, 'min_ewm10_std': mn_std,
        }
    else:
        ss = np.where(np.isfinite(ss), ss, stats['starter_share_median'])
        mn = np.where(np.isfinite(mn), mn, stats['min_ewm10_median'])
    ss_z = (ss - stats['starter_share_mean']) / stats['starter_share_std']
    mn_z = (mn - stats['min_ewm10_mean']) / stats['min_ewm10_std']
    X = np.column_stack([x1, dq, dout, dother, ss_z, mn_z, x1 * dq, x1 * dother, x1 * dout])
    return X, stats


def fit_logistic(X, y):
    lr = LogisticRegression(C=1e9, max_iter=3000, solver='lbfgs')
    lr.fit(X, y.astype(int))
    return lr


def fit_iso(x, y):
    iso = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds='clip')
    iso.fit(np.asarray(x, float), np.asarray(y, float))
    return iso


def fit_models(train_df):
    y = train_df['y'].astype(float).values
    fair = np.clip(train_df['p_input'].astype(float).values, EPS, 1 - EPS)
    x1 = logit(fair).reshape(-1, 1)
    out = {'n_train': int(len(train_df)),
           'bucket_counts_train': {k: int(v) for k, v in train_df['bucket'].value_counts().to_dict().items()}}
    blind_logit = fit_logistic(x1, y)
    blind_iso = fit_iso(fair, y)
    Xc, stats = make_design(train_df, fit=True)
    cond_logit = fit_logistic(Xc, y)
    # status-conditioned isotonic: bucket-wise isotonic on price prob, fallback global
    global_iso = fit_iso(fair, y)
    iso_by_bucket = {}
    for b in BUCKET_ORDER:
        m = (oarr(train_df['bucket']) == b)
        if m.sum() >= 200 and len(np.unique(y[m])) >= 2:
            iso_by_bucket[b] = fit_iso(fair[m], y[m])
    out.update({
        'blind_logit': blind_logit, 'blind_iso': blind_iso,
        'cond_logit': cond_logit, 'cond_iso_by_bucket': iso_by_bucket, 'cond_iso_global': global_iso,
        'stats': stats,
        'cond_logit_coefficients': {'intercept': float(cond_logit.intercept_[0]),
                                    'coef': {name: float(c) for name, c in zip(FEATURE_NAMES, cond_logit.coef_[0])}},
        'blind_logit_coefficients': {'intercept': float(blind_logit.intercept_[0]),
                                     'coef': float(blind_logit.coef_[0][0])},
    })
    return out


def predict_models(models, df):
    fair = np.clip(df['p_input'].astype(float).values, EPS, 1 - EPS)
    X1 = logit(fair).reshape(-1, 1)
    Xc, _ = make_design(df, stats=models['stats'], fit=False)
    preds = {
        'market_raw': fair,
        'status_blind_logit': models['blind_logit'].predict_proba(X1)[:, 1],
        'status_blind_iso': models['blind_iso'].predict(fair),
        'status_cond_logit': models['cond_logit'].predict_proba(Xc)[:, 1],
    }
    p_iso = np.empty(len(df), dtype=float)
    buckets = oarr(df['bucket'])
    for b in np.unique(buckets):
        m = buckets == b
        iso = models['cond_iso_by_bucket'].get(b, models['cond_iso_global'])
        p_iso[m] = iso.predict(fair[m])
    preds['status_cond_iso'] = p_iso
    return {k: np.clip(np.asarray(v, float), EPS, 1 - EPS) for k, v in preds.items()}


# ----------------------------------------------------------------------------------------------
# Evaluation helpers (clustered bootstrap + bucket tables)
# ----------------------------------------------------------------------------------------------
def add_boot_metrics(eval_df, y_col, model_preds, baseline_names, bucket_models, B=B_BOOT):
    """Compute metrics, cluster bootstrap CIs/comparisons, and bucket tables for one eval frame."""
    y = eval_df[y_col].astype(float).values
    n = len(eval_df)
    gid = oarr(eval_df['gid'])
    date = oarr(eval_df['date'])
    boots = {}
    for cl_name, cl in [('game', gid), ('date', date)]:
        codes, C, idx = boot_index(cl, B=B, seed=SEED)
        boots[cl_name] = {'codes': codes, 'C': C, 'idx': idx, 'n_clusters': int(C)}
    bucket = oarr(eval_df['bucket'])

    res = {'n': int(n), 'n_games': int(pd.Series(gid).nunique()), 'n_dates': int(pd.Series(date).nunique()),
           'models': {}, 'comparisons': [], 'bucket_counts': {b: int((bucket == b).sum()) for b in BUCKET_ORDER},
           'bucket_tables': {}}

    # point metrics + CIs for each model
    for mname, p in model_preds.items():
        p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
        pm = point_metrics(y, p)
        mres = dict(pm)
        bvec = (p - y) ** 2
        llvec = -(y * np.log(p) + (1 - y) * np.log(1 - p))
        for cl_name in ('game', 'date'):
            bt = boots[cl_name]
            b_boot = boot_mean_metric(bt['idx'], bt['codes'], bt['C'], bvec)
            ll_boot = boot_mean_metric(bt['idx'], bt['codes'], bt['C'], llvec)
            mres[f'brier_ci95_{cl_name}'] = ci_pct(b_boot)
            mres[f'log_loss_ci95_{cl_name}'] = ci_pct(ll_boot)
        res['models'][mname] = mres

    # comparisons: model vs baseline for Brier / log-loss improvements (positive = model better)
    for mname in model_preds:
        for bname in baseline_names:
            if mname == bname or bname not in model_preds:
                continue
            pm = np.clip(np.asarray(model_preds[mname], float), EPS, 1 - EPS)
            pb = np.clip(np.asarray(model_preds[bname], float), EPS, 1 - EPS)
            d_brier = (pb - y) ** 2 - (pm - y) ** 2
            d_ll = (-(y * np.log(pb) + (1 - y) * np.log(1 - pb))) - (-(y * np.log(pm) + (1 - y) * np.log(1 - pm)))
            crec = {'model': mname, 'baseline': bname,
                    'delta_brier': float(d_brier.mean()), 'delta_logloss': float(d_ll.mean())}
            for cl_name in ('game', 'date'):
                bt = boots[cl_name]
                bb = boot_mean_metric(bt['idx'], bt['codes'], bt['C'], d_brier)
                lb = boot_mean_metric(bt['idx'], bt['codes'], bt['C'], d_ll)
                crec[f'delta_brier_ci95_{cl_name}'] = ci_pct(bb)
                crec[f'delta_brier_p_le0_{cl_name}'] = p_le0(bb)
                crec[f'delta_logloss_ci95_{cl_name}'] = ci_pct(lb)
                crec[f'delta_logloss_p_le0_{cl_name}'] = p_le0(lb)
            res['comparisons'].append(crec)

    # bucket tables
    for mname in bucket_models:
        if mname not in model_preds:
            continue
        p = np.clip(np.asarray(model_preds[mname], float), EPS, 1 - EPS)
        btab = {}
        for b in BUCKET_ORDER:
            mask = bucket == b
            nb = int(mask.sum())
            if nb == 0:
                btab[b] = {'n': 0, 'note': 'not_estimable (n=0)'}
                continue
            miss = 1.0 - y[mask]
            exp_miss = 1.0 - p[mask]
            gap = miss - exp_miss
            rec = {'n': nb, 'hit_rate': float(y[mask].mean()), 'miss_rate': float(miss.mean()),
                   'mean_p': float(p[mask].mean()), 'expected_miss': float(exp_miss.mean()),
                   'calibration_gap_obs_minus_exp': float(gap.mean())}
            for cl_name, cl in [('game', gid), ('date', date)]:
                bt = boots[cl_name]
                idx = bt['idx']
                codes = bt['codes']
                C = bt['C']
                # miss-rate CI restricted to bucket rows (cluster sums over all clusters)
                w_miss = np.zeros(n); w_miss[mask] = miss
                w_cnt = mask.astype(float)
                sn = cluster_sum(codes, C, w_miss)
                sd = cluster_sum(codes, C, w_cnt)
                rec[f'miss_rate_ci95_{cl_name}'] = ci_pct(boot_ratio(idx, sn, sd))
                w_gap = np.zeros(n); w_gap[mask] = gap
                sg = cluster_sum(codes, C, w_gap)
                gb = boot_ratio(idx, sg, sd)
                rec[f'calibration_gap_ci95_{cl_name}'] = ci_pct(gb)
                rec[f'calibration_gap_p_two_sided_{cl_name}'] = p_two_sided_zero(gb)
                rec[f'calibration_gap_p_le0_{cl_name}'] = p_le0(gb)
            btab[b] = rec
        # BH/Holm across buckets with n>0 using game p-values (and date separately)
        for cl_name in ('game', 'date'):
            labels = [b for b in BUCKET_ORDER if b in btab and btab[b].get('n', 0) > 0]
            pvals = [btab[b].get(f'calibration_gap_p_two_sided_{cl_name}') for b in labels]
            adj = bh_holm(labels, pvals)
            for b in labels:
                if b in adj:
                    btab[b][f'bh_q_{cl_name}'] = adj[b]['bh_q']
                    btab[b][f'holm_p_{cl_name}'] = adj[b]['holm_p']
        res['bucket_tables'][mname] = btab

    res['_boot_objects'] = boots  # internal, removed before JSON
    return res


def clean_eval_res(res):
    res = dict(res)
    res.pop('_boot_objects', None)
    return py(res)


# ----------------------------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------------------------
def main():
    results = {'study_id': 'GH-028', 'generated_by': 'gh028_injury_timing_analysis.py',
               'compute_plane': 'Agent37', 'bootstrap_B': B_BOOT, 'seed': SEED}

    # ---------------- Load inputs ----------------
    hp = pd.read_parquet(os.path.join(IN, 'hist_hp_legs.parquet'))
    hp = hp[(hp['fair'] >= 0.80) & (hp['fair'] <= 0.98)].copy()
    snap = pd.read_parquet(os.path.join(IN, 'injury_snapshots.parquet'),
                           columns=['report_utc', 'game_date', 'tip_utc', 'team', 'player', 'status'])
    tg = pd.read_parquet(os.path.join(IN, 'team_games_slim.parquet'))
    f3 = pd.read_parquet(os.path.join(IN, 'f3_panel.parquet'))
    f3n = pd.read_parquet(os.path.join(IN, 'f3_nhl.parquet'))
    inj_hist = pd.read_parquet(os.path.join(IN, 'injury_hist.parquet'))
    inj_raw = pd.read_parquet(os.path.join(IN, 'injury_raw_ext.parquet'))
    box = pd.read_parquet(os.path.join(IN, 'box_compact.parquet'))
    f3_audit = json.load(open(os.path.join(IN, 'f3_coverage_audit.json')))
    nhl_cov = json.load(open(os.path.join(IN, 'nhl_f3_coverage.json')))
    nhl_hist = json.load(open(os.path.join(IN, 'nhl_hist_audit.json')))

    hp = hp.reset_index(drop=True)
    hp['date_s'] = pd.to_datetime(hp['date']).dt.strftime('%Y-%m-%d')
    hp['mmdd'] = hp['date_s'].str[5:10]
    hp['excluded_nov2829'] = hp['mmdd'].isin(['11-28', '11-29']).astype(int)
    hp['pid'] = hp['pid'].astype(str)
    hp['gid'] = hp['gid'].astype(str)
    hp['season'] = hp['season'].astype(str)
    hp['played'] = hp['played'].astype(float)
    hp['is_yes'] = (hp['side'].astype(str).str.upper() == 'YES').astype(int)

    # ---------------- Historical status at horizons ----------------
    hp, unknown_counts, tip_missing = build_hist_status(hp, snap, tg)

    # Primary played calibration panel: translated_main_fair + consensus_main, played=1
    played_mask = (hp['played'] == 1) & (hp['price_source'].isin(['translated_main_fair', 'consensus_main']))
    dnp_mask = (hp['price_source'] == 'dnp_translated_alt') & (hp['played'] == 0)
    hp_primary = hp[played_mask].copy().reset_index(drop=True)
    hp_dnp = hp[dnp_mask].copy().reset_index(drop=True)

    # Bucket assignment per horizon
    for hz, col in [('T-24h', 'status_T24h'), ('T-1h', 'status_T1h'), ('pre-tip', 'status_pretip')]:
        hp_primary[f'bucket_{hz}'] = [status_to_bucket(s, r) for s, r in
                                      zip(hp_primary[col].values, hp_primary['usage_starter_pf'].astype(float).values)]
        hp_dnp[f'bucket_{hz}'] = [status_to_bucket(s, 0.0) for s in hp_dnp[col].values]

    # Agreement with GH-011 fields (validation of rebuild)
    def agreement(ours, theirs):
        ours = oarr(ours); theirs = oarr(theirs)
        m = ours != 'status_unknown'
        eq = (ours[m] == theirs[m])
        return {'n_compared': int(m.sum()), 'match_rate': float(eq.mean()) if len(eq) else None,
                'n_mismatch': int((~eq).sum())}
    results['data_audit'] = {
        'hist_hp_legs_80_98_total': int(len(hp)),
        'hist_by_price_source': {str(k): int(v) for k, v in hp['price_source'].value_counts().to_dict().items()},
        'hist_by_season': {str(k): int(v) for k, v in hp['season'].value_counts().sort_index().to_dict().items()},
        'hist_status_unknown_counts_rows_all_80_98': {k: int(v) for k, v in unknown_counts.items()},
        'hist_tip_missing_rows': int(tip_missing),
        'hist_nov2829_excluded_rows_all_sources': int(hp['excluded_nov2829'].sum()),
        'hist_nov2829_excluded_rows_primary': int(hp_primary['excluded_nov2829'].sum()),
        'status_source': 'Official NBA injury report editions (gh011_injury_snapshots), report_utc; '
                         'absent player = Not Listed only if >=1 edition exists at/before horizon for that ET game date; '
                         'otherwise status_unknown and excluded. Tip times from data/nba_factors/team_games.pkl tip_et_hour.',
        'gh011_agreement_T1h_status_at_freeze': agreement(hp_primary['status_T1h'].values,
                                                         hp_primary['status_at_freeze'].values),
        'gh011_agreement_pretip_status_pre_tip': agreement(hp_primary['status_pretip'].values,
                                                           hp_primary['status_pre_tip'].values),
    }
    # full 80-98 raw status by horizon (played + dnp) for coverage transparency
    raw_status_cov = {}
    for hz, col in [('T-24h', 'status_T24h'), ('T-1h', 'status_T1h'), ('pre-tip', 'status_pretip')]:
        raw_status_cov[hz] = {str(k): int(v) for k, v in hp[col].value_counts().to_dict().items()}
    results['data_audit']['hist_raw_status_counts_by_horizon'] = raw_status_cov

    # ---------------- Historical walk-forward validation (2025-26) ----------------
    train_seasons = ['2023-24', '2024-25']
    val_season = '2025-26'
    hist_val = {'train_seasons': train_seasons, 'val_season': val_season,
                'primary_panel': 'played=1, price_source in {translated_main_fair, consensus_main}; '
                                 'synthetic dnp_translated_alt excluded from fit/validation',
                'horizons': {}}
    models_by_hz = {}
    for hz in ['T-24h', 'T-1h', 'pre-tip']:
        df_h = hp_primary.copy()
        df_h['bucket'] = df_h[f'bucket_{hz}']
        df_h['p_input'] = df_h['fair'].astype(float)
        df_h['y'] = df_h['hit'].astype(float)
        df_h['role_starter_share'] = df_h['usage_starter_pf'].astype(float)
        df_h['role_min_ewm10'] = df_h['usage_min_ewm10'].astype(float)
        df_h['date'] = df_h['date_s']
        df_h['gid'] = df_h['gid'].astype(str)
        unknown_mask = df_h['bucket'].eq('status_unknown')
        fit_df = df_h[df_h['season'].isin(train_seasons) & ~unknown_mask & (df_h['excluded_nov2829'] == 0)].copy()
        val_df = df_h[(df_h['season'] == val_season) & ~unknown_mask & (df_h['excluded_nov2829'] == 0)].copy()
        models = fit_models(fit_df)
        models_by_hz[hz] = models
        preds = predict_models(models, val_df)
        evres = add_boot_metrics(val_df, 'y', preds,
                                 baseline_names=['market_raw', 'status_blind_logit'],
                                 bucket_models=['market_raw', 'status_blind_logit', 'status_cond_logit', 'status_cond_iso'])
        hz_out = {
            'definition': {'T-24h': 'last official report edition <= tip - 24h',
                           'T-1h': 'last official report edition <= tip - 1h (GH-011 freeze ~ T-60m)',
                           'pre-tip': 'last official report edition <= tip'}[hz],
            'train_n': int(len(fit_df)),
            'val_n': int(len(val_df)),
            'val_excluded_status_unknown': int(((df_h['season'] == val_season) & unknown_mask).sum()),
            'val_excluded_nov2829': int(((df_h['season'] == val_season) & (df_h['excluded_nov2829'] == 1)).sum()),
            'train_bucket_counts': {k: int(v) for k, v in fit_df['bucket'].value_counts().to_dict().items()},
            'val_bucket_counts': {k: int(v) for k, v in val_df['bucket'].value_counts().to_dict().items()},
            'status_cond_logit_coefficients': models['cond_logit_coefficients'],
            'blind_logit_coefficients': models['blind_logit_coefficients'],
            'role_stats_train': models['stats'],
        }
        hz_out.update(clean_eval_res(evres))
        hist_val['horizons'][hz] = hz_out
        print(f'[hist] {hz}: train={len(fit_df)} val={len(val_df)} '
              f'brier raw={evres["models"]["market_raw"]["brier"]:.6f} '
              f'cond={evres["models"]["status_cond_logit"]["brier"]:.6f} '
              f'blind={evres["models"]["status_blind_logit"]["brier"]:.6f}', flush=True)
    results['historical_validation'] = hist_val

    # ---------------- Historical DNP synthetic stratum (descriptive only) ----------------
    dnp_out = {
        'note': 'Synthetic non-executable stratum: gh011 constructed dnp_translated_alt rows only for played=0 (DNP) '
                'players with ask==fair (CoS-064 synthetic-ask ban); hit is deterministic by side (NO=1, YES=0). '
                'EXCLUDED from model fits, validation, and all ROI claims. Reported only for late-scratch/Out bucket descriptive coverage.',
        'n_rows': int(len(hp_dnp)),
        'by_horizon': {},
    }
    for hz, col in [('T-24h', 'status_T24h'), ('T-1h', 'status_T1h'), ('pre-tip', 'status_pretip')]:
        d = hp_dnp
        tab = {}
        for b, grp in d.groupby(f'bucket_{hz}'):
            tab[str(b)] = {'n': int(len(grp)), 'hit_rate': float(grp['hit'].mean()),
                           'miss_rate': float(1 - grp['hit'].mean())}
        late_col = 'late_scratch_from_T24h' if hz == 'T-24h' else ('late_scratch_from_T1h' if hz == 'T-1h' else None)
        late_info = {}
        if late_col:
            late_info = {
                'late_scratch_rows_rebuilt': int(d[late_col].sum()),
                'late_scratch_miss_rate': float(1 - d.loc[d[late_col] == 1, 'hit'].mean()) if d[late_col].sum() else None,
                'gh011_late_to_out_final_rows': int(d['late_to_out_final'].fillna(0).astype(int).sum()),
                'gh011_late_to_out_final_miss_rate': float(1 - d.loc[d['late_to_out_final'] == 1, 'hit'].mean()) if d['late_to_out_final'].fillna(0).astype(int).sum() else None,
            }
        dnp_out['by_horizon'][hz] = {'by_bucket': tab, 'late_scratch': late_info}
    results['historical_dnp_synthetic_stratum'] = dnp_out

    # ---------------- F3 NBA 2026-27 side legs and role features ----------------
    f3 = f3.copy()
    f3['gid'] = f3['gid'].astype(str)
    f3['pid'] = f3['pid'].astype(str)
    f3['date'] = pd.to_datetime(f3['date']).dt.strftime('%Y-%m-%d')
    f3['slate_date'] = pd.to_datetime(f3['slate_date']).dt.strftime('%Y-%m-%d')
    f3['et_date_ok'] = (f3['date'] == f3['slate_date'])
    f3['decision_dt'] = pd.to_datetime(f3['decision_ts_utc'], utc=True).dt.tz_convert(None)
    f3['tip_dt'] = pd.to_datetime(f3['game_start_ts'], utc=True).dt.tz_convert(None)
    # ET slate-date verification from game_start_ts
    gs_et = pd.to_datetime(f3['game_start_ts'], utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    f3['game_start_et_date'] = gs_et
    f3['et_start_ok'] = (gs_et == f3['date'])

    yes_mask = (f3['p_market'] >= 0.80) & (f3['p_market'] <= 0.98)
    no_mask = ((1.0 - f3['p_market']) >= 0.80) & ((1.0 - f3['p_market']) <= 0.98)
    yl = f3[yes_mask].copy()
    yl['side'] = 'YES'; yl['p_mid'] = yl['p_market'].astype(float)
    yl['ask'] = yl['yes_ask'].astype(float); yl['y'] = yl['y'].astype(float)
    nl = f3[no_mask].copy()
    nl['side'] = 'NO'; nl['p_mid'] = 1.0 - nl['p_market'].astype(float)
    nl['ask'] = nl['no_ask'].astype(float); nl['y'] = 1.0 - nl['y'].astype(float)
    legs = pd.concat([yl, nl], ignore_index=True, sort=False)
    legs['raw_status'] = legs['injury_status'].astype(str)
    legs['status_mapped'] = legs['raw_status'].str.strip().str.lower().map({
        'not listed': 'Not Listed', 'available': 'available', 'probable': 'available',
        'day-to-day': 'questionable', 'questionable': 'questionable', 'doubtful': 'questionable',
        'questionable': 'questionable', 'out': 'Out'})
    legs['status_mapped'] = legs['status_mapped'].fillna('status_unknown')
    legs['is_yes'] = (legs['side'] == 'YES').astype(int)
    legs['market_cat'] = legs['series'].astype(str)

    # F3 NBA role features from box_compact 2026-27 strictly prior ET games
    b26 = box[box['season_label'] == '2026-27'].copy()
    b26['pid'] = b26['pid'].astype(str)
    b26['date_et'] = pd.to_datetime(b26['date_et']).dt.strftime('%Y-%m-%d')
    b26['min'] = pd.to_numeric(b26['min'], errors='coerce')
    b26['starter'] = pd.to_numeric(b26['starter'], errors='coerce')
    b26['dnp'] = pd.to_numeric(b26['dnp'], errors='coerce').fillna(0)
    b26 = b26.sort_values(['pid', 'date_et'])
    prior_cache = {}
    box_by_pid = {p: g for p, g in b26.groupby('pid', sort=False)}
    for pid, date_s in legs[['pid', 'date']].drop_duplicates().itertuples(index=False):
        g = box_by_pid.get(pid)
        if g is None:
            prior_cache[(pid, date_s)] = (np.nan, np.nan, 0)
            continue
        pg = g[g['date_et'] < date_s]
        pg = pg[(pg['dnp'] == 0) & pg['min'].notna()]
        if len(pg) == 0:
            prior_cache[(pid, date_s)] = (np.nan, np.nan, 0)
            continue
        ss = float(pg['starter'].mean())
        mn = float(pg['min'].ewm(span=10, adjust=False).mean().iloc[-1])
        prior_cache[(pid, date_s)] = (ss, mn, int(len(pg)))
    legs['role_starter_share'] = [prior_cache[(p, d)][0] for p, d in zip(legs['pid'], legs['date'])]
    legs['role_min_ewm10'] = [prior_cache[(p, d)][1] for p, d in zip(legs['pid'], legs['date'])]
    legs['role_n_prior_games'] = [prior_cache[(p, d)][2] for p, d in zip(legs['pid'], legs['date'])]
    legs['role_missing'] = (~np.isfinite(legs['role_starter_share'].astype(float))).astype(int)

    legs['bucket'] = [status_to_bucket(s, r) for s, r in
                      zip(oarr(legs['status_mapped']), pd.to_numeric(legs['role_starter_share'], errors='coerce').to_numpy())]
    legs['p_input'] = legs['p_mid'].astype(float)
    legs['date'] = legs['date'].astype(str)
    legs['gid'] = legs['gid'].astype(str)

    # F3 late-scratch diagnostics (official reports <= 2026-12-16; ESPN raw_ext all Dec dates)
    # Official window coverage per leg: any official edition after decision_ts and <= tip for that date.
    inj_hist = inj_hist.copy()
    inj_hist['game_date'] = pd.to_datetime(inj_hist['game_date']).dt.strftime('%Y-%m-%d')
    inj_hist['report_dt'] = pd.to_datetime(inj_hist['report_utc'], utc=True).dt.tz_convert(None)
    inj_hist['pid_s'] = inj_hist['pid'].astype(str)
    off_dates = set(inj_hist['game_date'].unique())
    # per date edition times
    ed_by_date = inj_hist.groupby('game_date')['report_dt'].apply(lambda s: np.sort(s.unique())).to_dict()
    # official status Out after decision before tip by (date, pid)
    out_windows = {}
    for (date_s, pid), g in inj_hist[inj_hist['status'].astype(str).str.lower() == 'out'].groupby(['game_date', 'pid_s'], sort=False):
        out_windows.setdefault((date_s, pid), list(g['report_dt'].values))
    late_official = np.zeros(len(legs), dtype=int)
    covered_official = np.zeros(len(legs), dtype=int)
    legs_date_arr = oarr(legs['date']); legs_pid_arr = oarr(legs['pid']); legs_player_arr = oarr(legs['player'])
    for i, (date_s, pid, dec, tip) in enumerate(zip(legs_date_arr, legs_pid_arr,
                                                     legs['decision_dt'].values, legs['tip_dt'].values)):
        if date_s not in off_dates:
            continue
        eds = ed_by_date.get(date_s)
        if eds is None:
            continue
        dec64 = np.datetime64(dec); tip64 = np.datetime64(tip)
        win = eds[(eds > dec64) & (eds <= tip64)]
        if len(win) == 0:
            continue
        covered_official[i] = 1
        outs = out_windows.get((date_s, pid))
        if outs is not None:
            outs = np.asarray(outs)
            if ((outs > dec64) & (outs <= tip64)).any() and legs['status_mapped'].iloc[i] != 'Out':
                late_official[i] = 1
    legs['late_scratch_official'] = late_official
    legs['official_late_window_covered'] = covered_official

    # Raw ESPN snapshots (only players listed as injured; absence = not listed)
    raw = inj_raw.copy()
    raw['snap_dt'] = pd.to_datetime(raw['snapshot_ts_utc'], utc=True).dt.tz_convert(None)
    raw['et_date'] = pd.to_datetime(raw['snapshot_ts_utc'], utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    raw['pid_s'] = raw['pid'].astype(str)
    raw['nn_s'] = raw['nn'].astype(str)
    raw_times_by_date = raw.groupby('et_date')['snap_dt'].apply(lambda s: np.sort(s.unique())).to_dict()
    raw_out_by_pid = {}
    raw_out_by_nn = {}
    for (d, pid), g in raw[raw['status'].astype(str).str.lower() == 'out'].groupby(['et_date', 'pid_s'], sort=False):
        raw_out_by_pid.setdefault((d, pid), list(g['snap_dt'].values))
    for (d, nn), g in raw[raw['status'].astype(str).str.lower() == 'out'].groupby(['et_date', 'nn_s'], sort=False):
        raw_out_by_nn.setdefault((d, nn), list(g['snap_dt'].values))
    late_raw = np.zeros(len(legs), dtype=int)
    covered_raw = np.zeros(len(legs), dtype=int)
    for i, (date_s, pid, pname, dec, tip) in enumerate(zip(legs_date_arr, legs_pid_arr, legs_player_arr,
                                                           legs['decision_dt'].values, legs['tip_dt'].values)):
        ts = raw_times_by_date.get(date_s)
        if ts is None:
            continue
        dec64 = np.datetime64(dec); tip64 = np.datetime64(tip)
        win = ts[(ts > dec64) & (ts <= tip64)]
        if len(win) == 0:
            continue
        covered_raw[i] = 1
        pn = norm_name(pname)
        hit = False
        for outs in (raw_out_by_pid.get((date_s, pid)), raw_out_by_nn.get((date_s, pn))):
            if outs is not None:
                o = np.asarray(outs)
                if ((o > dec64) & (o <= tip64)).any():
                    hit = True
        if hit and legs['status_mapped'].iloc[i] != 'Out':
            late_raw[i] = 1
    legs['late_scratch_raw_espn'] = late_raw
    legs['raw_late_window_covered'] = covered_raw
    legs['late_scratch_observed'] = ((late_official == 1) | (late_raw == 1)).astype(int)
    legs = legs.reset_index(drop=True)

    # F3 coverage/exclusion accounting
    f3_total_rows = int(len(f3))
    f3_unk = int((legs['bucket'] == 'status_unknown').sum())
    f3_eval = legs[legs['bucket'] != 'status_unknown'].copy()
    f3_eval = f3_eval[~f3_eval['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    f3_unk_excluded = f3_unk

    # ---------------- Final OOS 2026-27: apply historical pre-tip model (fixed train 23-24+24-25) ----------------
    models_pre = models_by_hz['pre-tip']
    # fill F3 role median if missing using training stats; make_design does that at predict time.
    preds_oos = predict_models(models_pre, f3_eval)
    # primary + variants
    oos_eval = add_boot_metrics(f3_eval, 'y', preds_oos,
                                baseline_names=['market_raw', 'status_blind_logit'],
                                bucket_models=['market_raw', 'status_blind_logit', 'status_cond_logit', 'status_cond_iso'])
    # add mid-based and ask-based market baselines separately
    y_oos = f3_eval['y'].astype(float).values
    p_mid = np.clip(f3_eval['p_mid'].astype(float).values, EPS, 1 - EPS)
    p_ask = np.clip(f3_eval['ask'].astype(float).values, EPS, 1 - EPS)
    oos_out = {
        'coverage': {
            'f3_panel_rows': f3_total_rows,
            'f3_panel_tickers': int(f3['ticker'].nunique()),
            'f3_panel_dates': int(f3['date'].nunique()),
            'f3_panel_et_date_ok_rows': int(f3['et_date_ok'].sum()),
            'f3_panel_et_start_ok_rows': int(f3['et_start_ok'].sum()),
            'side_legs_80_98': int(len(legs)),
            'yes_high_rows': int(yes_mask.sum()), 'no_high_rows': int(no_mask.sum()),
            'status_unknown_rows_excluded': int(f3_unk_excluded),
            'nov2829_rows_excluded': int(legs['date'].str[5:10].isin(['11-28', '11-29']).sum()),
            'eval_n': int(len(f3_eval)),
            'eval_dates': int(f3_eval['date'].nunique()),
            'eval_games': int(f3_eval['gid'].nunique()),
            'date_min': str(f3_eval['date'].min()), 'date_max': str(f3_eval['date'].max()),
            'minutes_to_tip_min': float(f3_eval['minutes_to_tip'].min()),
            'minutes_to_tip_median': float(f3_eval['minutes_to_tip'].median()),
            'minutes_to_tip_max': float(f3_eval['minutes_to_tip'].max()),
            'raw_injury_status_counts_legs': {str(k): int(v) for k, v in f3_eval['raw_status'].value_counts().to_dict().items()},
            'mapped_status_counts_legs': {str(k): int(v) for k, v in f3_eval['status_mapped'].value_counts().to_dict().items()},
            'role_missing_rows': int(f3_eval['role_missing'].sum()),
            'f3_full_coverage_audit': f3_audit,
            'note': 'F3 date/slate_date are ET slate dates verified from game_start_ts; quote_time_log injury_status is '
                    'the quote-time external feed status at decision_ts (~pre-tip). No raw UTC [:10] date slicing used.',
        },
        'eval': clean_eval_res(oos_eval),
        'market_mid_baseline': py(point_metrics(y_oos, p_mid)),
        'market_ask_baseline': py(point_metrics(y_oos, p_ask)),
        'late_scratch_diagnostics': {
            'official_report_window': 'official NBA injury reports available through 2026-12-16',
            'official_late_window_covered_legs': int(f3_eval['official_late_window_covered'].sum()),
            'official_late_scratch_legs': int(f3_eval['late_scratch_official'].sum()),
            'raw_espn_window_covered_legs': int(f3_eval['raw_late_window_covered'].sum()),
            'raw_espn_late_scratch_legs': int(f3_eval['late_scratch_raw_espn'].sum()),
            'observed_late_scratch_legs': int(f3_eval['late_scratch_observed'].sum()),
            'note': 'Post-quote realized diagnostic only; not a quote-time model feature. No time-unknown rows imputed.',
        },
    }

    # F3 EV/Kelly on real asks (buy at real ask; exact taker fee ceil(0.07*C*p*(1-p)*100)/100)
    ask = f3_eval['ask'].astype(float).values
    contracts = 1.0 / ask
    fees = kalshi_taker_fee(contracts, ask)
    profit_pre = contracts * (y_oos - ask)
    capital_pre = contracts * ask  # = 1
    profit_post = profit_pre - fees
    capital_post = capital_pre + fees
    realized_roi_pre = float(np.mean(profit_pre / capital_pre))
    realized_roi_post = float(np.mean(profit_post / capital_post))

    # bootstrap objects for ROI
    boots_ev = {}
    for cl_name, cl in [('game', oarr(f3_eval['gid'])), ('date', oarr(f3_eval['date']))]:
        codes, C, idx = boot_index(cl, B=B_BOOT, seed=SEED + 11)
        boots_ev[cl_name] = {'codes': codes, 'C': C, 'idx': idx}

    def boot_roi_for_mask(mask, profit_vec, cap_vec, cl_name):
        bt = boots_ev[cl_name]
        codes, C, idx = bt['codes'], bt['C'], bt['idx']
        w_p = np.zeros(len(y_oos)); w_p[mask] = profit_vec[mask]
        w_c = np.zeros(len(y_oos)); w_c[mask] = cap_vec[mask]
        sn = cluster_sum(codes, C, w_p)
        sd = cluster_sum(codes, C, w_c)
        return boot_ratio(idx, sn, sd)

    ev_out = {
        'fee_formula': 'ceil(0.07*C*p*(1-p)*100)/100 (Kalshi taker standard)',
        'ask_mid_execution_cost_mean': float(np.mean(ask - p_mid)),
        'ask_mid_execution_cost_median': float(np.median(ask - p_mid)),
        'realized_roi_pre_fee': realized_roi_pre,
        'realized_roi_post_fee': realized_roi_post,
        'models': {},
    }
    # proper cluster CI for realized ROI pre/post-fee (all legs)
    for cl_name in ('game', 'date'):
        b = boot_roi_for_mask(np.ones(len(y_oos), dtype=bool), profit_post, capital_post, cl_name)
        ev_out[f'realized_roi_post_fee_ci95_{cl_name}'] = ci_pct(b)
        ev_out[f'realized_roi_post_fee_p_le0_{cl_name}'] = p_le0(b)
        b = boot_roi_for_mask(np.ones(len(y_oos), dtype=bool), profit_pre, capital_pre, cl_name)
        ev_out[f'realized_roi_pre_fee_ci95_{cl_name}'] = ci_pct(b)

    fee1 = kalshi_taker_fee(np.ones_like(ask), ask)
    for mname, p in list(preds_oos.items()) + [('market_mid', p_mid), ('market_ask', p_ask)]:
        p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
        exp_profit_pre = contracts * (p - ask)
        exp_roi_pre = float(np.mean(exp_profit_pre / capital_pre))
        exp_roi_post = float(np.mean((exp_profit_pre - fees) / capital_post))
        # Kelly per contract with effective cost ask + fee1 (fee on one contract, rounded)
        c_eff = np.clip(ask + fee1, 0, 1 - 1e-9)
        kelly = np.maximum(0.0, (p - c_eff) / (1.0 - c_eff))
        rec = {
            'expected_roi_pre_fee': exp_roi_pre,
            'expected_roi_post_fee': exp_roi_post,
            'kelly_fraction_mean': float(np.mean(kelly)),
            'kelly_fraction_median': float(np.median(kelly)),
            'kelly_fraction_frac_positive': float(np.mean(kelly > 0)),
        }
        # selective strategy: bet legs where model-implied EV post fee > 0 (p > ask + fee1)
        sel = p > (ask + fee1)
        rec['n_selected_ev_positive'] = int(sel.sum())
        rec['frac_selected'] = float(sel.mean())
        if sel.sum() > 0:
            rec['selected_expected_roi_post_fee'] = float(np.mean((exp_profit_pre[sel] - fees[sel]) / capital_post[sel]))
            rec['selected_realized_roi_post_fee'] = float(np.mean(profit_post[sel] / capital_post[sel]))
            rec['selected_hit_rate'] = float(np.mean(y_oos[sel]))
            rec['selected_mean_ask'] = float(np.mean(ask[sel]))
            for cl_name in ('game', 'date'):
                b = boot_roi_for_mask(sel, profit_post, capital_post, cl_name)
                rec[f'selected_realized_roi_post_fee_ci95_{cl_name}'] = ci_pct(b)
                rec[f'selected_realized_roi_post_fee_p_le0_{cl_name}'] = p_le0(b)
        ev_out['models'][mname] = rec
    # realized ROI by bucket (buy all legs in bucket at ask)
    btab_roi = {}
    for b in BUCKET_ORDER:
        mask = oarr(f3_eval['bucket']) == b
        if mask.sum() == 0:
            btab_roi[b] = {'n': 0}
            continue
        rec = {'n': int(mask.sum()),
               'realized_roi_pre_fee': float(np.mean(profit_pre[mask] / capital_pre[mask])),
               'realized_roi_post_fee': float(np.mean(profit_post[mask] / capital_post[mask])),
               'mean_ask': float(np.mean(ask[mask])), 'mean_mid': float(np.mean(p_mid[mask])),
               'hit_rate': float(np.mean(y_oos[mask]))}
        for cl_name in ('game', 'date'):
            boot_roi = boot_roi_for_mask(mask, profit_post, capital_post, cl_name)
            rec[f'realized_roi_post_fee_ci95_{cl_name}'] = ci_pct(boot_roi)
            rec[f'realized_roi_post_fee_p_le0_{cl_name}'] = p_le0(boot_roi)
        btab_roi[b] = rec
    ev_out['realized_roi_post_fee_by_bucket'] = btab_roi

    # RFQ haircut scenario grid (separate; not an empirical single-leg RFQ claim)
    primary_p = np.clip(preds_oos['status_cond_logit'], EPS, 1 - EPS)
    exp_profit_primary = contracts * (primary_p - ask)
    grid = []
    for h in [0.0, 0.01, 0.02, 0.03, 0.05]:
        grid.append({
            'haircut_h_per_dollar_staked': h,
            'expected_roi_post_fee_primary_model': float(np.mean((exp_profit_primary - fees - h * capital_pre) / capital_post)),
            'realized_roi_post_fee_all_legs': float(np.mean((profit_post - h * capital_pre) / capital_post)),
        })
    ev_out['rfq_haircut_sensitivity_primary'] = {
        'model': 'status_cond_logit',
        'note': 'Reported separately as a scenario grid. No certified single-leg empirical RFQ haircut exists in slq086 '
                '(K=2 cell n=1 TOO SHORT, not recommended); observed ask-minus-mid execution cost is reported above. '
                'No maker-priced ROI/EDGE claim is made; maker_fill_simulator not invoked.',
        'grid': grid,
    }
    oos_out['ev_kelly_real_ask'] = py(ev_out)

    # Save OOS prediction files for frozen_evaluator/blind_recompute (primary + variants)
    pred_cols_base = {'date': oarr(f3_eval['date']), 'gid': oarr(f3_eval['gid']),
                      'outcome': y_oos, 'p_market': ask, 'split': 'test'}
    pred_files = []
    for fname, key in [
        ('gh028_oos_preds_status_blind_logit.parquet', 'status_blind_logit'),
        ('gh028_oos_preds_status_cond_logit.parquet', 'status_cond_logit'),
        ('gh028_oos_preds_status_cond_iso.parquet', 'status_cond_iso'),
    ]:
        d = pd.DataFrame(pred_cols_base)
        d['p_model'] = np.clip(preds_oos[key], EPS, 1 - EPS)
        d.to_parquet(os.path.join(OUT, fname), index=False)
        pred_files.append(fname)

    # expanding-refit sensitivity: refit on 2023-24..2025-26 pre-tip, evaluate fixed F3 OOS
    df_exp = hp_primary.copy()
    df_exp['bucket'] = df_exp['bucket_pre-tip']
    df_exp['p_input'] = df_exp['fair'].astype(float)
    df_exp['y'] = df_exp['hit'].astype(float)
    df_exp['role_starter_share'] = df_exp['usage_starter_pf'].astype(float)
    df_exp['role_min_ewm10'] = df_exp['usage_min_ewm10'].astype(float)
    df_exp['date'] = df_exp['date_s']
    df_exp = df_exp[df_exp['season'].isin(['2023-24', '2024-25', '2025-26']) &
                    (~df_exp['bucket'].eq('status_unknown')) & (df_exp['excluded_nov2829'] == 0)].copy()
    models_exp = fit_models(df_exp)
    pred_exp = predict_models(models_exp, f3_eval)
    oos_out['expanding_refit_sensitivity_2026_27'] = py({
        'train_seasons': ['2023-24', '2024-25', '2025-26'],
        'train_n': int(len(df_exp)),
        'status_cond_logit': point_metrics(y_oos, pred_exp['status_cond_logit']),
        'status_cond_iso': point_metrics(y_oos, pred_exp['status_cond_iso']),
        'delta_brier_vs_fixed_cond_logit': float(brier(pred_exp['status_cond_logit'], y_oos) -
                                                 brier(preds_oos['status_cond_logit'], y_oos)),
        'delta_logloss_vs_fixed_cond_logit': float(log_loss(pred_exp['status_cond_logit'], y_oos) -
                                                    log_loss(preds_oos['status_cond_logit'], y_oos)),
        'note': 'Sensitivity only: same pre-tip horizon, refit with 2025-26 added; primary final OOS is zero-refit fixed model trained on 2023-24+2024-25.',
    })
    d = pd.DataFrame(pred_cols_base)
    d['p_model'] = np.clip(pred_exp['status_cond_logit'], EPS, 1 - EPS)
    fn = 'gh028_oos_preds_status_cond_logit_exp.parquet'
    d.to_parquet(os.path.join(OUT, fn), index=False)
    pred_files.append(fn)

    # ---------------- NHL coverage audit (non-estimable status arm) ----------------
    f3n_c = f3n.copy()
    f3n_c['p_mid_side'] = np.where(f3n_c['side'].astype(str).str.lower() == 'yes',
                                   f3n_c['mid_p'].astype(float), 1.0 - f3n_c['mid_p'].astype(float))
    f3n_c['settled'] = f3n_c['result'].notna()
    m98 = (f3n_c['p_mid_side'] >= 0.80) & (f3n_c['p_mid_side'] <= 0.98)
    m98_set = m98 & f3n_c['settled']
    nhl_out = {
        'f3_nhl_rows': int(len(f3n_c)),
        'f3_nhl_tickers': int(f3n_c['ticker'].nunique()) if 'ticker' in f3n_c else None,
        'f3_nhl_et_dates': int(f3n_c['slate_date_et'].nunique()),
        'f3_nhl_settled_rows': int(f3n_c['settled'].sum()),
        'f3_nhl_80_98_by_mid_side_rows': int(m98.sum()),
        'f3_nhl_80_98_by_mid_side_settled_rows': int(m98_set.sum()),
        'f3_nhl_80_98_by_mid_side_settled_dates': int(f3n_c.loc[m98_set, 'slate_date_et'].nunique()),
        'f3_nhl_80_98_by_ask_rows': int(((f3n_c['ask'].astype(float) >= 0.80) & (f3n_c['ask'].astype(float) <= 0.98)).sum()),
        'f3_nhl_quote_time_injury_status_nonnull': int(f3n_c['injury_status'].notna().sum()) if 'injury_status' in f3n_c.columns else 0,
        'status_unknown_excluded_rows_80_98_mid': int(m98.sum()),
        'status_unknown_excluded_settled_rows_80_98_mid': int(m98_set.sum()),
        'historical_nhl_real_vig_80_98': nhl_hist,
        'f3_nhl_coverage_json_global_gate': bool(nhl_cov.get('global_f3_gate')),
        'f3_nhl_coverage_summary': {k: nhl_cov.get(k) for k in ['global_dec', 'nhl_kxnhlpts', 'global_f3_gate']},
        'non_estimable_reason': 'No time-stamped NHL injury/lineup snapshots exist for 2023-24..2025-26 (historical NHL 80-98% '
                                'book_contract legs have no status feed), and Dec-2026 F3 KXNHLPTS quote_time_log injury_status is null '
                                'for all rows. All NHL status-conditioned rows are status_unknown and excluded rather than imputed; '
                                'NHL status-conditioned arm is INCONCLUSIVE/non-estimable.',
        'status_blind_descriptive_only': {
            'n_settled_80_98_mid': int(m98_set.sum()),
            'hit_rate': float(f3n_c.loc[m98_set, 'hit'].astype(float).mean()) if m98_set.sum() else None,
            'mean_mid_side': float(f3n_c.loc[m98_set, 'p_mid_side'].mean()) if m98_set.sum() else None,
            'mean_ask': float(f3n_c.loc[m98_set, 'ask'].astype(float).mean()) if m98_set.sum() else None,
            'miss_rate': float(1 - f3n_c.loc[m98_set, 'hit'].astype(float).mean()) if m98_set.sum() else None,
            'note': 'Descriptive market calibration only on settled rows (unsettled rows have hit=0 placeholder and are excluded); '
                    'not a status-conditioned result and no ROI/EDGE claim.',
        },
    }
    results['nhl_coverage_audit'] = py(nhl_out)
    results['f3_nba_oos_2026_27'] = oos_out

    # ---------------- Guardrails / manifest ----------------
    results['guardrails'] = {
        'read_only_inputs': True,
        'translated_main_fair_used_for_calibration_only': True,
        'synthetic_ask_roi_banned_satisfied': True,
        'synthetic_dnp_translated_stratum_excluded_from_fit_and_roi': True,
        'real_vig_roi_claimed_hist': False,
        'historical_real_vig_consensus_main_n': int((hp_primary['price_source'] == 'consensus_main').sum()),
        'historical_real_vig_note': 'consensus_main n=18 < 50 -> historical real-vig EV/ROI non-estimable; not claimed.',
        'real_kalshi_ask_oos_used': True,
        'et_slate_date_used': True,
        'raw_utc_date_slice_used': False,
        'nov2829_excluded': True,
        'untimed_status_unknown_excluded_not_imputed': True,
        'status_unknown_excluded_rows_hist_by_horizon': {k: int(v) for k, v in unknown_counts.items()},
        'status_unknown_excluded_rows_f3_eval': int(f3_unk_excluded),
        'maker_roi_claimed': False,
        'maker_fill_simulator_invoked': False,
        'maker_fill_simulator_reason': 'No maker-priced ROI or EDGE claim is made; all OOS pricing uses real Kalshi taker asks '
                                       'with exact taker fees. RFQ haircut reported separately as scenario grid.',
        'taker_fee_formula': 'ceil(0.07*C*p*(1-p)*100)/100',
        'cluster_bootstrap': 'B=%d; clusters by game (gid) and ET slate date separately' % B_BOOT,
        'multiplicity': 'Benjamini-Hochberg and Holm across status buckets',
        'walk_forward': 'fit 2023-24+2024-25; validate 2025-26; final OOS 2026-27 zero-refit (expanding refit sensitivity only)',
        'f3_coverage_gate': f3_audit,
        'primary_variant': 'status_cond_logit (pre-tip horizon, fixed train 2023-24+2024-25)',
        'disk_hygiene': 'OOS prediction parquet files written only for frozen_evaluator/blind_recompute and scheduled for deletion after checks; '
                        'only compact eval JSON/md/scripts retained. No raw training prediction dumps written.',
    }
    results['outputs'] = {'prediction_files_for_eval': pred_files,
                          'compact_results_json': 'gh028_agent37_results.json'}

    out_path = os.path.join(OUT, 'gh028_agent37_results.json')
    with open(out_path, 'w') as f:
        json.dump(py(results), f, indent=1, allow_nan=False)
    print('WROTE', out_path, 'bytes', os.path.getsize(out_path), flush=True)

    # concise printed summary
    print('HIST VAL 2025-26 pre-tip models:')
    for m, v in results['historical_validation']['horizons']['pre-tip']['models'].items():
        print(' ', m, 'brier', round(v['brier'], 6), 'll', round(v['log_loss'], 6),
              'ci95_game', [round(x, 6) if x is not None else None for x in v['brier_ci95_game']])
    print('OOS F3 NBA n=', len(f3_eval), 'dates=', f3_eval['date'].nunique(), 'games=', f3_eval['gid'].nunique())
    for m, v in results['f3_nba_oos_2026_27']['eval']['models'].items():
        print(' ', m, 'brier', round(v['brier'], 6), 'll', round(v['log_loss'], 6),
              'ci95_game', [round(x, 6) if x is not None else None for x in v['brier_ci95_game']])
    ev = results['f3_nba_oos_2026_27']['ev_kelly_real_ask']
    print('EV realized roi post fee', round(ev['realized_roi_post_fee'], 6),
          'ci_game', ev.get('realized_roi_post_fee_ci95_game'))
    print('EV primary expected roi post fee', round(ev['models']['status_cond_logit']['expected_roi_post_fee'], 6),
          'selected n', ev['models']['status_cond_logit'].get('n_selected_ev_positive'))
    print('NHL status_unknown excluded rows 80-98 mid:', nhl_out['status_unknown_excluded_rows_80_98_mid'])


if __name__ == '__main__':
    main()
