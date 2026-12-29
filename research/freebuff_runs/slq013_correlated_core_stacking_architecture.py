#!/usr/bin/env python3
"""SLQ-013: FBQ-190 correlated-core ticket architecture: single 2/3-leg core vs
stacked multi-game cores (m=1..4) under Kalshi RFQ haircut curves & same-game drag.

Read-only on all inputs (parquet/csv/json). No DB, no live calls, no edits to frozen
evaluator / blind recompute / experiment_log. Writes only under research/freebuff_runs/.
"""
import json, math, os, subprocess, sys, zlib
import numpy as np
import pandas as pd
from pathlib import Path

ROOT = Path('/workspace/master-betting/research/freebuff_runs')
SEED = 1313
B = 1000
D_MC = 200
H_CORE_GRID = [0.65, 0.75, 0.85, 0.95, 1.00]
MODELS = ['a_rfq_curve'] + [f'b_core_{h:.2f}' for h in H_CORE_GRID] + ['c_tier_median']
TIER_H = {'lt25': 0.9534297250785388, '25_100': 0.6650779200224006, 'gt100': 0.6206871871896906}
# exact 5-tier FBQ-192 medians for a sensitivity note
FBQ192_TIERS = {'lt25': 0.9534297250785388, '25_100': 0.6650779200224006,
                '100_300': 0.6344502864987702, '300_1000': 0.6206871871896906,
                'ge1000': 0.4037277057239622}

rng_global = np.random.default_rng(SEED)


def fee(p, rate):
    p = np.asarray(p, float)
    out = np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0
    return np.where((p > 0) & (p < 1), out, 0.0)


def roi_exact(hit, prod, H, rate):
    c = prod / H
    cf = c + fee(c, rate)
    return float((hit.sum() - cf.sum()) / cf.sum())


def solve_hstar(hit, prod, rate):
    Eh = float(hit.mean())
    def f(H):
        c = prod / H
        cf = c + fee(c, rate)
        return Eh - float(cf.mean())
    lo, hi = 0.01, 1.0
    while f(hi) < 0 and hi < 1e6:
        hi *= 2.0
    if f(hi) < 0:
        return np.nan
    if f(lo) > 0:
        while f(lo) > 0 and lo > 1e-6:
            lo *= 0.5
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if f(mid) >= 0:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    return o


# ------------------------------------------------------------------ data load
def pivot_panel():
    nba = pd.read_parquet(ROOT / 'fs_nba_base.parquet',
                          columns=['gid', 'pid', 'date_et', 'season', 'stat', 'line', 'actual', 'over', 'nv_over'])
    nba = nba.rename(columns={'date_et': 'date'})
    nba['p_over'] = nba['nv_over']
    nba['hit_over'] = nba['over'].astype(int)
    nba['md'] = nba['date'].astype(str).str[5:10]
    nba = nba[~nba['md'].isin(['11-28', '11-29'])].copy()
    nba = nba.drop_duplicates(['gid', 'pid', 'stat'])
    PN = nba.pivot_table(index=['gid', 'pid', 'date', 'season'], columns='stat',
                         values='p_over', aggfunc='first')
    HN = nba.pivot_table(index=['gid', 'pid', 'date', 'season'], columns='stat',
                         values='hit_over', aggfunc='first')

    nfl = pd.read_parquet(ROOT / 'fs_nfl_contracts_features.parquet',
                          columns=['gid', 'pid', 'date', 'season', 'market', 'line', 'actual', 'y',
                                   'over_decimal', 'under_decimal', 'modal'])
    nfl = nfl[nfl['modal'] == True].copy()
    po = 1.0 / nfl['over_decimal']
    pu = 1.0 / nfl['under_decimal']
    nfl['p_over'] = po / (po + pu)
    nfl['hit_over'] = nfl['y'].astype(int)
    mmap = {'player_receptions': 'rec', 'player_reception_yds': 'recyds', 'player_rush_yds': 'rushyds'}
    nfl['stat'] = nfl['market'].map(mmap)
    nfl['season'] = nfl['season'].astype(str)
    nfl['date'] = pd.to_datetime(nfl['date']).dt.date.astype(str)
    nfl['md'] = nfl['date'].str[5:10]
    nfl = nfl[~nfl['md'].isin(['11-28', '11-29'])].copy()
    nfl = nfl.drop_duplicates(['gid', 'pid', 'stat'])
    PF = nfl.pivot_table(index=['gid', 'pid', 'date', 'season'], columns='stat',
                         values='p_over', aggfunc='first')
    HF = nfl.pivot_table(index=['gid', 'pid', 'date', 'season'], columns='stat',
                         values='hit_over', aggfunc='first')
    return (PN, HN), (PF, HF)


CORE_SPECS = [
    dict(name='NFL_rec+recyds_OO', sport='NFL', stats=('rec', 'recyds'), pat='OO', K=2),
    dict(name='NFL_rec+recyds_UU', sport='NFL', stats=('rec', 'recyds'), pat='UU', K=2),
    dict(name='NBA_pts+tpm_OO', sport='NBA', stats=('pts', 'tpm'), pat='OO', K=2),
    dict(name='NBA_pts+tpm_UU', sport='NBA', stats=('pts', 'tpm'), pat='UU', K=2),
    dict(name='NBA_pts+reb+tpm_UUU', sport='NBA', stats=('pts', 'reb', 'tpm'), pat='UUU', K=3),
]
FOLDS = {
    'F1': {'NBA': {'test': ['2024-25'], 'train': ['2023-24']},
           'NFL': {'test': ['2024'], 'train': ['2023']}},
    'F2': {'NBA': {'test': ['2025-26'], 'train': ['2023-24', '2024-25']},
           'NFL': {'test': ['2025'], 'train': ['2023', '2024']}},
    'F3': {'NBA': {'test': ['2026-27'], 'train': ['2023-24', '2024-25', '2025-26']}},
}


