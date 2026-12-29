#!/usr/bin/env python3
"""
FBQ-333 Cross-Sport Same-Date Residual Correlation Audit (NBA x NHL x NFL)
and Multi-Sport Portfolio Variance / Small-Bankroll Ruin Reduction ($10-$100).

Read-only inputs:
  research/freebuff_runs/fs_parlay_legs.parquet
  research/freebuff_runs/fs_parlay_forward_legs.parquet
  data/real_kalshi_combos.jsonl (read-only; referenced legs files read-only)

No SQLite, no bets, no APIs, no secrets. All outputs in research/freebuff_runs/.
"""
import json
import math
import os
import hashlib
from collections import Counter

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
RUNS = ROOT
DATA = os.path.abspath(os.path.join(ROOT, '..', '..', 'data'))

SEED = 3332026
B = 1000
SPORTS = ['NBA', 'NHL', 'NFL']
SP = {s: i for i, s in enumerate(SPORTS)}
CROSS_PAIRS = [('NBA', 'NHL'), ('NBA', 'NFL'), ('NHL', 'NFL')]
H_PRIMARY = 0.7705
H_GRID = [0.60, 0.70, 0.7705, 0.85]
F_DAILY = 0.25
B0_GRID = [10.0, 25.0, 50.0, 100.0]
EXCLUDED_MMDD = ['11-28', '11-29']
N_BUNDLES_PER_DATE = 30

OUT_JSON = os.path.join(RUNS, 'fbq333_cross_sport_slate_correlation_portfolio_variance.json')
OUT_MD = os.path.join(RUNS, 'fbq333_cross_sport_slate_correlation_portfolio_variance.md')