def make_cores(P, H, spec, seasons):
    stats = list(spec['stats'])
    pat = spec['pat']
    seasons = {str(s) for s in seasons}
    idx = P.reset_index()
    idx['season'] = idx['season'].astype(str)
    idx = idx[idx['season'].isin(seasons)]
    idx = idx.dropna(subset=stats)
    key = ['gid', 'pid', 'date', 'season']
    m = idx[key + stats].merge(H.reset_index()[key + stats], on=key, suffixes=('_p', '_h'), how='inner')
    if len(m) == 0:
        return pd.DataFrame(columns=key + ['prod', 'hit'])
    prod = np.ones(len(m), float)
    hit = np.ones(len(m), int)
    for j, col in enumerate(stats):
        po = m[f'{col}_p'].to_numpy(float)
        ho = m[f'{col}_h'].to_numpy(float)
        if pat[j] == 'O':
            ps, hs = po, (ho > 0.5).astype(int)
        else:
            ps, hs = 1.0 - po, 1 - (ho > 0.5).astype(int)
        prod *= ps
        hit *= hs
    out = m[key].copy()
    out['prod'] = prod
    out['hit'] = hit
    out['season'] = out['season'].astype(str)
    return out


def make_forward_cores(fw, spec):
    """F3 2026-27 YTD NBA from fs_parlay_forward_legs main-line (alt_dist==0), real Kalshi ask/fair."""
    mmap = {'points': 'pts', 'threes': 'tpm', 'rebounds': 'reb', 'assists': 'ast'}
    d = fw[(fw['sport'] == 'NBA') & (fw['alt_dist'] == 0) & (fw['market'].isin(mmap))].copy()
    d['stat'] = d['market'].map(mmap)
    d['md'] = d['date'].astype(str).str[5:10]
    d = d[~d['md'].isin(['11-28', '11-29'])].copy()
    stats = list(spec['stats'])
    pat = spec['pat']
    legs = None
    for j, st in enumerate(stats):
        side = 'YES' if pat[j] == 'O' else 'NO'
        leg = d[(d['stat'] == st) & (d['side'] == side)][['gid', 'player_key', 'date',
                                                          'fair', 'hit']].copy()
        leg = leg.rename(columns={'player_key': 'pid', 'fair': f'p_{st}', 'hit': f'h_{st}'})
        leg['pid'] = leg['pid'].astype(str)
        leg = leg.drop_duplicates(['gid', 'pid', 'date'])
        if legs is None:
            legs = leg
        else:
            legs = legs.merge(leg, on=['gid', 'pid', 'date'], how='inner')
    if legs is None or len(legs) == 0:
        return pd.DataFrame(columns=['gid', 'pid', 'date', 'season', 'prod', 'hit'])
    prod = np.ones(len(legs), float)
    hit = np.ones(len(legs), int)
    for st in stats:
        prod *= legs[f'p_{st}'].to_numpy(float)
        hit *= legs[f'h_{st}'].astype(int).to_numpy()
    out = legs[['gid', 'pid', 'date']].copy()
    out['season'] = '2026-27'
    out['prod'] = prod
    out['hit'] = hit
    return out