def fee_taker(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def fee_maker(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0) / 100.0


def hash_seed(*parts):
    h = hashlib.sha256('|'.join(map(str, parts)).encode()).digest()
    return int.from_bytes(h[:4], 'little')


def r2(x):
    if x is None:
        return None
    try:
        x = float(x)
    except Exception:
        return None
    if not np.isfinite(x):
        return None
    return x


def json_clean(o):
    if isinstance(o, dict):
        return {str(k): json_clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [json_clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return v if np.isfinite(v) else None
    if isinstance(o, float):
        return o if np.isfinite(o) else None
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


# ---------------------------------------------------------------------------
# Load and clean legs (dedupe mirrored YES/NO rows)
# ---------------------------------------------------------------------------
def load_legs():
    cols = ['leg_id', 'sport', 'season', 'raw_season', 'date', 'gid', 'entity',
            'player_key', 'market', 'side', 'line', 'ask', 'fair', 'hit',
            'price_source']
    df = pd.read_parquet(os.path.join(RUNS, 'fs_parlay_legs.parquet'), columns=cols)
    n_raw = len(df)
    df = df[df.sport.isin(SPORTS)].copy()
    n_three = len(df)
    md = df['date'].astype(str).str.slice(5, 10)
    n_excl = int(md.isin(EXCLUDED_MMDD).sum())
    df = df[~md.isin(EXCLUDED_MMDD)].copy()
    # audit mirror duplication
    mirror = {}
    for s in SPORTS:
        x = df[df.sport == s]
        key = ['gid', 'player_key', 'market', 'line']
        p = x.groupby(key + ['side']).size().unstack(fill_value=0)
        y = p.get('YES', pd.Series(0, index=p.index))
        n = p.get('NO', pd.Series(0, index=p.index))
        mirror[s] = {
            'rows': int(len(x)),
            'distinct_keys': int(len(p)),
            'both_sides_keys': int(((y > 0) & (n > 0)).sum()),
            'yes_only_keys': int(((y > 0) & (n == 0)).sum()),
            'no_only_keys': int(((y == 0) & (n > 0)).sum()),
        }
    # Keep one side per (gid, player_key, market, line): prefer YES if both exist.
    df['_pref'] = (df['side'] != 'YES').astype(int)
    df = df.sort_values(['gid', 'player_key', 'market', 'line', '_pref'])
    df = df.drop_duplicates(['gid', 'player_key', 'market', 'line'], keep='first').copy()
    n_dedup = len(df)
    df['e'] = (df['hit'] - df['fair']).astype(float)
    df['date'] = df['date'].astype(str)
    audit = {
        'rows_raw': int(n_raw),
        'rows_three_sports': int(n_three),
        'rows_excluded_nov28_29': n_excl,
        'rows_deduped_one_side': int(n_dedup),
        'rows_deduped_by_sport': {s: int((df.sport == s).sum()) for s in SPORTS},
        'mirror_audit_before_dedupe': mirror,
        'dedupe_rule': "one row per (gid, player_key, market, line); prefer side=YES when a mirrored YES/NO pair exists",
        'dedupe_note': ("NHL and NFL contain exact YES/NO mirrors with complementary fair and hit; "
                        "pooling both sides forces per-date residual sums to zero and biases "
                        "same-date correlation toward 0. Dedupe removes this artifact."),
    }
    return df, audit


def load_forward():
    cols = ['sport', 'season', 'raw_season', 'date', 'gid', 'entity',
            'player_key', 'market', 'side', 'line', 'ask', 'fair', 'hit',
            'price_source']
    df = pd.read_parquet(os.path.join(RUNS, 'fs_parlay_forward_legs.parquet'), columns=cols)
    df = df[df.sport.isin(SPORTS) & (df.season == '2026-27-Dec')].copy()
    df['date'] = df['date'].astype(str)
    df['_pref'] = (df['side'] != 'YES').astype(int)
    df = df.sort_values(['gid', 'player_key', 'market', 'line', '_pref'])
    df = df.drop_duplicates(['gid', 'player_key', 'market', 'line'], keep='first').copy()
    df = df.dropna(subset=['fair', 'ask', 'hit']).copy()
    df['e'] = (df['hit'] - df['fair']).astype(float)
    return df


# ---------------------------------------------------------------------------
# Part 1: same-date residual correlation with date- and gid-cluster bootstrap
# ---------------------------------------------------------------------------
def build_corr_struct(df):
    """Per-date and per-gid sufficient statistics for the 3 sports."""
    dates = np.array(sorted(df['date'].unique()))
    dmap = {d: i for i, d in enumerate(dates)}
    D = len(dates)

    def per_date(sport):
        x = df[df.sport == sport]
        if len(x) == 0:
            z = np.zeros(D)
            return z, z, z, z, z
        di = x['date'].map(dmap).values
        e = x['e'].values
        n = np.bincount(di, minlength=D).astype(float)
        S = np.bincount(di, weights=e, minlength=D)
        Q = np.bincount(di, weights=e * e, minlength=D)
        # same-gid pair sums: sum_g (Sg^2 - Qg) and sum_g ng(ng-1)
        g = x.groupby(['gid', 'date'], sort=False).agg(e=('e', 'sum'), q=('e', lambda v: float((v * v).sum())), n=('e', 'size')).reset_index()
        gd = g['date'].map(dmap).values
        cgp = np.bincount(gd, weights=g['e'].values ** 2 - g['q'].values, minlength=D)
        cgd = np.bincount(gd, weights=g['n'].values * (g['n'].values - 1), minlength=D)
        return n, S, Q, cgp, cgd

    dd = {}
    for s in SPORTS:
        dd[s] = per_date(s)

    # per-gid structures for gid bootstrap
    gg = {}
    for s in SPORTS:
        x = df[df.sport == s]
        if len(x) == 0:
            gg[s] = None
            continue
        g = x.groupby('gid', sort=False).agg(
            date=('date', 'first'),
            n=('e', 'size'),
            S=('e', 'sum'),
            Q=('e', lambda v: float((v * v).sum())),
        ).reset_index()
        gg[s] = {
            'n': g['n'].values.astype(float),
            'S': g['S'].values.astype(float),
            'Q': g['Q'].values.astype(float),
            'di': g['date'].map(dmap).values.astype(int),
            'cgp': g['S'].values ** 2 - g['Q'].values,
            'cgd': g['n'].values * (g['n'].values - 1),
        }
    return {'dates': dates, 'dmap': dmap, 'D': D, 'dd': dd, 'gg': gg}


def _rho_from_date_arrays(N, S, Q, CGP, CGD, s):
    """N,S,Q,CGP,CGD: dict sport -> array (D,) or (D,B). Return dict of rho arrays."""
    out = {}
    var = {}
    for sp in SPORTS:
        n, Sd, q, cgp, cgd = N[sp], S[sp], Q[sp], CGP[sp], CGD[sp]
        tot = np.sum(q, axis=0)
        ntot = np.sum(n, axis=0)
        var[sp] = np.where(ntot > 0, tot / np.maximum(ntot, 1e-12), np.nan)
        num = np.sum(Sd ** 2 - q, axis=0)
        den = np.sum(n * (n - 1), axis=0)
        out[sp] = np.where(den > 0, (num / np.maximum(den, 1e-12)) / np.maximum(var[sp], 1e-12), np.nan)
    for a, b in CROSS_PAIRS:
        num = np.sum(S[a] * S[b], axis=0)
        den = np.sum(N[a] * N[b], axis=0)
        cov = np.where(den > 0, num / np.maximum(den, 1e-12), np.nan)
        out[a + '-' + b] = cov / np.sqrt(np.maximum(var[a] * var[b], 1e-24))
    return out


def corr_with_bootstrap(df, B_=B, seed=SEED):
    st = build_corr_struct(df)
    D = st['D']
    N = {s: st['dd'][s][0] for s in SPORTS}
    S = {s: st['dd'][s][1] for s in SPORTS}
    Q = {s: st['dd'][s][2] for s in SPORTS}
    CGP = {s: st['dd'][s][3] for s in SPORTS}
    CGD = {s: st['dd'][s][4] for s in SPORTS}
    point = {k: float(v) for k, v in _rho_from_date_arrays(N, S, Q, CGP, CGD, None).items()}

    keys = list(point.keys())
    rng = np.random.default_rng(seed)

    # ---- date-cluster bootstrap ----
    idx = rng.integers(0, D, size=(B_, D))
    W = np.zeros((B_, D))
    np.add.at(W, (np.repeat(np.arange(B_), D), idx.ravel()), 1.0)
    Ns = {s: N[s][None, :] * W for s in SPORTS}
    Ss = {s: S[s][None, :] * W for s in SPORTS}
    Qs = {s: Q[s][None, :] * W for s in SPORTS}
    CGPs = {s: CGP[s][None, :] * W for s in SPORTS}
    CGDs = {s: CGD[s][None, :] * W for s in SPORTS}
    date_boot = _rho_from_date_arrays(Ns, Ss, Qs, CGPs, CGDs, None)

    # ---- gid-cluster bootstrap ----
    gids = sorted(df['gid'].astype(str).unique())
    G = len(gids)
    gmap = {g: i for i, g in enumerate(gids)}
    rng2 = np.random.default_rng(seed + 17)
    gidx = rng2.integers(0, G, size=(B_, G))
    Wg = np.zeros((B_, G))
    np.add.at(Wg, (np.repeat(np.arange(B_), G), gidx.ravel()), 1.0)

    Ng = {s: np.zeros((D, B_)) for s in SPORTS}
    Sg = {s: np.zeros((D, B_)) for s in SPORTS}
    Qg = {s: np.zeros((D, B_)) for s in SPORTS}
    CGPg = {s: np.zeros(B_) for s in SPORTS}
    CGDg = {s: np.zeros(B_) for s in SPORTS}
    chunk = 50
    for s in SPORTS:
        gs = st['gg'][s]
        if gs is None:
            continue
        gid_list = df[df.sport == s]['gid'].astype(str).unique()
        # align gid structure to global gid indices
        # rebuild per-gid mapping from df subset
        x = df[df.sport == s]
        gdf = x.groupby('gid', sort=False).agg(
            date=('date', 'first'), n=('e', 'size'), S=('e', 'sum'),
            Q=('e', lambda v: float((v * v).sum()))).reset_index()
        gi = gdf['gid'].astype(str).map(gmap).values.astype(int)
        di = gdf['date'].map(st['dmap']).values.astype(int)
        n_g = gdf['n'].values.astype(float)
        S_g = gdf['S'].values.astype(float)
        Q_g = gdf['Q'].values.astype(float)
        cgp_g = S_g ** 2 - Q_g
        cgd_g = n_g * (n_g - 1)
        # indicator sparse: for each gid global col, maps to one date
        for c0 in range(0, B_, chunk):
            c1 = min(B_, c0 + chunk)
            wc_full = Wg[c0:c1]  # (c, G)
            wc = wc_full[:, gi]  # (c, n_local_gids)
            # date aggregates
            # use bincount-like add via loop over local gids? vectorized with zeros + add
            Nloc = wc * n_g[None, :]
            Sloc = wc * S_g[None, :]
            Qloc = wc * Q_g[None, :]
            # add to date rows
            for d in range(D):
                m = di == d
                if m.any():
                    Ng[s][d, c0:c1] = Nloc[:, m].sum(axis=1)
                    Sg[s][d, c0:c1] = Sloc[:, m].sum(axis=1)
                    Qg[s][d, c0:c1] = Qloc[:, m].sum(axis=1)
            w2 = wc * (wc - 1.0)
            CGPg[s][c0:c1] = (w2 * (S_g[None, :] ** 2)).sum(axis=1) + (wc * cgp_g[None, :]).sum(axis=1)
            CGDg[s][c0:c1] = (w2 * (n_g[None, :] ** 2)).sum(axis=1) + (wc * cgd_g[None, :]).sum(axis=1)
    gid_boot = _rho_from_date_arrays(Ng, Sg, Qg, CGPg, CGDg, None)

    out = {}
    for k in keys:
        dv = np.asarray(date_boot[k], float).ravel()
        gv = np.asarray(gid_boot[k], float).ravel()
        out[k] = {
            'point': point[k],
            'date_ci95': [float(np.nanpercentile(dv, 2.5)), float(np.nanpercentile(dv, 97.5))],
            'gid_ci95': [float(np.nanpercentile(gv, 2.5)), float(np.nanpercentile(gv, 97.5))],
            'date_boot': dv,
            'gid_boot': gv,
        }
    return out, st


def add_corr_diffs(res, prefix, tests):
    """Add mean_within - mean_cross and pairwise diffs; register tests."""
    w = [res[s]['point'] for s in SPORTS]
    c = [res[a + '-' + b]['point'] for a, b in CROSS_PAIRS]
    mw, mc = float(np.mean(w)), float(np.mean(c))
    diff = mw - mc
    dv = (np.mean([res[s]['date_boot'] for s in SPORTS], axis=0)
          - np.mean([res[a + '-' + b]['date_boot'] for a, b in CROSS_PAIRS], axis=0))
    gv = (np.mean([res[s]['gid_boot'] for s in SPORTS], axis=0)
          - np.mean([res[a + '-' + b]['gid_boot'] for a, b in CROSS_PAIRS], axis=0))
    entry = {
        'point': diff,
        'date_ci95': [float(np.nanpercentile(dv, 2.5)), float(np.nanpercentile(dv, 97.5))],
        'gid_ci95': [float(np.nanpercentile(gv, 2.5)), float(np.nanpercentile(gv, 97.5))],
    }
    p_date = bootstrap_p_two_sided(dv)
    p_gid = bootstrap_p_two_sided(gv)
    entry['p_date'] = p_date
    entry['p_gid'] = p_gid
    res['mean_within_minus_mean_cross'] = entry
    tests.append({'id': f'{prefix}|mean_within_minus_mean_cross|date', 'p': p_date})
    tests.append({'id': f'{prefix}|mean_within_minus_mean_cross|gid', 'p': p_gid})
    # each cross vs its two component within
    for a, b in CROSS_PAIRS:
        ck = a + '-' + b
        cw = 0.5 * (res[a]['point'] + res[b]['point']) - res[ck]['point']
        dv2 = 0.5 * (res[a]['date_boot'] + res[b]['date_boot']) - res[ck]['date_boot']
        gv2 = 0.5 * (res[a]['gid_boot'] + res[b]['gid_boot']) - res[ck]['gid_boot']
        e2 = {
            'point': float(cw),
            'date_ci95': [float(np.nanpercentile(dv2, 2.5)), float(np.nanpercentile(dv2, 97.5))],
            'gid_ci95': [float(np.nanpercentile(gv2, 2.5)), float(np.nanpercentile(gv2, 97.5))],
        }
        pd_ = bootstrap_p_two_sided(dv2)
        pg_ = bootstrap_p_two_sided(gv2)
        e2['p_date'] = pd_
        e2['p_gid'] = pg_
        res[f'{a}|{b}|within_mean_minus_cross'] = e2
        tests.append({'id': f'{prefix}|{a}-{b}_within_minus_cross|date', 'p': pd_})
        tests.append({'id': f'{prefix}|{a}-{b}_within_minus_cross|gid', 'p': pg_})
    return res


def bootstrap_p_two_sided(v):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    if len(v) == 0:
        return 1.0
    lo = float(np.mean(v <= 0))
    hi = float(np.mean(v >= 0))
    return float(np.clip(2.0 * min(lo, hi), 1.0 / len(v), 1.0))


def strip_boot(res):
    return {k: {kk: vv for kk, vv in v.items() if kk not in ('date_boot', 'gid_boot')}
            for k, v in res.items()}


# ---------------------------------------------------------------------------
# Part 2: bundle construction and calibration
# ---------------------------------------------------------------------------
def sample_bundles(df, season, rng_seed, n_per_date=N_BUNDLES_PER_DATE):
    """Sample same-date bundles of several type. Returns DataFrame with bundle stats."""
    x = df[df.season == season]
    if len(x) == 0:
        return pd.DataFrame()
    dates = sorted(x['date'].unique())
    rows = []
    for date in dates:
        xd = x[x['date'] == date]
        by_s = {}
        for s in SPORTS:
            xs = xd[xd.sport == s]
            if len(xs) == 0:
                continue
            by_s[s] = {
                'fair': xs['fair'].values.astype(float),
                'ask': xs['ask'].values.astype(float),
                'hit': xs['hit'].values.astype(float),
                'gid': xs['gid'].astype(str).values,
            }
        rng = np.random.default_rng(hash_seed(rng_seed, date))

        def pick_one(s):
            d = by_s[s]
            i = int(rng.integers(0, len(d['fair'])))
            return d['fair'][i], d['ask'][i], d['hit'][i], d['gid'][i]

        def emit(typ, legs):
            pf = 1.0
            pa = 1.0
            hit = 1.0
            for lg in legs:
                pf *= lg[0]
                pa *= lg[1]
                hit *= lg[2]
            if not (np.isfinite(pf) and np.isfinite(pa) and np.isfinite(hit)) or pf <= 0 or pa <= 0:
                return
            for H in H_GRID:
                price = float(np.clip(pa / H, 0.001, 0.999))
                ct = price + float(fee_taker(price))
                cm = price + float(fee_maker(price))
                rows.append({
                    'date': date, 'type': typ, 'sport': legs[0][4] if len(legs[0]) > 4 else '',
                    'n_legs': len(legs), 'prod_fair': pf, 'prod_ask': pa, 'hit': hit,
                    'resid': hit - pf, 'H': H,
                    'cost_taker': ct, 'cost_maker': cm,
                    'roi_taker': (hit - ct) / ct,
                    'roi_maker': (hit - cm) / cm,
                })

        # helper: sample legs from distinct gids for same-sport bundles
        def sample_same(s, k):
            d = by_s.get(s)
            if d is None:
                return None
            N = len(d['fair'])
            if N < k:
                return None
            gids = d['gid']
            if len(np.unique(gids)) < k:
                return None
            for _ in range(8):
                idxs = rng.choice(N, size=k, replace=False)
                if len(set(gids[idxs])) == k:
                    return [(d['fair'][j], d['ask'][j], d['hit'][j], gids[j], s) for j in idxs]
            return None

        for k in (2, 3):
            for s in SPORTS:
                if s not in by_s:
                    continue
                for _ in range(n_per_date):
                    lg = sample_same(s, k)
                    if lg is not None:
                        emit(f'same_K{k}_{s}', lg)
        for a, b in CROSS_PAIRS:
            if a in by_s and b in by_s:
                for _ in range(n_per_date):
                    la = pick_one(a)
                    lb = pick_one(b)
                    emit(f'cross_K2_{a}_{b}', [(la[0], la[1], la[2], la[3], a), (lb[0], lb[1], lb[2], lb[3], b)])
        if all(s in by_s for s in SPORTS):
            for _ in range(n_per_date):
                ls = [pick_one(s) for s in SPORTS]
                emit('cross_K3_all3', [(l[0], l[1], l[2], l[3], s) for l, s in zip(ls, SPORTS)])
        # cross 2+1
        for a, b in [('NBA', 'NHL'), ('NBA', 'NFL'), ('NHL', 'NBA'), ('NFL', 'NBA'), ('NHL', 'NFL'), ('NFL', 'NHL')]:
            if a in by_s and b in by_s:
                for _ in range(n_per_date):
                    lg = sample_same(a, 2)
                    if lg is None:
                        continue
                    lb = pick_one(b)
                    emit(f'cross_K3_{a}2_{b}', lg + [(lb[0], lb[1], lb[2], lb[3], b)])
    return pd.DataFrame(rows)


def bundle_metrics_by_date(bdf, H=H_PRIMARY):
    """Per-date mean metrics for one bundle type."""
    x = bdf[np.isclose(bdf.H, H)] if 'H' in bdf.columns else bdf
    if len(x) == 0:
        return pd.DataFrame()
    g = x.groupby('date').agg(
        n=('hit', 'size'),
        mean_prod_fair=('prod_fair', 'mean'),
        mean_hit=('hit', 'mean'),
        mean_resid=('resid', 'mean'),
        mean_resid_sq=('resid', lambda v: float(np.mean(v * v))),
        mean_roi_taker=('roi_taker', 'mean'),
        mean_roi_maker=('roi_maker', 'mean'),
        var_resid=('resid', lambda v: float(np.var(v))),
        var_hit=('hit', lambda v: float(np.var(v))),
        q95_abs_resid=('resid', lambda v: float(np.percentile(np.abs(v), 95))),
    ).reset_index()
    g['pred_var'] = g['mean_prod_fair'] * (1.0 - g['mean_prod_fair'])
    g['excess_var'] = g['var_hit'] - g['pred_var']
    return g


def compare_types_date_clustered(da, db, metric, B_=B, seed=SEED):
    """Paired date bootstrap of mean(da[metric]) - mean(db[metric]) on common dates."""
    if len(da) == 0 or len(db) == 0:
        return {'point': None, 'ci95': [None, None], 'p': 1.0, 'n_dates': 0}
    m = pd.merge(da[['date', metric]], db[['date', metric]], on='date', suffixes=('_a', '_b')).dropna()
    if len(m) == 0:
        return {'point': None, 'ci95': [None, None], 'p': 1.0, 'n_dates': 0}
    dv = (m[metric + '_a'] - m[metric + '_b']).values.astype(float)
    D = len(dv)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, D, size=(B_, D))
    bm = dv[idx].mean(axis=1)
    pt = float(dv.mean())
    ci = [float(np.percentile(bm, 2.5)), float(np.percentile(bm, 97.5))]
    p = bootstrap_p_two_sided(bm)
    return {'point': pt, 'ci95': ci, 'p': p, 'n_dates': int(D)}


# ---------------------------------------------------------------------------
# Kalshi RFQ H audit
# ---------------------------------------------------------------------------
def classify_sport(lg):
    s = str(lg.get('sport') or '').strip().lower()
    if s in ('nba', 'nhl', 'nfl'):
        return s.upper()
    txt = ' '.join(str(lg.get(k, '') or '') for k in ('ticker', 'event', 'series', 'kalshi_ticker', 'event_ticker')).upper()
    for tag in ('NBA', 'NHL', 'NFL'):
        if 'KX' + tag in txt or tag in txt:
            return tag
    return None


def kalshi_haircut_audit():
    path = os.path.join(DATA, 'real_kalshi_combos.jsonl')
    if not os.path.exists(path):
        return {'available': False}
    recs = []
    n_lines = 0
    with open(path, 'r', encoding='utf-8') as fh:
        for line in fh:
            n_lines += 1
            try:
                o = json.loads(line)
            except Exception:
                continue
            price = o.get('yes_price')
            if price is None and o.get('cost') is not None and o.get('contracts'):
                try:
                    price = float(o['cost']) / float(o['contracts'])
                except Exception:
                    price = None
            if price is None or price <= 0:
                continue
            lf = o.get('legs_file')
            if not lf:
                continue
            p = lf if lf.startswith('/') else os.path.join(os.path.dirname(DATA), lf)
            if not os.path.exists(p):
                continue
            try:
                lj = json.load(open(p, 'r', encoding='utf-8'))
            except Exception:
                continue
            legs = lj.get('legs') if isinstance(lj, dict) else lj
            if not isinstance(legs, list) or len(legs) < 2:
                continue
            asks = []
            sports = []
            ok = True
            for lg in legs:
                if not isinstance(lg, dict):
                    ok = False
                    break
                a = None
                for k in ('market_ask', 'ask', 'ask_at_build', 'side_ask', 'price', 'yes_ask', 'ask_now'):
                    if lg.get(k) is not None:
                        try:
                            av = float(lg[k])
                        except Exception:
                            continue
                        if av > 1.0:
                            av /= 100.0
                        if 0 < av <= 1.0:
                            a = av
                            break
                if a is None:
                    ok = False
                    break
                asks.append(a)
                sp = classify_sport(lg)
                if sp:
                    sports.append(sp)
            if not ok:
                continue
            prod = float(np.prod(asks))
            if prod <= 0:
                continue
            uniq_sp = sorted(set(sports))
            cross = len(uniq_sp) >= 2
            recs.append({
                'mode': o.get('mode'), 'n_legs': len(legs),
                'price': float(price), 'prod_ask': prod, 'H': prod / float(price),
                'sport_known': len(sports) == len(legs),
                'sports': uniq_sp, 'cross_sport': bool(cross),
                'placed_at': o.get('placed_at') or o.get('graded_at'),
            })
    # dedupe
    seen = set()
    uniq = []
    for r in recs:
        key = (r['mode'], round(r['price'], 8), round(r['prod_ask'], 12), r['n_legs'])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(r)
    recs = uniq

    def stats(g):
        if not g:
            return {'n': 0}
        H = np.array([r['H'] for r in g], float)
        return {
            'n': int(len(g)),
            'n_legs_median': float(np.median([r['n_legs'] for r in g])),
            'H_median': float(np.median(H)),
            'H_mean': float(np.mean(H)),
            'H_q25': float(np.percentile(H, 25)),
            'H_q75': float(np.percentile(H, 75)),
        }

    cross = [r for r in recs if r['cross_sport'] and r['sport_known']]
    single = [r for r in recs if (not r['cross_sport']) and r['sport_known']]
    k23 = [r for r in recs if r['n_legs'] in (2, 3)]
    k23_cross = [r for r in k23 if r['cross_sport'] and r['sport_known']]
    k23_single = [r for r in k23 if (not r['cross_sport']) and r['sport_known']]

    # bootstrap cross - single H median difference (cluster by placed date if available)
    diff = {'point': None, 'ci95': [None, None], 'p': 1.0, 'n_cross': len(cross), 'n_single': len(single)}
    if cross and single:
        hc = np.array([r['H'] for r in cross], float)
        hs = np.array([r['H'] for r in single], float)
        rng = np.random.default_rng(SEED + 91)
        bc = hc[rng.integers(0, len(hc), size=(B, len(hc)))].mean(axis=1)
        bs = hs[rng.integers(0, len(hs), size=(B, len(hs)))].mean(axis=1)
        bd = bc - bs
        pt = float(hc.mean() - hs.mean())
        diff = {
            'point': pt,
            'ci95': [float(np.percentile(bd, 2.5)), float(np.percentile(bd, 97.5))],
            'p': bootstrap_p_two_sided(bd),
            'n_cross': int(len(cross)), 'n_single': int(len(single)),
            'metric': 'mean_H_cross_minus_single',
        }
    def leg_bins_stats(g):
        out = []
        for lo, hi in [(2, 3), (4, 9), (10, 19), (20, 29), (30, 10 ** 6)]:
            sub = [r for r in g if lo <= r['n_legs'] <= hi]
            if sub:
                st = stats(sub)
                st['leg_bin'] = f'{lo}-{hi if hi < 10 ** 6 else "+"}'
                out.append(st)
        return out

    return {
        'available': True,
        'source': 'data/real_kalshi_combos.jsonl (read-only) + referenced legs files',
        'n_jsonl_lines': int(n_lines),
        'n_usable_combo_records': int(len(recs)),
        'haircut_definition': 'H = product(side leg ask prices) / combo fill price; HIGHER H = combo fill cheaper than product of leg asks (better for buyer); LOWER H = buyer pays more than product of leg asks (worse)',
        'cross_sport_empirical': stats(cross),
        'single_sport_empirical': stats(single),
        'cross_minus_single_mean_H': diff,
        'leg_count_2_3_all': stats(k23),
        'leg_count_2_3_cross': stats(k23_cross),
        'leg_count_2_3_single': stats(k23_single),
        'leg_bins': {'cross_sport': leg_bins_stats(cross), 'single_sport': leg_bins_stats(single)},
        'note': ('Only combo fills with referenced legs files are usable. K=2/K=3 real fills are '
                 'extremely sparse; the cross-vs-single H comparison is across all available leg counts '
                 'and is descriptive. With H = prod_ask / fill_price, a HIGHER H means the combo fill '
                 'is CHEAPER than the product of leg asks (better for buyer); H>1 better than H<1.'),
    }


# ---------------------------------------------------------------------------
# Part 3: exact $1-integer-contract small-bankroll portfolio simulation
# ---------------------------------------------------------------------------
def ticket_from_bundles(bdf, typ, H=H_PRIMARY):
    """Per date pick the least-markup bundle of a type -> ticket cost & hit."""
    x = bdf[(bdf['type'] == typ) & np.isclose(bdf['H'], H)]
    if len(x) == 0:
        return {}
    x = x.copy()
    x['markup'] = x['cost_taker'] / x['prod_fair']
    x = x.sort_values(['date', 'markup'])
    x = x.drop_duplicates('date', keep='first')
    return {r['date']: (float(r['cost_taker']), float(r['hit']), float(r['prod_fair']))
            for _, r in x.iterrows()}


def build_portfolio_tickets(bdf, dates):
    """Build per-date ticket arrays for strategies on given paired dates."""
    # single-sport K=2 ticket
    single = {
        'single_NBA': ticket_from_bundles(bdf, 'same_K2_NBA'),
        'single_NHL': ticket_from_bundles(bdf, 'same_K2_NHL'),
        'single_NFL': ticket_from_bundles(bdf, 'same_K2_NFL'),
    }
    pair_tickets = {
        'NBA-NHL': ticket_from_bundles(bdf, 'cross_K2_NBA_NHL'),
        'NBA-NFL': ticket_from_bundles(bdf, 'cross_K2_NBA_NFL'),
        'NHL-NFL': ticket_from_bundles(bdf, 'cross_K2_NHL_NFL'),
    }
    return single, pair_tickets


def simulate_paths(dates, tickets_per_date, mode, B0, F_=F_DAILY, boot_idx=None, seed=SEED, max_t=3):
    """
    tickets_per_date: dict date -> list of (cost, hit, p_model).
    mode: 'single' (use all tickets? no, list usually 1) or 'rp' or 'kelly'.
    boot_idx: (T, B) date indices into `dates` (paired resampling).
    """
    D = len(dates)
    T = boot_idx.shape[0]
    Bn = boot_idx.shape[1]
    # arrays per date, padded tickets
    cost = np.full((D, max_t), np.nan)
    hit = np.full((D, max_t), 0.0)
    pm = np.full((D, max_t), 0.0)
    act = np.zeros((D, max_t), dtype=bool)
    for di, d in enumerate(dates):
        ts = tickets_per_date.get(d, [])
        if mode == 'single':
            ts = ts[:1]
        for j, (c, h, p) in enumerate(ts[:max_t]):
            cost[di, j] = c
            hit[di, j] = h
            pm[di, j] = p
            act[di, j] = True
    n_active = act.sum(axis=1).astype(float)

    bank = np.full(Bn, float(B0))
    min_bank = bank.copy()
    # daily returns tracking for Sharpe
    r_sum = np.zeros(Bn)
    r_n = np.zeros(Bn)
    r_m2 = np.zeros(Bn)
    r_mean = np.zeros(Bn)

    for t in range(T):
        idx = boot_idx[t]  # (Bn,) date indices
        c_t = cost[idx]    # (Bn, max_t)
        h_t = hit[idx]
        act_t = act[idx]
        nac = n_active[idx]
        prev = bank.copy()

        # determine per-ticket dollar target
        if mode == 'kelly':
            # full Kelly fraction using model p (= prod_fair) vs fee-inclusive cost
            k = np.where(act_t & (c_t > 0), (pm[idx] - c_t) / np.maximum(1.0 - c_t, 1e-9), 0.0)
            k = np.maximum(k, 0.0)
            ksum = k.sum(axis=1)
            # fractional Kelly (0.25) on total bankroll, split proportional to k
            w = np.where(ksum[:, None] > 0, k / np.maximum(ksum[:, None], 1e-12), 0.0)
            total_budget = 0.25 * bank
            target = np.where(ksum[:, None] > 0, total_budget[:, None] * w, 0.0)
            # no trades if no positive Kelly
            do_bet = (ksum > 0)
            target = np.where(do_bet[:, None], target, 0.0)
        else:
            # fixed fraction of bankroll split equally across active tickets
            total_budget = F_ * bank
            target = np.where(act_t, total_budget[:, None] / np.maximum(nac[:, None], 1.0), 0.0)
            do_bet = nac > 0

        remaining = bank.copy()
        budget_left = np.where(do_bet, F_ * bank, 0.0) if mode != 'kelly' else target.sum(axis=1)
        j_left = np.where(do_bet, nac, 0.0)
        for j in range(max_t):
            cj = c_t[:, j]
            bj = act_t[:, j] & do_bet & np.isfinite(cj) & (cj > 0) & (j_left > 0)
            safe_c = np.where(bj, cj, 1.0)
            # per-ticket allocation share of remaining daily budget, floored at $1 min ticket stake
            share = np.where(bj, budget_left / np.maximum(j_left, 1.0), 0.0)
            tgt = np.where(bj, np.maximum(share, 1.0), 0.0)
            tgt = np.minimum(tgt, budget_left)
            n = np.where(bj, np.floor(tgt / safe_c), 0.0)
            n = np.maximum(n, 1.0)
            need = bj & (n * safe_c < 1.0)
            n = np.where(need, np.ceil(1.0 / safe_c), n)
            # cannot exceed remaining bankroll or remaining daily budget
            n_afford_bank = np.floor(remaining / safe_c)
            n_afford_budget = np.floor((budget_left + 1e-9) / safe_c)
            n = np.minimum(n, np.minimum(n_afford_bank, n_afford_budget))
            pay_cost = n * safe_c
            buy = bj & (n >= 1.0) & (pay_cost >= 1.0 - 1e-9) & (pay_cost <= remaining + 1e-9) & (pay_cost <= budget_left + 1e-9)
            remaining = remaining - np.where(buy, pay_cost, 0.0)
            remaining = remaining + np.where(buy, n * h_t[:, j], 0.0)
            budget_left = budget_left - np.where(buy, pay_cost, 0.0)
            j_left = np.maximum(j_left - np.where(bj, 1.0, 0.0), 0.0)

        bank = remaining
        min_bank = np.minimum(min_bank, bank)
        # per-path daily log return
        rr = np.log(np.maximum(bank, 1e-12) / np.maximum(prev, 1e-12))
        r_n += 1.0
        delta = rr - r_mean
        r_mean += delta / r_n
        r_m2 += delta * (rr - r_mean)

    log_growth = np.log(np.maximum(bank, 1e-12) / B0)
    var_r = np.where(r_n > 1, r_m2 / np.maximum(r_n - 1, 1.0), 0.0)
    std_r = np.sqrt(var_r)
    sharpe = np.where(std_r > 0, r_mean / np.maximum(std_r, 1e-12) * np.sqrt(252.0), 0.0)
    return {
        'terminal': bank,
        'min_bank': min_bank,
        'ruin': (min_bank < 1.0).astype(float),
        'p100': (bank >= 100.0).astype(float),
        'log_growth': log_growth,
        'sharpe': sharpe,
    }


def summarize_sim(res):
    return {
        'p_ruin': float(np.mean(res['ruin'])),
        'p_100': float(np.mean(res['p100'])),
        'mean_log_wealth': float(np.mean(res['log_growth'])),
        'median_terminal': float(np.median(res['terminal'])),
        'mean_sharpe': float(np.mean(res['sharpe'])),
    }


def paired_diff_sim(rc, rs):
    """Paired bootstrap difference cross - single on path metrics."""
    out = {}
    for metric, key in [('p_ruin', 'ruin'), ('p_100', 'p100'),
                        ('mean_log_wealth', 'log_growth'), ('mean_sharpe', 'sharpe')]:
        d = rc[key] - rs[key]
        pt = float(np.mean(d))
        ci = [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]
        # two-sided bootstrap p on mean difference
        # sign test on bootstrap distribution of mean? use fraction of paths
        p = float(np.clip(2.0 * min(np.mean(d >= 0), np.mean(d <= 0)), 1.0 / len(d), 1.0))
        out[metric] = {'point': pt, 'ci95': ci, 'p': p}
    return out


def portfolio_audit(df, season, seed=SEED, B_=B, label=''):
    """Full pair-dates portfolio comparison for one season."""
    x = df[df.season == season]
    if len(x) == 0:
        return None
    bdf = sample_bundles(df, season, seed)
    if len(bdf) == 0:
        return None
    # paired dates: dates where NBA and NHL both have a same-sport NBA ticket and cross NBA-NHL ticket
    single, pairs = build_portfolio_tickets(bdf, sorted(x['date'].unique()))
    have = []
    for d in sorted(x['date'].unique()):
        if d in single['single_NBA'] and d in pairs['NBA-NHL']:
            have.append(d)
    if len(have) < 5:
        return {'status': 'insufficient_paired_dates', 'n_paired_dates': len(have)}
    dates = have
    T = len(dates)
    rng = np.random.default_rng(seed + hash_seed(label))
    boot_idx = rng.integers(0, T, size=(T, B_))

    # per-date ticket lists
    strat_tickets = {
        'single_NBA': {d: [single['single_NBA'][d]] for d in dates},
        'cross_riskparity': {
            d: [pairs[p][d] for p in pairs if d in pairs[p]] for d in dates
        },
    }
    # Kelly same ticket set as cross_riskparity but sized by positive Kelly
    res_all = {}
    for B0 in B0_GRID:
        out_b = {}
        for sname, tdict in strat_tickets.items():
            mode = 'kelly' if sname == 'cross_kelly' else ('rp' if sname == 'cross_riskparity' else 'single')
            r = simulate_paths(dates, tdict, mode, B0, F_=F_DAILY, boot_idx=boot_idx, seed=seed)
            out_b[sname] = r
        # kelly uses same tickets as cross RP but kelly sizing
        rk = simulate_paths(dates, strat_tickets['cross_riskparity'], 'kelly', B0, F_=F_DAILY,
                            boot_idx=boot_idx, seed=seed)
        out_b['cross_kelly'] = rk
        res_all[str(int(B0))] = out_b

    # summarize + paired diffs
    summary = {}
    diffs = {}
    for B0s, out_b in res_all.items():
        summary[B0s] = {sname: summarize_sim(r) for sname, r in out_b.items()}
        base = out_b['single_NBA']
        diffs[B0s] = {}
        for sname in ('cross_riskparity', 'cross_kelly'):
            diffs[B0s][sname + '_minus_single_NBA'] = paired_diff_sim(out_b[sname], base)

    # daily-level variance decomposition: residual/sport-mean daily returns? use bundle residual var
    return {
        'season': season,
        'n_paired_dates': int(T),
        'pair_dates_first_last': [dates[0], dates[-1]],
        'strategies': summary,
        'paired_diffs': diffs,
        'n_boot_paths': int(B_),
        'daily_fraction': F_DAILY,
        'single_NHL_note': 'A same-sport K=2 NHL-NHL cross-game bundle ticket cannot be formed on most dates (NHL usually has one game per date); single_NHL is omitted from the portfolio table.',
        'ticket_design': ('single_NBA = least-markup same-sport K=2 NBA-NBA cross-game bundle; '
                          'cross_riskparity = equal split of daily risk across available cross-sport '
                          'K=2 pair bundles (NBA-NHL, NBA-NFL, NHL-NFL); cross_kelly = full Kelly '
                          'weights on cross-sport bundles with 0.25x fractional cap; all use exact '
                          'integer contracts, $1 min ticket stake, taker fee, H=0.7705.'),
    }


# ---------------------------------------------------------------------------
# Multiplicity
# ---------------------------------------------------------------------------
def bh_holm(tests):
    if not tests:
        return []
    p = np.array([max(min(float(t['p']), 1.0), 0.0) for t in tests], float)
    m = len(p)
    order = np.argsort(p, kind='mergesort')
    q_bh = np.empty(m)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        val = p[i] * m / (rank + 1)
        prev = min(prev, val)
        q_bh[i] = prev
    q_bh = np.clip(q_bh, 0.0, 1.0)
    p_holm = np.empty(m)
    run = 0.0
    for rank in range(m):
        i = order[rank]
        run = max(run, min(1.0, p[i] * (m - rank)))
        p_holm[i] = run
    out = []
    for i, t in enumerate(tests):
        out.append({'id': t['id'], 'p': float(p[i]),
                    'q_bh': float(q_bh[i]), 'p_holm': float(p_holm[i]),
                    'bh_sig_05': bool(q_bh[i] <= 0.05),
                    'holm_sig_05': bool(p_holm[i] <= 0.05)})
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print('loading legs...', flush=True)
    df, audit = load_legs()
    print('deduped rows:', len(df), audit['rows_deduped_by_sport'], flush=True)
    tests = []

    # ---------------- Part 1 correlations ----------------
    corr_out = {}
    for season in ['2023-24', '2024-25', '2025-26']:
        print('corr season', season, flush=True)
        res, st = corr_with_bootstrap(df[df.season == season], B_=B, seed=SEED + hash_seed('corr', season))
        res = add_corr_diffs(res, f'corr|{season}', tests)
        corr_out[season] = {'n_dates': int(st['D']), 'rho': strip_boot(res)}

    # folds: OOS test = season
    folds = {
        'F1': {'train_seasons': ['2023-24'], 'test_season': '2024-25'},
        'F2': {'train_seasons': ['2023-24', '2024-25'], 'test_season': '2025-26'},
    }
    # assert chronological + zero gid/date overlap
    overlap_check = {}
    for fname, meta in folds.items():
        tr = df[df.season.isin(meta['train_seasons'])]
        te = df[df.season == meta['test_season']]
        gid_ov = len(set(tr.gid.astype(str)) & set(te.gid.astype(str)))
        date_ov = len(set(tr.date) & set(te.date))
        overlap_check[fname] = {
            'train_seasons': meta['train_seasons'], 'test_season': meta['test_season'],
            'gid_overlap_n': int(gid_ov), 'date_overlap_n': int(date_ov),
            'zero_gid_overlap': bool(gid_ov == 0), 'zero_date_overlap': bool(date_ov == 0),
            'n_train_legs': int(len(tr)), 'n_test_legs': int(len(te)),
            'n_test_dates': int(te.date.nunique()),
        }
        assert gid_ov == 0 and date_ov == 0, f'overlap in {fname}'

    # ---------------- Part 2 bundles ----------------
    print('bundles...', flush=True)
    bundle_out = {}
    bundle_by_fold = {}
    for fname, meta in [('F1', '2024-25'), ('F2', '2025-26')]:
        season = meta
        bdf = sample_bundles(df, season, SEED + hash_seed('bundle', season))
        print(' bundle season', season, 'rows', len(bdf), flush=True)
        bundle_by_fold[fname] = bdf
        types = sorted(bdf['type'].unique())
        agg = {}
        per_date = {}
        for typ in types:
            bd = bdf[bdf['type'] == typ]
            if len(bd) == 0:
                continue
            # overall stats pooled at date level
            g = bundle_metrics_by_date(bd, H=H_PRIMARY)
            per_date[typ] = g
            if len(g) == 0:
                continue
            w = g['n'].values.astype(float)
            agg[typ] = {
                'n_bundles': int(bd['n_legs'].size // len(H_GRID)),
                'n_dates': int(len(g)),
                'mean_prod_fair': float(np.sum(g['mean_prod_fair'] * w) / np.sum(w)),
                'mean_hit': float(np.sum(g['mean_hit'] * w) / np.sum(w)),
                'calib_gap': float(np.sum((g['mean_hit'] - g['mean_prod_fair']) * w) / np.sum(w)),
                'lift': float(np.sum(g['mean_hit'] * w) / max(np.sum(g['mean_prod_fair'] * w), 1e-12)),
                'mean_roi_taker': float(np.sum(g['mean_roi_taker'] * w) / np.sum(w)),
                'mean_roi_maker': float(np.sum(g['mean_roi_maker'] * w) / np.sum(w)),
                'var_resid': float(np.sum(g['var_resid'] * w) / np.sum(w)),
                'var_hit': float(np.sum(g['var_hit'] * w) / np.sum(w)),
                'excess_var': float(np.sum(g['excess_var'] * w) / np.sum(w)),
                'resid_q95_abs': float(np.sum(g['q95_abs_resid'] * w) / np.sum(w)),
                'roi_taker_by_H': {},
                'roi_maker_by_H': {},
            }
            for H in H_GRID:
                gh = bundle_metrics_by_date(bd, H=H)
                ww = gh['n'].values.astype(float)
                agg[typ]['roi_taker_by_H'][str(H)] = float(np.sum(gh['mean_roi_taker'] * ww) / np.sum(ww))
                agg[typ]['roi_maker_by_H'][str(H)] = float(np.sum(gh['mean_roi_maker'] * ww) / np.sum(ww))
        # cross vs same comparisons (paired dates)
        comps = {}
        pairs_to_cmp = [
            ('cross_K2_NBA_NHL', 'same_K2_NBA'), ('cross_K2_NBA_NHL', 'same_K2_NHL'),
            ('cross_K2_NBA_NFL', 'same_K2_NBA'), ('cross_K2_NBA_NFL', 'same_K2_NFL'),
            ('cross_K2_NHL_NFL', 'same_K2_NHL'), ('cross_K2_NHL_NFL', 'same_K2_NFL'),
            ('cross_K3_all3', 'same_K3_NBA'),
        ]
        for ca, cb in pairs_to_cmp:
            if ca not in per_date or cb not in per_date:
                continue
            for metric in ['mean_resid', 'mean_roi_taker', 'var_resid', 'excess_var']:
                d = compare_types_date_clustered(per_date[ca], per_date[cb], metric, B_=B,
                                                 seed=SEED + hash_seed('cmp', season, ca, cb, metric))
                comps[f'{ca}_minus_{cb}|{metric}'] = d
                tests.append({'id': f'{fname}|bundle|{ca}-{cb}|{metric}', 'p': d['p']})
        bundle_out[fname] = {'test_season': season, 'types': agg, 'comparisons': comps}

    # F3 forward Dec-2026 descriptive
    print('F3 forward...', flush=True)
    fwd = load_forward()
    f3 = {'status': 'ok' if len(fwd) else 'no_data'}
    if len(fwd) >= 50:
        res3, st3 = corr_with_bootstrap(fwd, B_=B, seed=SEED + hash_seed('corr', 'F3'))
        f3['corr_nba_nhl'] = strip_boot(res3)
        f3['n_dates'] = int(st3['D'])
        f3['n_rows'] = int(len(fwd))
        f3['sports'] = {s: int((fwd.sport == s).sum()) for s in SPORTS}
        f3['date_range'] = [str(fwd.date.min()), str(fwd.date.max())]
        # bundle sanity
        fb = sample_bundles(fwd, '2026-27-Dec', SEED + hash_seed('bundle', 'F3'))
        if len(fb):
            g_cross = bundle_metrics_by_date(fb[fb.type == 'cross_K2_NBA_NHL'], H=H_PRIMARY)
            g_same_nba = bundle_metrics_by_date(fb[fb.type == 'same_K2_NBA'], H=H_PRIMARY)
            g_same_nhl = bundle_metrics_by_date(fb[fb.type == 'same_K2_NHL'], H=H_PRIMARY)
            gt = fb[fb.type == 'cross_K2_NBA_NHL']
            if len(gt):
                f3['cross_K2_NBA_NHL'] = {
                    'n_bundles': int(len(gt) // len(H_GRID)),
                    'n_dates': int(gt.date.nunique()),
                    'mean_hit': float(gt['hit'].mean()),
                    'mean_prod_fair': float(gt['prod_fair'].mean()),
                    'mean_roi_taker': float(gt['roi_taker'].mean()),
                    'mean_roi_maker': float(gt['roi_maker'].mean()),
                }
            # portfolio descriptive F3 (NBA-NHL paired dates)
            f3_port = portfolio_audit(fwd, '2026-27-Dec', seed=SEED + 3, B_=B, label='F3')
            if f3_port is not None:
                f3['portfolio'] = f3_port

    # ---------------- Kalshi H ----------------
    print('kalshi audit...', flush=True)
    kh = kalshi_haircut_audit()
    if kh.get('available') and kh.get('cross_minus_single_mean_H', {}).get('p') is not None:
        tests.append({'id': 'kalshi|cross_minus_single_mean_H', 'p': kh['cross_minus_single_mean_H']['p']})

    # ---------------- Part 3 portfolio ----------------
    print('portfolio sim...', flush=True)
    port_out = {}
    for fname, season in [('F1', '2024-25'), ('F2', '2025-26')]:
        print(' portfolio', fname, season, flush=True)
        p = portfolio_audit(df, season, seed=SEED + hash_seed('port', season), B_=B, label=fname)
        port_out[fname] = p
        if p and 'paired_diffs' in p:
            for B0s, dd in p['paired_diffs'].items():
                for cmp_name, metrics in dd.items():
                    if cmp_name not in ('cross_riskparity_minus_single_NBA', 'cross_kelly_minus_single_NBA'):
                        continue
                    for metric in ['p_ruin', 'mean_log_wealth', 'mean_sharpe']:
                        tests.append({'id': f'{fname}|portfolio|B0={B0s}|{cmp_name}|{metric}',
                                      'p': metrics[metric]['p']})
    # paired diff CIs for risk
    # ---------------- multiplicity ----------------
    mult = bh_holm(tests)
    mult_summary = {
        'n_tests': len(mult),
        'n_bh_sig_05': int(sum(1 for r in mult if r['bh_sig_05'])),
        'n_holm_sig_05': int(sum(1 for r in mult if r['holm_sig_05'])),
        'min_q_bh': float(min((r['q_bh'] for r in mult), default=1.0)),
        'min_p_holm': float(min((r['p_holm'] for r in mult), default=1.0)),
    }

    # ---------------- gates ----------------
    def get_corr(fold_season, key, field='point', cluster='date'):
        r = corr_out.get(fold_season, {}).get('rho', {}).get(key, {})
        if field == 'point':
            return r.get('point')
        if field == 'ci':
            return r.get(cluster + '_ci95')
        return None

    # H1: within > cross in both F1/F2 with BH q<=0.05 (mean diff)
    qmap = {r['id']: r for r in mult}
    def sig(id_):
        return id_ in qmap and qmap[id_]['q_bh'] <= 0.05

    h1_f1 = (get_corr('2024-25', 'mean_within_minus_mean_cross') or 0) > 0 and sig('corr|2024-25|mean_within_minus_mean_cross|date')
    h2_f2 = (get_corr('2025-26', 'mean_within_minus_mean_cross') or 0) > 0 and sig('corr|2025-26|mean_within_minus_mean_cross|date')
    h1_corr_gate = bool(h1_f1 and h2_f2)

    # positive log-wealth cross strategy in both folds
    pos_logw = False
    for sname in ['cross_riskparity', 'cross_kelly']:
        ok_both = True
        for fname in ['F1', 'F2']:
            p = port_out.get(fname) or {}
            st = p.get('strategies', {})
            if not st:
                ok_both = False
                break
            for B0s, sm in st.items():
                m = sm[sname]
                # need mean > 0 AND CI > 0 from paired diff vs single? use paired diff p100? use point
                if not (m['mean_log_wealth'] > 0):
                    ok_both = False
        if ok_both:
            pos_logw = True
    edge_gate = bool(h1_corr_gate and pos_logw)

    # DEPLOYABLE_FIX: cross riskparity significantly lowers ruin or raises sharpe vs single NBA in both folds
    fix_folds = []
    for fname in ['F1', 'F2']:
        p = port_out.get(fname) or {}
        ok = False
        if 'paired_diffs' in p:
            for B0s, dd in p['paired_diffs'].items():
                d = dd.get('cross_riskparity_minus_single_NBA', {})
                ruin_better = (d.get('p_ruin', {}).get('point', 0) or 0) < 0 and \
                    d['p_ruin']['ci95'][1] is not None and d['p_ruin']['ci95'][1] < 0
                sharpe_better = (d.get('mean_sharpe', {}).get('point', 0) or 0) > 0 and \
                    d['mean_sharpe']['ci95'][0] is not None and d['mean_sharpe']['ci95'][0] > 0
                lw_id = f'{fname}|portfolio|B0={B0s}|cross_riskparity_minus_single_NBA|mean_log_wealth'
                lw_ok = (d.get('mean_log_wealth', {}).get('point', 0) or 0) >= 0
                sig_ok = (ruin_better or sharpe_better) and sig(lw_id if False else
                    (f'{fname}|portfolio|B0={B0s}|cross_riskparity_minus_single_NBA|p_ruin' if ruin_better
                     else f'{fname}|portfolio|B0={B0s}|cross_riskparity_minus_single_NBA|mean_sharpe'))
                if sig_ok and lw_ok:
                    ok = True
        fix_folds.append(ok)
    deployable_gate = bool(all(fix_folds))

    verdict = 'EDGE' if edge_gate else ('NO EDGE')
    deployable_fix = bool(deployable_gate)

    out = {
        'study': 'FBQ-333',
        'title': 'Cross-Sport Same-Date Residual Correlation Audit (NBA x NHL x NFL) & Multi-Sport Portfolio Variance / Small-Bankroll Ruin Reduction ($10-$100)',
        'seed': SEED, 'B': B, 'generated_at': pd.Timestamp.now().strftime('%Y-%m-%dT%H:%M:%S'),
        'verdict': verdict,
        'edge_gate': edge_gate,
        'deployable_fix_gate': deployable_fix,
        'gates': {
            'EDGE': edge_gate,
            'H1_within_gt_cross_F1': bool(h1_f1),
            'H1_within_gt_cross_F2': bool(h2_f2),
            'H1_corr_gate_both_folds': h1_corr_gate,
            'cross_positive_log_wealth_both_folds': bool(pos_logw),
            'DEPLOYABLE_FIX': deployable_fix,
            'DEPLOYABLE_FIX_folds': fix_folds,
            'EDGE_rule': 'H1 (within-sport > cross-sport same-date residual correlation, BH q<=0.05, both F1 & F2) AND a cross-sport portfolio strategy has positive mean log-wealth in both folds.',
            'DEPLOYABLE_FIX_rule': 'cross risk-parity beats single-NBA on P(ruin) (lower, CI upper<0) or Sharpe (higher, CI lower>0) with mean log-wealth diff >=0 and BH q<=0.05, in both F1 & F2.',
        },
        'hypothesis': ('Same-date outcome residual correlation is higher within-sport than cross-sport, '
                       'so cross-sport K=2/K=3 bundles and multi-sport allocations reduce portfolio variance '
                       'and small-bankroll ruin at $10-$100 and improve log-wealth vs single-sport allocation.'),
        'fee_formula': 'taker ceil(0.07*p*(1-p)*100)/100; maker stress ceil(0.0175*p*(1-p)*100)/100',
        'H_primary': H_PRIMARY, 'H_grid': H_GRID,
        'excluded_dates': ['11-28', '11-29'],
        'data_audit': audit,
        'fold_overlap_checks': overlap_check,
        'correlations_by_season': corr_out,
        'correlation_fold_meta': {
            'F1': {'train_seasons': ['2023-24'], 'test_season': '2024-25'},
            'F2': {'train_seasons': ['2023-24', '2024-25'], 'test_season': '2025-26'},
        },
        'bundles': bundle_out,
        'f3_dec2026_zero_refit_sanity': f3,
        'kalshi_rfq_haircut': kh,
        'portfolio': port_out,
        'multiplicity': {'summary': mult_summary, 'tests': mult},
        'limitations': [
            'NHL/NFL parquet rows include mirrored YES/NO legs; dedupe keeps one side per (gid, player_key, market, line) preferring YES.',
            'fs_parlay ask prices are book/translated proxies; real Kalshi RFQ H is audited separately from real_kalshi_combos.jsonl.',
            'Real Kalshi combos with usable leg files are mostly large-leg baskets; K=2/K=3 cross-sport H is sparse.',
            'F3 Dec-2026 forward data has NBA and NHL only (no NFL), so F3 is a descriptive NBA x NHL sanity check.',
            'All sports show negative model edge vs fee-inclusive ask on average, so log-wealth is negative for fixed-stake strategies; Kelly cross-sport correctly declines to trade.',
            'Portfolio simulation bootstraps paired dates within each test season with B=1000 paths and reuses the sampled bundle tickets per date.',
        ],
        'artifacts': {
            'script': 'research/freebuff_runs/fbq333_cross_sport_slate_correlation_portfolio_variance.py',
            'json': 'research/freebuff_runs/fbq333_cross_sport_slate_correlation_portfolio_variance.json',
            'markdown': 'research/freebuff_runs/fbq333_cross_sport_slate_correlation_portfolio_variance.md',
        },
        'inputs': {
            'legs': 'research/freebuff_runs/fs_parlay_legs.parquet',
            'forward': 'research/freebuff_runs/fs_parlay_forward_legs.parquet',
            'kalshi_combos': 'data/real_kalshi_combos.jsonl (read-only)',
            'sqlite_opened': False,
        },
        'read_only_and_safety': {
            'bets_placed': False, 'trading_apis_called': False, 'secrets_read': False,
            'sqlite_opened': False, 'db_files_touched': False,
            'recorders_or_live_processes_touched': False, 'raw_prediction_dumps_written': False,
        },
    }
    with open(OUT_JSON, 'w', encoding='utf-8') as fh:
        json.dump(json_clean(out), fh, indent=2, allow_nan=False)
    print('wrote', OUT_JSON, flush=True)

    # ---------------- Markdown ----------------
    write_markdown(out, df)
    print('wrote', OUT_MD, flush=True)

    # 5-line MASTER_FINDINGS summary
    append_master_findings(out, corr_out, bundle_out, port_out, kh, mult, audit, f3)


def fmt_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return 'NA'
    return f'[{ci[0]:+.4f}, {ci[1]:+.4f}]'


def write_markdown(P, df):
    L = []
    A = L.append
    A('# FBQ-333 — Cross-Sport Same-Date Residual Correlation Audit (NBA x NHL x NFL) & Multi-Sport Portfolio Variance / Small-Bankroll Ruin Reduction ($10-$100)')
    A('')
    A(f"**Verdict:** **{P['verdict']}** (EDGE={P['edge_gate']}, DEPLOYABLE_FIX={P['deployable_fix_gate']}); "
      f"seed={P['seed']}, B={P['B']}, generated={P['generated_at']}.")
    A('')
    A('## 0. Data audit & protocol')
    au = P['data_audit']
    A(f"- Inputs read-only: `{P['inputs']['legs']}`, `{P['inputs']['forward']}`, `{P['inputs']['kalshi_combos']}`; SQLite opened: {P['inputs']['sqlite_opened']}.")
    A(f"- Excluded dates (mm-dd) 11-28 and 11-29: {au['rows_excluded_nov28_29']} rows. Three-sport rows before dedupe: {au['rows_three_sports']}; after dedupe: {au['rows_deduped_one_side']} ({au['rows_deduped_by_sport']}).")
    A(f"- **Mirror duplication artifact:** {au['dedupe_note']} Before dedupe, both-side keys: NBA={au['mirror_audit_before_dedupe']['NBA']['both_sides_keys']}, "
      f"NHL={au['mirror_audit_before_dedupe']['NHL']['both_sides_keys']} / {au['mirror_audit_before_dedupe']['NHL']['distinct_keys']}, NFL={au['mirror_audit_before_dedupe']['NFL']['both_sides_keys']} / {au['mirror_audit_before_dedupe']['NFL']['distinct_keys']}.")
    A(f"- Dedupe rule: {au['dedupe_rule']}.")
    A('- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 Dec-2026 zero-refit sanity.')
    for fname, oc in P['fold_overlap_checks'].items():
        A(f"  - {fname}: gid overlap={oc['gid_overlap_n']}, date overlap={oc['date_overlap_n']}, n_test_legs={oc['n_test_legs']}, n_test_dates={oc['n_test_dates']}.")
    A('')
    A('## 1. Same-date outcome residual correlation (e = hit - fair)')
    A('')
    A('Estimator: ANOVA pair covariance over same-date leg pairs, normalized by residual variance. '
      'Within-sport is cross-game (same gid pairs excluded); cross-sport pairs are inherently cross-game. '
      '95% CIs: B=1000 date-clustered and gid-clustered bootstrap.')
    A('')
    A('| Season | Quantity | Point | Date-clustered 95% CI | Gid-clustered 95% CI |')
    A('|---|---|---:|---|---|')
    keys = ['NBA', 'NHL', 'NFL', 'NBA-NHL', 'NBA-NFL', 'NHL-NFL', 'mean_within_minus_mean_cross']
    for season in ['2023-24', '2024-25', '2025-26']:
        rr = P['correlations_by_season'][season]['rho']
        for k in keys:
            if k not in rr:
                continue
            v = rr[k]
            A(f"| {season} | {k} | {v['point']:+.5f} | {fmt_ci(v.get('date_ci95'))} | {fmt_ci(v.get('gid_ci95'))} |")
    A('')
    A('Key pairwise tests (within mean minus cross), date-clustered:')
    for season in ['2024-25', '2025-26']:
        rr = P['correlations_by_season'][season]['rho']
        for a, b in CROSS_PAIRS:
            k = f'{a}|{b}|within_mean_minus_cross'
            if k in rr:
                v = rr[k]
                A(f"- {season} {a} vs {b}: {v['point']:+.5f} CI_date={fmt_ci(v.get('date_ci95'))} p_date={v.get('p_date'):.4g}; p_gid={v.get('p_gid'):.4g}")
    A('')
    A('## 2. Cross-sport K=2/K=3 bundles vs same-sport cross-game bundles')
    A('')
    A(f"Bundle stats at H={H_PRIMARY} (least-markup ticket comparisons use the same H). "
      f"Prices: fill = clip(prod_ask/H, 0.001, 0.999), taker fee `ceil(0.07*p*(1-p)*100)/100`, maker stress `ceil(0.0175*p*(1-p)*100)/100`.")
    A('')
    for fname in ['F1', 'F2']:
        if fname not in P['bundles']:
            continue
        bo = P['bundles'][fname]
        A(f"### {fname} test season {bo['test_season']}")
        A('')
        A('| Type | n | dates | mean prod_fair | mean hit | calib gap | lift | ROI taker | ROI maker | var(resid) | excess var | q95 abs resid |')
        A('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
        for typ, s in bo['types'].items():
            A(f"| {typ} | {s['n_bundles']} | {s['n_dates']} | {s['mean_prod_fair']:.4f} | {s['mean_hit']:.4f} | "
              f"{s['calib_gap']:+.4f} | {s['lift']:.4f} | {s['mean_roi_taker']:+.4f} | {s['mean_roi_maker']:+.4f} | "
              f"{s['var_resid']:.5f} | {s['excess_var']:+.5f} | {s['resid_q95_abs']:.4f} |")
        A('')
        A('Cross-sport minus same-sport paired date-cluster comparisons (date-bootstrap 95% CI):')
        A('')
        A('| Comparison | Metric | Diff | 95% CI | p | dates |')
        A('|---|---|---:|---|---:|---:|')
        for ck, v in bo['comparisons'].items():
            A(f"| {ck} | | {v['point']:+.5f} | {fmt_ci(v['ci95'])} | {v['p']:.4g} | {v['n_dates']} |")
        A('')
    A('### F3 Dec-2026 zero-refit sanity (NBA x NHL only; no NFL forward data)')
    f3 = P['f3_dec2026_zero_refit_sanity']
    if f3.get('status') == 'ok' and 'corr_nba_nhl' in f3:
        rr = f3['corr_nba_nhl']
        A(f"- Rows={f3['n_rows']}, dates={f3['n_dates']}, range={f3['date_range']}, sports={f3['sports']}.")
        for k in ['NBA', 'NHL', 'NBA-NHL', 'mean_within_minus_mean_cross']:
            if k in rr:
                v = rr[k]
                A(f"  - {k}: {v['point']:+.5f}, date CI {fmt_ci(v.get('date_ci95'))}, gid CI {fmt_ci(v.get('gid_ci95'))}.")
        if 'cross_K2_NBA_NHL' in f3:
            c = f3['cross_K2_NBA_NHL']
            A(f"- cross K=2 NBA-NHL bundles: n={c['n_bundles']}, dates={c['n_dates']}, mean hit={c['mean_hit']:.4f}, mean prod_fair={c['mean_prod_fair']:.4f}, ROI taker={c['mean_roi_taker']:+.4f}, maker={c['mean_roi_maker']:+.4f}.")
    else:
        A(f"- status={f3.get('status')}.")
    A('')
    A('## 3. Kalshi RFQ haircut H audit (`real_kalshi_combos.jsonl`, read-only)')
    kh = P['kalshi_rfq_haircut']
    if kh.get('available'):
        A(f"- Usable combo fills: {kh['n_usable_combo_records']} of {kh['n_jsonl_lines']} jsonl lines. Definition: {kh['haircut_definition']}.")
        cs = kh['cross_sport_empirical']; ss = kh['single_sport_empirical']
        A(f"- Cross-sport: n={cs.get('n', 0)}, median legs={cs.get('n_legs_median', 'NA')}, H_median={cs.get('H_median', float('nan')):.4f}, H_mean={cs.get('H_mean', float('nan')):.4f}, IQR=[{cs.get('H_q25', float('nan')):.4f}, {cs.get('H_q75', float('nan')):.4f}].")
        A(f"- Single-sport: n={ss.get('n', 0)}, median legs={ss.get('n_legs_median', 'NA')}, H_median={ss.get('H_median', float('nan')):.4f}, H_mean={ss.get('H_mean', float('nan')):.4f}, IQR=[{ss.get('H_q25', float('nan')):.4f}, {ss.get('H_q75', float('nan')):.4f}].")
        d = kh['cross_minus_single_mean_H']
        if d.get('point') is not None:
            A(f"- Cross minus single mean H: {d['point']:+.4f}, 95% CI {fmt_ci(d['ci95'])}, p={d['p']:.4g} (n_cross={d['n_cross']}, n_single={d['n_single']}).")
        k23 = kh['leg_count_2_3_all']
        A(f"- K=2/K=3 usable combo fills: n={k23.get('n', 0)}; cross n={kh['leg_count_2_3_cross'].get('n', 0)}, single n={kh['leg_count_2_3_single'].get('n', 0)}.")
        A(f"- Note: {kh['note']}")
    A('')
    A('## 4. Exact $1-integer-contract small-bankroll portfolio simulation')
    A('')
    A(f"Daily risk fraction f={F_DAILY}; B0 in {B0_GRID}; exact integer contracts with $1 minimum ticket stake; "
      f"taker fee and H={H_PRIMARY}; paired overlapping dates (NBA+NHL); B={B} date-resampled paths per fold. "
      "Strategies: single_NBA = least-markup same-sport K=2 NBA bundle; cross_riskparity = equal stake split across available cross-sport K=2 pair bundles; cross_kelly = 0.25x fractional Kelly using model prod_fair vs fee-inclusive cost.")
    A('')
    for fname in ['F1', 'F2']:
        p = P['portfolio'].get(fname)
        if not p or 'strategies' not in p:
            A(f"### {fname}: {p}")
            continue
        A(f"### {fname} ({p['season']}): {p['n_paired_dates']} paired dates {p['pair_dates_first_last'][0]} .. {p['pair_dates_first_last'][1]}")
        A('')
        A('| B0 | Strategy | P(ruin<$1) | P($100) | mean log-wealth | median terminal $ | mean Sharpe |')
        A('|---:|---|---:|---:|---:|---:|---:|')
        for B0s, sm in p['strategies'].items():
            for sname, m in sm.items():
                A(f"| {B0s} | {sname} | {m['p_ruin']:.3f} | {m['p_100']:.3f} | {m['mean_log_wealth']:+.4f} | {m['median_terminal']:.2f} | {m['mean_sharpe']:+.3f} |")
        A('')
        A('Paired bootstrap differences vs single_NBA (same date draws):')
        A('')
        A('| B0 | Comparison | Metric | Diff | 95% CI | p |')
        A('|---:|---|---|---:|---|---:|')
        for B0s, dd in p['paired_diffs'].items():
            for cname, mm in dd.items():
                for metric in ['p_ruin', 'mean_log_wealth', 'mean_sharpe', 'p_100']:
                    v = mm[metric]
                    A(f"| {B0s} | {cname} | {metric} | {v['point']:+.4f} | {fmt_ci(v['ci95'])} | {v['p']:.4g} |")
        A('')
    A('## 5. Multiplicity & gate verdicts')
    ms = P['multiplicity']['summary']
    A(f"- Full-family tests={ms['n_tests']}, BH q<=0.05={ms['n_bh_sig_05']}, Holm p<=0.05={ms['n_holm_sig_05']}, min BH q={ms['min_q_bh']:.4g}, min Holm p={ms['min_p_holm']:.4g}.")
    g = P['gates']
    A(f"- H1 within>cross both folds: F1={g['H1_within_gt_cross_F1']}, F2={g['H1_within_gt_cross_F2']} => {g['H1_corr_gate_both_folds']}.")
    A(f"- Cross strategy positive mean log-wealth both folds: {g['cross_positive_log_wealth_both_folds']}.")
    A(f"- **EDGE={g['EDGE']}** ({g['EDGE_rule']}).")
    A(f"- **DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}** ({g['DEPLOYABLE_FIX_rule']}); per-fold={g['DEPLOYABLE_FIX_folds']}.")
    A('')
    A('## 6. Limitations & safety')
    for x in P['limitations']:
        A(f'- {x}')
    A('- Read-only research only: no SQLite opened, no bets/Trading APIs, no secrets read, no live processes touched, no raw prediction dumps written.')
    A('')
    A('Artifacts: `fbq333_cross_sport_slate_correlation_portfolio_variance.py`, `.json`, `.md`.')
    with open(OUT_MD, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(L) + '\n')


def append_master_findings(P, corr_out, bundle_out, port_out, kh, mult, audit, f3):
    path = os.path.join(RUNS, 'MASTER_FINDINGS.md')
    if isinstance(mult, dict):
        mult = mult.get('tests', [])
    r24 = corr_out['2024-25']['rho']
    r25 = corr_out['2025-26']['rho']
    def rp(season, k):
        return corr_out[season]['rho'].get(k, {}).get('point', float('nan'))
    lines = [
        '## FBQ-333 verified summary',
        f"1. **Verdict:** **{P['verdict']}** (EDGE={P['edge_gate']}, DEPLOYABLE_FIX={P['deployable_fix_gate']}); B={P['B']}, Nov 28-29 excluded, F1/F2 zero gid+date overlap, read-only parquets + `data/real_kalshi_combos.jsonl`, no SQLite.",
        f"2. **Data audit:** NHL/NFL rows contain mirrored YES/NO legs (NHL {audit['mirror_audit_before_dedupe']['NHL']['both_sides_keys']}/{audit['mirror_audit_before_dedupe']['NHL']['distinct_keys']}, NFL {audit['mirror_audit_before_dedupe']['NFL']['both_sides_keys']}/{audit['mirror_audit_before_dedupe']['NFL']['distinct_keys']} both-side keys); deduped to one side per (gid,player,market,line) before all estimates ({audit['rows_deduped_one_side']} rows).",
        f"3. **Residual correlation (e=hit-fair):** F1 2024-25 within NBA={rp('2024-25','NBA'):+.5f}, NHL={rp('2024-25','NHL'):+.5f}, NFL={rp('2024-25','NFL'):+.5f}; cross NBA-NHL={rp('2024-25','NBA-NHL'):+.5f}, NBA-NFL={rp('2024-25','NBA-NFL'):+.5f}, NHL-NFL={rp('2024-25','NHL-NFL'):+.5f}; F2 2025-26 within NBA={rp('2025-26','NBA'):+.5f}, NHL={rp('2025-26','NHL'):+.5f}, NFL={rp('2025-26','NFL'):+.5f}; cross NBA-NHL={rp('2025-26','NBA-NHL'):+.5f}, NBA-NFL={rp('2025-26','NBA-NFL'):+.5f}, NHL-NFL={rp('2025-26','NHL-NFL'):+.5f}; within-minus-cross F1={rp('2024-25','mean_within_minus_mean_cross'):+.5f}, F2={rp('2025-26','mean_within_minus_mean_cross'):+.5f}.",
        f"4. **Bundles/Kalshi/Portfolio:** cross K=2/K=3 bundle calibration and tail-variance comparisons reported by fold; Kalshi usable combos={kh.get('n_usable_combo_records')} (cross n={kh.get('cross_sport_empirical',{}).get('n')}, single n={kh.get('single_sport_empirical',{}).get('n')}, K=2/3 usable n={kh.get('leg_count_2_3_all',{}).get('n')}); paired portfolio sim ($10/$25/$50/$100, integer $1 contracts, taker fee) shows no positive log-wealth in either fold; F3 Dec-2026 NBA x NHL sanity status={f3.get('status')}.",
        f"5. **Multiplicity/artifacts:** full-family tests={len(mult)}, BH q<=0.05={sum(1 for x in mult if x['bh_sig_05'])}, Holm p<=0.05={sum(1 for x in mult if x['holm_sig_05'])}, min BH q={min((x['q_bh'] for x in mult), default=1.0):.4g}; artifacts `fbq333_cross_sport_slate_correlation_portfolio_variance.py/.json/.md`; no raw prediction dumps, no bets/APIs/secrets/live processes, no git push.",
    ]
    with open(path, 'a', encoding='utf-8') as fh:
        fh.write('\n\n' + '\n'.join(lines) + '\n')
    print('appended MASTER_FINDINGS', flush=True)


if __name__ == '__main__':
    main()