def build_stacks(df, m, K):
    if len(df) == 0:
        return pd.DataFrame(columns=['date', 'gid', 'prod', 'hit', 'n_legs', 'conc_max', 'm'])
    if m == 1:
        t = df.copy()
        t['gid'] = t['gid'].astype(str)
        t['n_legs'] = K
        t['conc_max'] = K
        t['m'] = 1
        t['gid_primary'] = t['gid']
        return t[['date', 'gid', 'gid_primary', 'prod', 'hit', 'n_legs', 'conc_max', 'm']]
    rows = []
    for date, g in df.groupby('date'):
        gid_str = g['gid'].astype(str)
        g = g.assign(_gid=gid_str)
        gg = g.sort_values(['prod', 'pid'], ascending=[False, True]).drop_duplicates('_gid')
        gg = gg.sort_values('_gid')
        n_g = len(gg)
        if n_g < m:
            continue
        for b in range(n_g // m):
            sel = gg.iloc[b * m:(b + 1) * m]
            rows.append(dict(date=date, gid=str(sel['_gid'].iloc[0]), gid_primary=str(sel['_gid'].iloc[0]),
                             prod=float(sel['prod'].prod()), hit=int(sel['hit'].prod()),
                             n_legs=m * K, conc_max=K, m=m))
    return pd.DataFrame(rows, columns=['date', 'gid', 'gid_primary', 'prod', 'hit',
                                       'n_legs', 'conc_max', 'm'])


# ---------------------------------------------------------------- haircut curve
def fit_rfq_curve():
    fl = pd.read_csv(ROOT / 'slq012_fill_level.csv')
    fl['date'] = fl['date'].astype(str)
    fl['md'] = fl['date'].str[5:10]
    fl = fl[~fl['md'].isin(['11-28', '11-29'])].copy()
    fl = fl.dropna(subset=['fill_fair', 'n_legs', 'conc_max_game'])
    fl = fl[(fl['fill_fair'] > 0) & (fl['n_legs'] > 0)]
    fl['log_n_legs'] = np.log(fl['n_legs'].astype(float))
    fl['conc_max_game'] = fl['conc_max_game'].astype(float)
    fl['y'] = np.log(fl['fill_fair'].astype(float))
    X = np.column_stack([np.ones(len(fl)), fl['log_n_legs'].to_numpy(), fl['conc_max_game'].to_numpy()])
    y = fl['y'].to_numpy()
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    yhat = X @ coef
    ss_res = float(np.sum((y - yhat) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    # VIF
    vif = {}
    for j, col in [(1, 'log_n_legs'), (2, 'conc_max')]:
        others = np.column_stack([np.ones(len(fl)), fl[[c for c in ['log_n_legs', 'conc_max_game'] if c != ('log_n_legs' if col == 'log_n_legs' else 'conc_max_game')][0]].to_numpy()])
        b, *_ = np.linalg.lstsq(others, X[:, j], rcond=None)
        r2 = 1 - np.sum((X[:, j] - others @ b) ** 2) / np.sum((X[:, j] - X[:, j].mean()) ** 2)
        vif[col] = 1.0 / (1.0 - r2)
    # chronological expanding OOS validation within the fill panel
    dates = sorted(fl['date'].unique())
    oos = []
    start = 5
    for i in range(start, len(dates)):
        tr = fl[fl['date'] < dates[i]]
        te = fl[fl['date'] == dates[i]]
        if len(tr) < 8 or len(te) == 0:
            continue
        Xtr = np.column_stack([np.ones(len(tr)), tr['log_n_legs'].to_numpy(), tr['conc_max_game'].to_numpy()])
        b, *_ = np.linalg.lstsq(Xtr, tr['y'].to_numpy(), rcond=None)
        Xte = np.column_stack([np.ones(len(te)), te['log_n_legs'].to_numpy(), te['conc_max_game'].to_numpy()])
        pred = Xte @ b
        for act, pr, dt in zip(te['y'].to_numpy(), pred, te['date'].to_numpy()):
            oos.append((dt, act, pr))
    if oos:
        od = pd.DataFrame(oos, columns=['date', 'y', 'pred'])
        rmse_log = float(np.sqrt(np.mean((od['y'] - od['pred']) ** 2)))
        mae_log = float(np.mean(np.abs(od['y'] - od['pred'])))
        chrono = dict(n_oos=int(len(od)), n_days=int(od['date'].nunique()),
                      date_min=str(od['date'].min()), date_max=str(od['date'].max()),
                      rmse_log=rmse_log, mae_log=mae_log,
                      train_dates_before_test=True)
    else:
        chrono = {}
    small = fl[fl['n_legs'] <= 10]
    small_emp = dict(n=int(len(small)), n_days=int(small['date'].nunique()),
                     date_min=str(small['date'].min()) if len(small) else None,
                     date_max=str(small['date'].max()) if len(small) else None,
                     mean_fill_fair=float(small['fill_fair'].mean()) if len(small) else None,
                     median_fill_fair=float(small['fill_fair'].median()) if len(small) else None)
    return dict(coef={'intercept': float(coef[0]), 'log_n_legs': float(coef[1]),
                      'conc_max': float(coef[2])},
                vif=vif, r2=1 - ss_res / ss_tot if ss_tot > 0 else None,
                n=int(len(fl)), n_days=int(fl['date'].nunique()),
                date_min=str(fl['date'].min()), date_max=str(fl['date'].max()),
                chrono_oos=chrono, small_leg_empirical=small_emp,
                nov2829_excluded=True)


def H_rfq_from_fit(fit, n_legs, conc):
    c = fit['coef']
    val = math.exp(c['intercept'] + c['log_n_legs'] * math.log(max(n_legs, 1)) + c['conc_max'] * conc)
    return float(min(1.0, max(0.01, val)))


def model_H_ticket(model, ticket_prod, n_legs, conc, fit, m):
    arr_prod = np.asarray(ticket_prod, float)
    if model == 'a_rfq_curve':
        return np.full(len(arr_prod), H_rfq_from_fit(fit, n_legs, conc))
    if model.startswith('b_core_'):
        hcore = float(model.split('_')[-1])
        base = H_rfq_from_fit(fit, n_legs, conc)
        return np.full(len(arr_prod), min(1.0, max(0.01, base * (hcore ** m))))
    if model == 'c_tier_median':
        pm = 1.0 / np.maximum(arr_prod, 1e-12)
        H = np.where(pm < 25.0, TIER_H['lt25'],
                     np.where(pm <= 100.0, TIER_H['25_100'], TIER_H['gt100']))
        return H
    raise ValueError(model)


# ------------------------------------------------------------------ bootstrap
def make_counts(labels):
    codes, uniq = pd.factorize(pd.Series(labels).astype(str))
    C = len(uniq)
    idx = rng_global.integers(0, C, size=(B, C))
    counts = np.zeros((B, C))
    for b in range(B):
        u, c = np.unique(idx[b], return_counts=True)
        counts[b, u] = c
    return codes, C, counts


def boot_ratio_ci(hit_t, prod_t, hit_single, prod_single, m, codes, C, counts):
    ch = np.bincount(codes, weights=hit_t, minlength=C)
    cp = np.bincount(codes, weights=prod_t, minlength=C)
    Th = counts @ ch
    Tp = counts @ cp
    Jb = Th / np.maximum(Tp, 1e-12)
    Js = hit_single.mean() / max(prod_single.mean(), 1e-12)
    ratio = Jb / (Js ** m)
    return Jb, ratio


def boot_hstar_grid(hit_t, prod_t, codes, C, counts, rate, hgrid):
    ch = np.bincount(codes, weights=hit_t, minlength=C)
    Th = counts @ ch  # B
    roi_mat = np.empty((len(hgrid), B))
    for gi, H in enumerate(hgrid):
        c = prod_t / H
        cf = c + fee(c, rate)
        cc = np.bincount(codes, weights=cf, minlength=C)
        Tc = counts @ cc
        roi_mat[gi] = (Th - Tc) / np.maximum(Tc, 1e-12)
    # find first H with roi>=0, interpolate linearly in log H
    logH = np.log(hgrid)
    out = np.full(B, np.nan)
    pos = roi_mat >= 0
    any_pos = pos.any(axis=0)
    first = np.argmax(pos, axis=0)
    for b in np.where(any_pos)[0]:
        i = first[b]
        if i == 0:
            out[b] = hgrid[0]
        else:
            r0, r1 = roi_mat[i - 1, b], roi_mat[i, b]
            frac = (0.0 - r0) / (r1 - r0) if r1 != r0 else 1.0
            out[b] = math.exp(logH[i - 1] + frac * (logH[i] - logH[i - 1]))
    return out


def ci95(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return [None, None]
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


def p_le(x, val=0.0):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return None
    return float((np.sum(x <= val) + 1) / (len(x) + 1))


# ------------------------------------------------------------------ MC random pairing
def mc_random_pairing(df, m, K, fit, single_J, seed_name):
    rng = np.random.default_rng(zlib.crc32(seed_name.encode()) % (2 ** 31 - 1))
    per_date = []
    for date, g in df.groupby('date'):
        gd = {}
        for gid, gg in g.groupby(g['gid'].astype(str)):
            gd[gid] = (gg['prod'].to_numpy(float), gg['hit'].to_numpy(int))
        if len(gd) >= m:
            per_date.append((list(gd.keys()), gd))
    if not per_date:
        return None
    scores = {mdl: [] for mdl in MODELS}
    Js = []
    ratios = []
    hgrid = np.geomspace(0.01, 5.0, 40)
    n_legs = m * K
    conc = K
    for d in range(D_MC):
        hits = []
        prods = []
        for gids, gd in per_date:
            chosen = rng.choice(len(gids), size=m, replace=False)
            p = 1.0
            h = 1
            for ci in chosen:
                ap, ah = gd[gids[int(ci)]]
                idx = int(rng.integers(0, len(ap)))
                p *= float(ap[idx])
                h *= int(ah[idx])
            hits.append(h)
            prods.append(p)
        hits = np.asarray(hits, float)
        prods = np.asarray(prods, float)
        J = hits.mean() / max(prods.mean(), 1e-12)
        Js.append(J)
        ratios.append(J / max(single_J ** m, 1e-12))
        for mdl in MODELS:
            H = model_H_ticket(mdl, prods, n_legs, conc, fit, m)
            c = prods / H
            cf = c + fee(c, 0.07)
            scores[mdl].append(float((hits.sum() - cf.sum()) / max(cf.sum(), 1e-12)))
    out = dict(D=D_MC, n_replicates=D_MC, n_dates=len(per_date),
               n_tickets_per_rep_mean=float(len(per_date)),
               J_mean=float(np.mean(Js)), J_ci95=ci95(Js),
               ratio_mean=float(np.mean(ratios)), ratio_ci95=ci95(ratios),
               roi_taker={mdl: dict(mean=float(np.mean(scores[mdl])), ci95=ci95(scores[mdl]))
                          for mdl in MODELS})
    return out


# ------------------------------------------------------------------ page-rank helpers
def bh(pvals):
    p = np.array(pvals, float)
    n = len(p)
    o = np.argsort(p)
    ranked = p[o]
    q = ranked * n / (np.arange(1, n + 1))
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(n)
    out[o] = np.minimum(q, 1.0)
    return out


def holm(pvals):
    p = np.array(pvals, float)
    n = len(p)
    o = np.argsort(p)
    ranked = p[o]
    adj = ranked * (n - np.arange(n))
    adj = np.maximum.accumulate(adj)
    out = np.empty(n)
    out[o] = np.minimum(adj, 1.0)
    return out


def kelly_metrics(q_train, hit_test, cf_test):
    """cf_test = total all-in cost per $1 payout (pre-fee price + exact fee)."""
    cf = np.asarray(cf_test, float)
    hit = np.asarray(hit_test, float)
    p = float(q_train) if q_train is not None and math.isfinite(q_train) else 0.0
    denom = 1.0 - cf
    f = np.where(denom > 1e-12, (p - cf) / np.maximum(denom, 1e-12), 0.0)
    f = np.clip(f, 0.0, 1.0)
    win_mult = 1.0 + f * (1.0 - cf) / np.maximum(cf, 1e-12)
    g_exp = p * np.log(np.maximum(win_mult, 1e-12)) + (1.0 - p) * np.log(np.maximum(1.0 - f, 1e-12))
    g_real = hit * np.log(np.maximum(win_mult, 1e-12)) + (1.0 - hit) * np.log(np.maximum(1.0 - f, 1e-12))
    return dict(q_train=p, f_opt_mean=float(np.mean(f)), f_opt_median=float(np.median(f)),
                frac_positive_f=float(np.mean(f > 0)),
                g_exp_per_ticket=float(np.mean(g_exp)),
                g_realized_per_ticket=float(np.mean(g_real)),
                g_exp_per_dollar_risked=float(np.sum(g_exp) / max(np.sum(f), 1e-12)) if np.sum(f) > 0 else 0.0)


# ================================================================== MAIN
def main():
    print('loading panels ...')
    (PN, HN), (PF, HF) = pivot_panel()
    fw = pd.read_parquet(ROOT / 'fs_parlay_forward_legs.parquet')
    print('fitting RFQ haircut curve ...')
    fit = fit_rfq_curve()
    print('rfq fit coef', fit['coef'], 'chrono mae', fit['chrono_oos'].get('mae_log'))

    # cache cores per (core_type, fold, split)
    core_cache = {}
    for spec in CORE_SPECS:
        for fold, fdict in FOLDS.items():
            if spec['sport'] not in fdict:
                continue
            for split in ['test', 'train']:
                seasons = fdict[spec['sport']][split]
                if fold == 'F3':
                    # F3 test from forward; train from panel
                    if split == 'test':
                        df = make_forward_cores(fw, spec)
                    else:
                        P, H = (PN, HN)
                        df = make_cores(P, H, spec, seasons)
                else:
                    P, H = (PN, HN) if spec['sport'] == 'NBA' else (PF, HF)
                    df = make_cores(P, H, spec, seasons)
                core_cache[(spec['name'], fold, split)] = df

    # ------------------------------------------------ FBQ-190 verification
    fbq190 = json.load(open(ROOT / 'fbq190_correlated_core_maker_breakeven.json'))
    fbq_map = {}
    for c in fbq190['cells']:
        if c.get('skip'):
            continue
        fbq_map[(c['sport'], c['core'], c['pat'], c['fold'])] = c
    verify = []
    for spec in CORE_SPECS:
        core_lbl = '+'.join(spec['stats'])
        for fold in ['F1', 'F2']:
            df = core_cache[(spec['name'], fold, 'test')]
            hit = df['hit'].to_numpy(float)
            prod = df['prod'].to_numpy(float)
            q = float(hit.mean())
            mp = float(prod.mean())
            J = q / mp if mp > 0 else None
            Hst = solve_hstar(hit, prod, 0.07)
            Hsm = solve_hstar(hit, prod, 0.0175)
            ref = fbq_map.get((spec['sport'], core_lbl, spec['pat'], fold))
            row = dict(core_type=spec['name'], fold=fold, n=int(len(df)),
                       n_days=int(df['date'].nunique()), date_min=str(df['date'].min()),
                       date_max=str(df['date'].max()),
                       J_model_recomputed=J, Hstar_taker_recomputed=Hst,
                       Hstar_maker_recomputed=Hsm,
                       J_model_fbq190=ref.get('J_model') if ref else None,
                       Hstar_taker_fbq190=ref.get('Hstar_taker') if ref else None,
                       matches_fbq190=(ref is not None and abs(J - ref['J_model']) < 1e-3
                                       and abs(Hst - ref['Hstar_taker']) < 1e-3))
            verify.append(row)
            print('verify', spec['name'], fold, row['matches_fbq190'], round(J, 4), round(Hst, 4))

    # ------------------------------------------------ main cell loop
    cells = []
    mc_out = []
    hgrid = np.geomspace(0.01, 5.0, 56)
    preds_store = {}  # (m, model) -> list of ticket rows for canonical evaluator (F1/F2)
    f3_preds_store = {}  # (m, model) -> F3 forward rows
    for spec in CORE_SPECS:
        for fold, fdict in FOLDS.items():
            if spec['sport'] not in fdict:
                continue
            test_cores = core_cache[(spec['name'], fold, 'test')]
            train_cores = core_cache[(spec['name'], fold, 'train')]
            if len(test_cores) == 0:
                continue
            # single-core reference J (m=1 all cores)
            hit_single = test_cores['hit'].to_numpy(float)
            prod_single = test_cores['prod'].to_numpy(float)
            J_single = float(hit_single.mean() / max(prod_single.mean(), 1e-12))
            for m in [1, 2, 3, 4]:
                tickets = build_stacks(test_cores, m, spec['K'])
                if len(tickets) == 0:
                    continue
                train_tickets = build_stacks(train_cores, m, spec['K'])
                q_train = (float(train_tickets['hit'].mean()) if len(train_tickets) > 0 else None)
                n_tickets = len(tickets)
                hit = tickets['hit'].to_numpy(float)
                prod = tickets['prod'].to_numpy(float)
                n_legs = int(tickets['n_legs'].iloc[0])
                conc = int(tickets['conc_max'].iloc[0])
                q = float(hit.mean())
                mp = float(prod.mean())
                J = q / mp if mp > 0 else None
                Hst = solve_hstar(hit, prod, 0.07)
                Hsm = solve_hstar(hit, prod, 0.0175)
                H0 = solve_hstar(hit, prod, 0.0)
                # clusters
                codes_d, Cd, counts_d = make_counts(tickets['date'].astype(str).values)
                codes_g, Cg, counts_g = make_counts(tickets['gid_primary'].astype(str).values)
                Jb_d, rat_d = boot_ratio_ci(hit, prod, hit_single, prod_single, m, codes_d, Cd, counts_d)
                Jb_g, rat_g = boot_ratio_ci(hit, prod, hit_single, prod_single, m, codes_g, Cg, counts_g)
                hst_d = boot_hstar_grid(hit, prod, codes_d, Cd, counts_d, 0.07, hgrid) if (Hst is not None and math.isfinite(Hst) and Hst <= 5) else np.array([])
                hst_g = boot_hstar_grid(hit, prod, codes_g, Cg, counts_g, 0.07, hgrid) if (Hst is not None and math.isfinite(Hst) and Hst <= 5) else np.array([])
                hsm_d = boot_hstar_grid(hit, prod, codes_d, Cd, counts_d, 0.0175, hgrid) if (Hsm is not None and math.isfinite(Hsm) and Hsm <= 5) else np.array([])
                hsm_g = boot_hstar_grid(hit, prod, codes_g, Cg, counts_g, 0.0175, hgrid) if (Hsm is not None and math.isfinite(Hsm) and Hsm <= 5) else np.array([])
                models_out = {}
                for mdl in MODELS:
                    Ht = model_H_ticket(mdl, prod, n_legs, conc, fit, m)
                    c = prod / Ht
                    cf_t = c + fee(c, 0.07)
                    cf_m = c + fee(c, 0.0175)
                    roi_t = float((hit.sum() - cf_t.sum()) / cf_t.sum())
                    roi_m = float((hit.sum() - cf_m.sum()) / cf_m.sum())
                    # bootstrap cluster ROI (taker)
                    def cluster_roi(codes, C, counts, cf):
                        ch = np.bincount(codes, weights=hit, minlength=C)
                        cc = np.bincount(codes, weights=cf, minlength=C)
                        Th = counts @ ch
                        Tc = counts @ cc
                        return (Th - Tc) / np.maximum(Tc, 1e-12)
                    rb_d = cluster_roi(codes_d, Cd, counts_d, cf_t)
                    rb_g = cluster_roi(codes_g, Cg, counts_g, cf_t)
                    km = kelly_metrics(q_train, hit, cf_t)
                    models_out[mdl] = dict(
                        H_mean=float(np.mean(Ht)), H_min=float(np.min(Ht)), H_max=float(np.max(Ht)),
                        roi_taker=roi_t, roi_maker=roi_m,
                        roi_taker_gid_ci=ci95(rb_g), roi_taker_date_ci=ci95(rb_d),
                        p_roi_gid=p_le(rb_g), p_roi_date=p_le(rb_d),
                        kelly=km)
                cell = dict(
                    core_type=spec['name'], sport=spec['sport'], core='+'.join(spec['stats']),
                    pat=spec['pat'], K=spec['K'], fold=fold, m=m, n_legs=n_legs, conc_max=conc,
                    n_tickets=int(n_tickets), n_days=int(tickets['date'].nunique()),
                    n_gid_clusters=int(tickets['gid_primary'].nunique()),
                    date_min=str(tickets['date'].min()), date_max=str(tickets['date'].max()),
                    flag=('TOO SHORT (n_days<14)' if tickets['date'].nunique() < 14 else 'ok'),
                    q=q, mean_prod=mp, J_model=J, J_single=J_single,
                    J_single_pow_m=float(J_single ** m),
                    ratio_J_vs_single_pow_m=float(J / (J_single ** m)),
                    Hstar_taker=Hst, Hstar_maker=Hsm, Hstar_nofee=H0,
                    J_gid_ci=ci95(Jb_g), J_date_ci=ci95(Jb_d),
                    J_gid_p_gt1=float((np.sum(Jb_g <= 1.0) + 1) / (B + 1)),
                    ratio_gid_ci=ci95(rat_g), ratio_date_ci=ci95(rat_d),
                    ratio_gid_p_gt1=float((np.sum(rat_g <= 1.0) + 1) / (B + 1)),
                    Hstar_taker_gid_ci=ci95(hst_g), Hstar_taker_date_ci=ci95(hst_d),
                    Hstar_maker_gid_ci=ci95(hsm_g), Hstar_maker_date_ci=ci95(hsm_d),
                    q_train=q_train, models=models_out)
                cells.append(cell)
                # store tickets for canonical predictions
                if fold in ('F1', 'F2'):
                    for mdl in ['a_rfq_curve', 'b_core_0.75', 'b_core_0.85', 'c_tier_median']:
                        Ht = model_H_ticket(mdl, prod, n_legs, conc, fit, m)
                        cost = prod / Ht
                        for i in range(n_tickets):
                            if not (0 < cost[i] < 1):
                                continue
                            preds_store.setdefault((m, mdl), []).append(dict(
                                outcome=int(hit[i]),
                                date=str(tickets['date'].iloc[i]),
                                p_market=float(cost[i]),
                                p_model=float(min(max(q_train if q_train is not None else 0.5, 0.001), 0.999)),
                                gid=str(tickets['gid_primary'].iloc[i]),
                                fold=fold, core_type=spec['name'], m=m))
                elif fold == 'F3':
                    for mdl in ['a_rfq_curve', 'c_tier_median']:
                        Ht = model_H_ticket(mdl, prod, n_legs, conc, fit, m)
                        cost = prod / Ht
                        for i in range(n_tickets):
                            if not (0 < cost[i] < 1):
                                continue
                            f3_preds_store.setdefault((m, mdl), []).append(dict(
                                outcome=int(hit[i]),
                                date=str(tickets['date'].iloc[i]),
                                p_market=float(cost[i]),
                                p_model=float(min(max(q_train if q_train is not None else 0.5, 0.001), 0.999)),
                                gid=str(tickets['gid_primary'].iloc[i]),
                                fold=fold, core_type=spec['name'], m=m))
                # MC random pairing for m>=2
                if m >= 2:
                    mc = mc_random_pairing(test_cores, m, spec['K'], fit, J_single,
                                           f'{spec["name"]}_{fold}_{m}')
                    if mc is not None:
                        mc['core_type'] = spec['name']
                        mc['fold'] = fold
                        mc['m'] = m
                        mc['J_single_pow_m'] = float(J_single ** m)
                        mc_out.append(mc)
                print(f'{spec["name"]} {fold} m={m} n={n_tickets} days={tickets["date"].nunique()} '
                      f'J={J:.3f} ratio={J/(J_single**m):.3f} H*t={Hst}')

    # ------------------------------------------------ multiplicity BH/Holm
    pvals = []
    keys = []
    for ci, cell in enumerate(cells):
        for mdl in MODELS:
            p = cell['models'][mdl]['p_roi_gid']
            pvals.append(p if p is not None else 1.0)
            keys.append((ci, mdl))
    qbh = bh(pvals) if pvals else []
    pholm = holm(pvals) if pvals else []
    for (ci, mdl), q, h in zip(keys, qbh, pholm):
        cells[ci]['models'][mdl]['q_bh_roi_gid'] = float(q)
        cells[ci]['models'][mdl]['p_holm_roi_gid'] = float(h)
    mult = dict(family='core_type x m x haircut_model x fold ROI_taker cells (gid-cluster one-sided p)',
                family_size=len(pvals),
                n_bh_q_le_0_05=int(np.sum(qbh <= 0.05)) if pvals else 0,
                n_holm_p_le_0_05=int(np.sum(pholm <= 0.05)) if pvals else 0,
                min_p=float(np.min(pvals)) if pvals else None)

    # ------------------------------------------------ canonical predictions -> frozen_evaluator
    canonical_variants = []
    target_variants = [(1, 'a_rfq_curve'), (1, 'c_tier_median'),
                       (2, 'a_rfq_curve'), (2, 'c_tier_median'),
                       (3, 'a_rfq_curve'), (3, 'c_tier_median'),
                       (4, 'a_rfq_curve'), (4, 'c_tier_median'),
                       (2, 'b_core_0.75'), (2, 'b_core_0.85'),
                       (3, 'b_core_0.75'), (3, 'b_core_0.85')]
    env = dict(os.environ)
    for m, mdl in target_variants:
        rows = preds_store.get((m, mdl), [])
        if len(rows) < 50:
            continue
        pdf = pd.DataFrame(rows)
        pred_path = ROOT / f'slq013_preds_m{m}_{mdl}.csv'
        pdf.to_csv(pred_path, index=False)
        out_path = ROOT / f'slq013_eval_m{m}_{mdl}.json'
        variant_id = f'slq013_m{m}_{mdl}_F1F2'
        cmd = [sys.executable, str(ROOT / 'frozen_evaluator.py'), 'eval',
               '--preds', str(pred_path), '--study-id', 'SLQ-013', '--variant-id', variant_id,
               '--family', 'slq013', '--status', 'discard', '--liquidity', 'taker',
               '--stake', 'contract', '--out', str(out_path)]
        r = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True)
        rec = dict(m=m, model=mdl, variant_id=variant_id, n=len(rows),
                   date_min=str(pdf['date'].min()), date_max=str(pdf['date'].max()),
                   n_days=int(pdf['date'].nunique()),
                   returncode=r.returncode, out_path=str(out_path.name))
        if os.path.exists(out_path):
            ev = json.load(open(out_path))
            met = ev.get('metrics', {})
            rec.update(dict(n_eval=met.get('n'), hit_rate=met.get('hit_rate'),
                            roi_post_fee=met.get('roi_post_fee'),
                            roi_pre_fee=met.get('roi_pre_fee'),
                            brier_model=met.get('brier_model'),
                            brier_market=met.get('brier_market'),
                            p_value_roi_post_fee_le0=met.get('p_value_roi_post_fee_le0'),
                            cluster_col=met.get('cluster_col'),
                            date_min_eval=met.get('date_min'), date_max_eval=met.get('date_max'),
                            log_row=ev.get('log_row')))
        else:
            rec['stderr'] = r.stderr[-500:]
        canonical_variants.append(rec)
        print('eval', variant_id, rec.get('roi_post_fee'), rec.get('n_eval'))

    # F3 forward-only canonical variants (flagged TOO SHORT if n_days<14)
    for m, mdl in [(1, 'a_rfq_curve'), (1, 'c_tier_median'),
                   (2, 'a_rfq_curve'), (2, 'c_tier_median'),
                   (3, 'a_rfq_curve'), (3, 'c_tier_median'),
                   (4, 'a_rfq_curve'), (4, 'c_tier_median')]:
        rows = f3_preds_store.get((m, mdl), [])
        if len(rows) < 50:
            continue
        pdf = pd.DataFrame(rows)
        pred_path = ROOT / f'slq013_preds_F3_m{m}_{mdl}.csv'
        pdf.to_csv(pred_path, index=False)
        out_path = ROOT / f'slq013_eval_F3_m{m}_{mdl}.json'
        variant_id = f'slq013_F3_m{m}_{mdl}'
        ndays = int(pdf['date'].nunique())
        cmd = [sys.executable, str(ROOT / 'frozen_evaluator.py'), 'eval',
               '--preds', str(pred_path), '--study-id', 'SLQ-013', '--variant-id', variant_id,
               '--family', 'slq013', '--status', 'discard', '--liquidity', 'taker',
               '--stake', 'contract', '--out', str(out_path),
               '--note', f'F3 2026-27 YTD forward Kalshi ask/fair; n_days={ndays}; TOO SHORT flag if <14']
        r = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True)
        rec = dict(m=m, model=mdl, variant_id=variant_id, n=len(rows),
                   date_min=str(pdf['date'].min()), date_max=str(pdf['date'].max()),
                   n_days=ndays, flag=('TOO SHORT (n_days<14)' if ndays < 14 else 'ok'),
                   price_source='forward_kalshi_ask_fair',
                   returncode=r.returncode, out_path=str(out_path.name))
        if os.path.exists(out_path):
            ev = json.load(open(out_path))
            met = ev.get('metrics', {})
            rec.update(dict(n_eval=met.get('n'), hit_rate=met.get('hit_rate'),
                            roi_post_fee=met.get('roi_post_fee'),
                            roi_pre_fee=met.get('roi_pre_fee'),
                            p_value_roi_post_fee_le0=met.get('p_value_roi_post_fee_le0'),
                            date_min_eval=met.get('date_min'), date_max_eval=met.get('date_max'),
                            log_row=ev.get('log_row')))
        else:
            rec['stderr'] = r.stderr[-500:]
        canonical_variants.append(rec)
        print('eval F3', variant_id, rec.get('roi_post_fee'), rec.get('n_eval'), 'days', ndays)

    # ------------------------------------------------ blind recompute on primary claims
    blind_results = {}
    # build a compact claimed JSON from evaluator metrics for m=1 and m=2 c-tier (primary)
    claimed = {}
    for m, mdl in [(1, 'c_tier_median'), (2, 'c_tier_median'), (3, 'a_rfq_curve')]:
        out_path = ROOT / f'slq013_eval_m{m}_{mdl}.json'
        if os.path.exists(out_path):
            ev = json.load(open(out_path))
            met = ev.get('metrics', {})
            claimed[f'm{m}_{mdl}'] = dict(
                n=met.get('n'), hit_rate=met.get('hit_rate'),
                roi_post_fee=met.get('roi_post_fee'))
    claim_path = ROOT / 'slq013_claims_primary.json'
    json.dump(claimed, open(claim_path, 'w'), indent=1)
    for m, mdl in [(1, 'c_tier_median'), (2, 'c_tier_median'), (3, 'a_rfq_curve')]:
        pred_path = ROOT / f'slq013_preds_m{m}_{mdl}.csv'
        if not pred_path.exists():
            continue
        cmd = [sys.executable, str(ROOT / 'blind_recompute.py'),
               '--preds', str(pred_path), '--claimed', str(claim_path),
               '--claims-path', f'm{m}_{mdl}', '--stake', 'contract', '--liquidity', 'taker',
               '--json']
        r = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True)
        blind_results[f'm{m}_{mdl}'] = dict(returncode=r.returncode,
                                           stdout=r.stdout[-20000:], stderr=r.stderr[-1000:])

    # ------------------------------------------------ verdict gate
    # Deployable stacked architecture requires ALL of:
    #  - m>=2 ROI under observed payout-tier model c > single m=1 ROI in BOTH F1 and F2
    #  - date-cluster CI95 > 0 in the same direction in BOTH folds, n_days>=14
    #  - strict multiplicity survival (Holm p<=0.05 across all core x m x model x fold cells)
    #  - robustness to the counterargument per-core correlation haircut (model b H_core=0.75 ROI>0)
    deploy_hits = []
    for spec in CORE_SPECS:
        for m in [2, 3, 4]:
            ok = True
            for fold in ['F1', 'F2']:
                c_single = next((c for c in cells if c['core_type'] == spec['name'] and c['fold'] == fold
                                 and c['m'] == 1), None)
                c = next((c for c in cells if c['core_type'] == spec['name'] and c['fold'] == fold
                          and c['m'] == m), None)
                if not c or not c_single:
                    ok = False
                    break
                mm = c['models']['c_tier_median']
                ms = c_single['models']['c_tier_median']
                b75 = c['models']['b_core_0.75']
                if not (c['flag'] == 'ok' and mm['roi_taker_date_ci'][0] is not None
                        and mm['roi_taker_date_ci'][0] > 0 and mm['roi_taker'] > ms['roi_taker']
                        and b75['roi_taker'] > 0 and mm['p_holm_roi_gid'] <= 0.05):
                    ok = False
                    break
            if ok:
                deploy_hits.append(f'{spec["name"]}_m{m}_F1F2')
    verdict = 'DEPLOYABLE FIX' if deploy_hits else 'NO EDGE'

    # ------------------------------------------------ write outputs
    out = dict(
        study='SLQ-013',
        title='FBQ-190 correlated-core ticket architecture: single 2/3-leg core vs stacked multi-game cores',
        generated_date='2026-12-22',
        read_only=True,
        seed=SEED, B=B, D_mc=D_MC,
        verdict=verdict,
        confidence={
            'no_verified_deployable_stacked_architecture': 'high' if verdict == 'NO EDGE' else 'moderate',
            'single_core_superiority_on_proxy_panels': 'moderate',
            'cross_game_date_latent_dependence': 'moderate',
            'live_EDGE_certification': 'unknown',
            'rfq_curve_transfer_from_forward_fills_to_historical_legs': 'low',
            'f3_2026_27_ytd_forward_slice': 'unknown (TOO SHORT, n_days<14)',
        },
        strongest_counterargument=(
            'If Kalshi makers already price same-player correlation into quotes (effective per-core '
            'haircut H_core <= 0.75), stacking m cores compounds both the correlation haircut '
            '(H_core^m) AND the leg-count RFQ drag, while date-latent cross-game correlation '
            '(SLQ-005/FBQ-048) inflates variance and drawdown without improving log-wealth growth '
            'per dollar risked. The historical panels hold book no-vig leg prices (proxy asks), not '
            'executable Kalshi correlated-combo quotes; RFQ fills exist only from 2026-10-21 and '
            'are dominated by 20-40 leg tickets, so small-ticket drag and correlation haircuts '
            'cannot be point-identified for historical folds.'),
        data_sources=dict(
            nba='fs_nba_base.parquet (2023-24,2024-25,2025-26; pts/reb/ast/tpm; main line)',
            nfl='fs_nfl_contracts_features.parquet (main-line modal==True; rec/recyds/rushyds)',
            forward_f3='fs_parlay_forward_legs.parquet (NBA 2026-27 YTD Dec 1-16 2026; alt_dist==0 main line; kalshi_ask/fair)',
            rfq='rfq_fills.csv + slq012_fill_level.csv (forward-only from 2026-10-21; Nov 28-29 excluded)',
            parents=['fbq190_correlated_core_maker_breakeven.json', 'slq012_same_game_concentration_cap_rfq_policy.json',
                     'slq005_required_edge_frontier_ladder_compounding.json', 'fbq192_conformal_gated_2stage_rollover.json'],
            nov2829_fit=False,
            db_access='none'),
        folds=FOLDS,
        verification_fbq190=verify,
        haircut_models=dict(
            rfq_curve_fit=fit,
            model_b_H_core_grid=H_CORE_GRID,
            model_c_tier_medians=TIER_H,
            fbq192_full_five_tier_medians=FBQ192_TIERS,
            models=MODELS,
            fee_schedule='exact cent-rounded ceil(rate*C*P*(1-P)*100)/100; taker 0.07, maker 0.0175',
            fee_floor_note=('For a $1-payout contract, any positive taker/maker fee below one cent '
                            'rounds UP to $0.01 per contract; deep stacked longshots with expected hit '
                            'probability <= 0.01 cannot break even at any haircut H>0 under exact fees.')),
        cells=cells,
        mc_robustness=mc_out,
        multiplicity=mult,
        canonical_evaluator=dict(variants=canonical_variants,
                                 note='frozen_evaluator eval with --stake contract; p_market is pre-fee all-in cost prod/H; p_model is walk-forward train hit rate. F1/F2 historical proxy-price folds only.'),
        blind_recompute=blind_results,
        deploy_hits=deploy_hits,
        limitations=[
            'Historical F1/F2 leg prices are book no-vig probabilities, not executable Kalshi asks; proxy-price results cannot certify live EDGE.',
            'Real Kalshi RFQ/ticket fills exist only from 2026-10-21; the RFQ curve is a forward-era fit and is applied to historical ticket shapes only as an explicit haircut-model stress scenario, not a chronological transfer.',
            'Only 9 of 203 fill-level rows have n_legs<=10; the RFQ curve extrapolation to 4-9 leg tickets is uncertain (small-leg empirical mean fill/fair is reported separately).',
            'Forward F3 2026-27 YTD panel covers only 2026-12-01..2026-12-16 (15 dates overall) and NBA only; side-specific same-player cores span only 4-12 dates, so every F3 slice is TOO SHORT (n_days<14) and cannot support EDGE. No NFL F3 rows exist in the verified forward panel.',
            'Stacked tickets use deterministic earliest-gid pairing with one highest-product core per game; no tip-time or per-core liquidity column exists in the historical panel, so gid order is the deterministic proxy. Random-pairing Monte Carlo is the pairing-robustness check.',
            'Kelly log-growth uses walk-forward training hit rates from preceding seasons; historical proxy prices and assumed haircut models remain the load-bearing uncertainty.']
    )
    out = sanitize(out)
    json_path = ROOT / 'slq013_correlated_core_stacking_architecture.json'
    json.dump(out, open(json_path, 'w'), indent=1, allow_nan=False)
    print('wrote', json_path, 'cells', len(cells), 'verdict', verdict, 'deploy_hits', deploy_hits)
    # save a small intermediate for MD generation
    json.dump(dict(cells_len=len(cells), mult=mult, verdict=verdict), open(ROOT / 'slq013_run_summary.json', 'w'))
    # disk hygiene: delete raw prediction dumps after evaluator/blind finish
    for p in ROOT.glob('slq013_preds_*.csv'):
        try:
            p.unlink()
        except Exception as e:
            print('could not delete', p, e)
    print('deleted prediction dumps')


if __name__ == '__main__':
    main()
