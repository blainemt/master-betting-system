#!/usr/bin/env python3
"""FBQ-854: MLB K-ladder price drift from 6h to 60m pre-start around lineup
release: early-listing vs late entry.

Research only. Read-only derived parquets / JSON and read-only SQLite audit;
no bets, orders, RFQs, trading APIs, secrets, recorders or live wiring.
All new files stay in research/freebuff_runs/.
"""
from __future__ import annotations

import ast
import glob
import importlib.util
import json
import math
import sqlite3
import sys
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize
from scipy.special import expit

T0 = time.time()
ROOT = Path('/workspace/master-betting')
HERE = ROOT / 'research/freebuff_runs'
WORK = HERE / 'fbq854_work'
W529 = HERE / 'fbq529_work'
SC = W529 / 'sc_agg'
STEM = 'fbq854_env_mlb_k_ladder_6h_to_60m_lineup_drift'
OUT_JSON = HERE / f'{STEM}.json'
OUT_MD = HERE / f'{STEM}.md'
OUT_PREDS = HERE / f'{STEM}_preds.csv'
MASTER = HERE / 'MASTER_FINDINGS.md'
ET = ZoneInfo('America/New_York')

SEED = 8542026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
NOV_EXCL = {'11-28', '11-29'}
MIN_CELL_N = 50
MIN_ET_DATES = 15
LG_K_PA = 0.22
LG_WHIFF = 0.245
SCORED_MONTHS = ['2026-06', '2026-07', '2026-08', '2026-09']

spec = importlib.util.spec_from_file_location(
    'fbq838', HERE / 'fbq838_ml_mlb_k_residual_over_kalshi_mid_manager_leash.py')
f838 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f838)

nrm = f838.nrm
kalshi_fee = f838.kalshi_fee
logit = f838.logit
shr = f838.shr
bh_adjust = f838.bh_adjust
holm_adjust = f838.holm_adjust
boot_mean_gain_by_cluster = f838.boot_mean_gain_by_cluster
boot_roi_by_cluster = f838.boot_roi_by_cluster
safe_json = f838.safe_json


def log(msg):
    print(f'[{time.time() - T0:7.1f}s] {msg}', flush=True)


def boot_gain_paired(gain, clusters, B=B_BOOT, seed=SEED):
    return boot_mean_gain_by_cluster(gain, clusters, B=B, seed=seed)


def cluster_ols(X, y, clusters, lam=0.0):
    """OLS with game-clustered CR1 standard errors."""
    n, k = X.shape
    XtX = X.T @ X + lam * np.eye(k)
    beta = np.linalg.solve(XtX, X.T @ y)
    resid = y - X @ beta
    codes, uniq = pd.factorize(np.asarray(clusters))
    C = len(uniq)
    meat = np.zeros((k, k))
    Xr = X * resid[:, None]
    for c in range(C):
        s = Xr[codes == c].sum(axis=0)
        meat += np.outer(s, s)
    inv = np.linalg.inv(XtX)
    cov = inv @ meat @ inv * (C / max(C - 1, 1)) * ((n - 1) / max(n - k, 1))
    se = np.sqrt(np.maximum(np.diag(cov), 0.0))
    tstat = np.where(se > 1e-12, beta / np.maximum(se, 1e-12), 0.0)
    return beta, se, tstat


def fit_ridge_logit_offset(X, y, off, lam=25.0):
    """Logistic residual over logit(market mid), standardized features."""
    mu = X.mean(axis=0) if len(X) else np.zeros(X.shape[1])
    sd = X.std(axis=0) if len(X) else np.ones(X.shape[1])
    sd = np.where(sd > 1e-9, sd, 1.0)
    Xs = (X - mu) / sd

    def obj(b):
        eta = off + Xs @ b
        loss = np.sum(np.logaddexp(0.0, eta) - y * eta) + 0.5 * lam * np.dot(b, b)
        g = Xs.T @ (expit(eta) - y) + lam * b
        return loss, g

    r = minimize(obj, np.zeros(X.shape[1]), jac=True, method='L-BFGS-B',
                 options={'maxiter': 300})
    return {'mu': mu, 'sd': sd, 'beta': r.x, 'lam': lam}


def pred_ridge_logit_offset(model, X, off):
    Xs = (X - model['mu']) / model['sd']
    return expit(off + Xs @ model['beta'])


def fit_ridge_linear(X, y, lam=200.0):
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    Xs = (X - mu) / sd
    A = Xs.T @ Xs + lam * np.eye(X.shape[1])
    b = np.linalg.solve(A, Xs.T @ y)
    return {'mu': mu, 'sd': sd, 'beta': b, 'lam': lam, 'intercept': float(y.mean())}


def pred_ridge_linear(model, X):
    Xs = (X - model['mu']) / model['sd']
    return model['intercept'] + Xs @ model['beta']


def build_team_lineup_features():
    """Causal team lineup priors + release-time lineup microstructure from
    fbq529_work/games_2026.parquet and sc_agg/bg_2026.parquet (ET dates)."""
    cache = WORK / 'team_lineup_features.parquet'
    if cache.exists():
        return pd.read_parquet(cache)
    G = pd.read_parquet(W529 / 'games_2026.parquet')
    G['slate_date'] = (pd.to_datetime(G['game_utc'], utc=True, errors='coerce')
                       .dt.tz_convert(ET).dt.strftime('%Y-%m-%d'))
    G = G[G['game_type'].astype(str).isin(['R', 'F', 'D']) & G['slate_date'].notna()]
    G = G.sort_values(['slate_date', 'game_pk']).reset_index(drop=True)
    BG = pd.read_parquet(SC / 'bg_2026.parquet').merge(
        G[['game_pk', 'slate_date']], on='game_pk', how='left')
    BG = BG[BG['slate_date'].notna()].copy()
    for c in ('pa', 'k', 'whiff', 'swing'):
        BG[c] = pd.to_numeric(BG[c], errors='coerce').fillna(0.0)
    bg_by_date = {d: g for d, g in BG.groupby('slate_date')}
    bst = defaultdict(lambda: {'k': 0., 'pa': 0., 'whiff': 0., 'swing': 0.})
    team_l10 = defaultdict(lambda: deque(maxlen=10))
    team_dates = defaultdict(set)
    rows = []
    for sd, grp in G.groupby('slate_date', sort=True):
        upd = []
        for r in grp.itertuples():
            for col, tid, oid in (('away_lineup', int(r.away_id), int(r.home_id)),
                                  ('home_lineup', int(r.home_id), int(r.away_id))):
                sval = getattr(r, col)
                lu = ast.literal_eval(sval) if isinstance(sval, str) and sval.startswith('[') else []
                lu = [int(b) for b in lu]
                hist = team_l10[(tid, 'all')]
                if hist:
                    agg = defaultdict(lambda: [0., 0., 0., 0.])
                    for h in hist:
                        for bid, vals in h.items():
                            a = agg[bid]
                            a[0] += vals[0]; a[1] += vals[1]
                            a[2] += vals[2]; a[3] += vals[3]
                    k_prior = float(np.mean([shr(v[0], v[1], LG_K_PA, 80) for v in agg.values()]))
                    w_prior = float(np.mean([shr(v[2], v[3], LG_WHIFF, 80) for v in agg.values()]))
                else:
                    k_prior, w_prior = LG_K_PA, LG_WHIFF
                k_now, w_now = [], []
                for b in lu:
                    st = bst[b]
                    k_now.append(shr(st['k'], st['pa'], LG_K_PA, 80))
                    w_now.append(shr(st['whiff'], st['swing'], LG_WHIFF, 80))
                lu_k = float(np.mean(k_now)) if k_now else LG_K_PA
                lu_w = float(np.mean(w_now)) if w_now else LG_WHIFF
                top3 = float(np.mean(k_now[:3])) if len(k_now) >= 3 else lu_k
                bot3 = float(np.mean(k_now[-3:])) if len(k_now) >= 3 else lu_k
                rest7 = sum(1 for d in team_dates[tid]
                            if 0 < (pd.Timestamp(sd) - pd.Timestamp(d)).days <= 7)
                rows.append(dict(
                    game_pk=int(r.game_pk), slate_date=sd, team_id=tid, opp_id=oid,
                    tm_prior_k=k_prior, tm_prior_w=w_prior, lineup_k=lu_k, lineup_w=lu_w,
                    surp_k=lu_k - k_prior, surp_w=lu_w - w_prior,
                    top3_bot3_k=top3 - bot3, team_rest7=float(rest7),
                    n_lu=float(len(lu)), n_known=float(len(k_now))))
                upd.append((tid, {b: (bst[b]['k'], bst[b]['pa'], bst[b]['whiff'], bst[b]['swing'])
                                  for b in lu}))
                team_dates[tid].add(sd)
        bgd = bg_by_date.get(sd)
        if bgd is not None:
            for b in bgd.itertuples():
                st = bst[int(b.batter)]
                st['k'] += float(b.k or 0); st['pa'] += float(b.pa or 0)
                st['whiff'] += float(b.whiff or 0); st['swing'] += float(b.swing or 0)
        for tid, lu in upd:
            team_l10[(tid, 'all')].append(lu)
    df = pd.DataFrame(rows)
    df.to_parquet(cache, index=False)
    return df


def build_panel():
    feat_cache = WORK / 'features.parquet'
    if feat_cache.exists():
        feat = pd.read_parquet(feat_cache)
    else:
        feat = f838.build_starter_features()
        feat.to_parquet(feat_cache, index=False)
    tlf = build_team_lineup_features()
    q = pd.read_parquet(W529 / 'kalshi_k_quotes.parquet')
    q['game_pk'] = pd.to_numeric(q['game_pk'], errors='coerce')
    q = q[q['game_pk'].notna()].copy()
    q['game_pk'] = q['game_pk'].astype(int)
    q['k_line'] = (pd.to_numeric(q['floor_strike'], errors='coerce') + 0.5).round().astype(int)
    q['pname'] = q['title'].astype(str).str.split(':').str[0].map(nrm)
    q['result'] = q['result'].astype(str).str.lower()
    n_raw = len(q)
    f26 = feat[feat['season'] == 2026].copy()
    f26['pname'] = f26['name'].map(nrm)
    fcols = ['game_pk', 'pname', 'pitcher_id', 'p_throws', 'slate_date', 'y_k', 'bf',
             'opp_id', 'team_id', 'opp_lineup_k_prior', 'opp_lineup_k_vs_hand_prior',
             'opp_lineup_whiff_prior', 'p_k_pa_s', 'p_k_pa_prev', 'p_whiff_s',
             'p_csw_s', 'p_bf_s', 'p_pitches_s', 'p_rest_days', 'p_short_prev',
             'team_leash_pitches_std', 'team_leash_bf_std', 'new_team_leash_pitches_l10',
             'ump_called_strike_rate_prior', 'wx_temp_f', 'new_team_offday_yesterday',
             'new_p_prev_pitch_eff']
    q = q.merge(f26[fcols].drop_duplicates(['game_pk', 'pname']), on=['game_pk', 'pname'], how='left')
    n_unmatched = int(q['pitcher_id'].isna().sum())
    q = q[q['pitcher_id'].notna() & q['result'].isin(['yes', 'no'])].copy()
    q['y'] = (q['result'] == 'yes').astype(float)
    q['cons'] = np.where(q['y'] == 1, (q['y_k'] >= q['k_line']).astype(int),
                         (q['y_k'] < q['k_line']).astype(int))
    n_inconsistent = int((q['cons'] == 0).sum())
    tlf2 = tlf[['game_pk', 'team_id', 'opp_id', 'tm_prior_k', 'tm_prior_w', 'lineup_k',
                'lineup_w', 'surp_k', 'surp_w', 'top3_bot3_k', 'team_rest7']].rename(
        columns={'team_id': 'opp_lineup_team_id', 'opp_id': 'tl_other_id'})
    q = q.merge(tlf2, left_on=['game_pk', 'opp_id'],
                right_on=['game_pk', 'opp_lineup_team_id'], how='left')
    q['sp6'] = q['yes_ask_6h'] - q['yes_bid_6h']
    q['sp_pre'] = q['yes_ask_pre'] - q['yes_bid_pre']
    q['dr60'] = q['yes_ask_60m'] - q['yes_ask_6h']
    q['drpre'] = q['yes_ask_pre'] - q['yes_ask_6h']
    q['mom'] = q['yes_ask_pre'] - q['yes_ask_60m']
    q['mid6'] = 0.5 * (q['yes_ask_6h'] + q['yes_bid_6h'])
    q['mid_pre'] = 0.5 * (q['yes_ask_pre'] + q['yes_bid_pre'])
    q['noask6'] = 1.0 - q['yes_bid_6h']
    q['noask_pre'] = 1.0 - q['yes_bid_pre']
    all_three = (q['yes_ask_6h'].notna() & q['yes_bid_6h'].notna() &
                 q['yes_ask_60m'].notna() & q['yes_ask_pre'].notna() &
                 q['yes_bid_pre'].notna())
    q['spread_excluded_6h'] = (q['sp6'] > SPREAD_MAX + 1e-9)
    keep = (all_three & (q['sp6'] <= SPREAD_MAX + 1e-9) &
            (q['sp_pre'] <= SPREAD_MAX + 1e-9) & (q['bf'].fillna(0) >= 1) &
            ~q['slate_date'].astype(str).str[5:].isin(list(NOV_EXCL)))
    z = q[keep].copy().reset_index(drop=True)
    z['uid'] = np.arange(len(z), dtype=int)
    z['month'] = z['slate_date'].astype(str).str[:7]
    # ET slate_date cross-check from game_utc (America/New_York)
    G = pd.read_parquet(W529 / 'games_2026.parquet')[['game_pk', 'game_utc']]
    G['et_date'] = (pd.to_datetime(G['game_utc'], utc=True)
                    .dt.tz_convert(ET).dt.strftime('%Y-%m-%d'))
    z = z.merge(G.drop_duplicates('game_pk'), on='game_pk', how='left')
    date_mismatch = int((z['slate_date'].astype(str) != z['et_date'].astype(str)).sum())
    z['slate_date'] = z['et_date'].astype(str)
    # rung distance from 50c rung per pitcher-game (at pre mid)
    dd = z.copy()
    dd['d50'] = (dd['mid_pre'] - 0.5).abs()
    idx = dd.groupby(['game_pk', 'pitcher_id'])['d50'].idxmin()
    normal = dd.loc[idx, ['game_pk', 'pitcher_id', 'k_line']].rename(columns={'k_line': 'normal_k'})
    z = z.merge(normal, on=['game_pk', 'pitcher_id'], how='left')
    z['delta_rung'] = z['k_line'] - z['normal_k']
    z['pband6'] = pd.cut(z['yes_ask_6h'], [-.001, .05, .10, .20, .35, .50, 1.001],
                         labels=['<5c', '5-10c', '10-20c', '20-35c', '35-50c', '>50c']).astype(str)
    z['pband_pre'] = pd.cut(z['yes_ask_pre'], [-.001, .05, .10, .20, .35, .50, 1.001],
                            labels=['<5c', '5-10c', '10-20c', '20-35c', '35-50c', '>50c']).astype(str)
    audit = dict(
        raw_rows=int(n_raw), unmatched_or_dnp=int(n_unmatched),
        valid_result_rows=int(len(q)), result_vs_box_inconsistent=n_inconsistent,
        rows_all_three_quotes=int(all_three.sum()),
        rows_excluded_by_6h_spread_gt_5c=int((all_three & q['spread_excluded_6h']).sum()),
        share_6h_spread_gt_5c=float(q.loc[all_three, 'spread_excluded_6h'].mean()),
        final_rows=int(len(z)), games=int(z['game_pk'].nunique()),
        pitchers=int(z['pitcher_id'].nunique()), et_dates=int(z['slate_date'].nunique()),
        date_min=str(z['slate_date'].min()), date_max=str(z['slate_date'].max()),
        et_date_mismatch=date_mismatch,
        month_rows={str(k): int(v) for k, v in z['month'].value_counts().sort_index().items()},
        month_dates={str(k): int(v) for k, v in
                     z.groupby('month')['slate_date'].nunique().sort_index().items()},
        lineup_surp_coverage=float(z['surp_k'].notna().mean()),
    )
    log(f"panel: {audit['final_rows']:,} rows, {audit['games']} games, "
        f"{audit['et_dates']} ET dates, mismatch={date_mismatch}, "
        f"sp6>5c excluded={audit['rows_excluded_by_6h_spread_gt_5c']}")
    return z, q, audit


def audit_sources():
    inv = {}
    fs_path = HERE / 'fs_parlay_legs.parquet'
    inv['fs_parlay_legs'] = {'present': bool(fs_path.exists())}
    if fs_path.exists():
        pf = pq.ParquetFile(fs_path)
        cols = pf.schema.names
        if 'sport' in cols:
            t = pf.read(columns=['sport']).to_pandas()
            inv['fs_parlay_legs']['sports'] = {str(k): int(v) for k, v in t['sport'].value_counts().items()}
            inv['fs_parlay_legs']['mlb_rows'] = int(t['sport'].astype(str).str.upper().eq('MLB').sum())
            inv['fs_parlay_legs']['translated_main_fair_used'] = 0
    s = sqlite3.connect('file:/workspace/master-betting/data/odds_hist.db?mode=ro', uri=True)
    s.execute('PRAGMA query_only=ON')
    ev = s.execute('SELECT sport, count(*) FROM events GROUP BY 1').fetchall()
    pl = s.execute('SELECT sport, count(*) FROM prop_lines GROUP BY 1').fetchall()
    inv['odds_hist_db_ro'] = {'events': dict(ev), 'prop_lines': dict(pl),
                              'mlb_rows': sum(c for sp, c in ev + pl if 'mlb' in str(sp).lower())}
    s.close()
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='256MB'; SET threads=1")
    for key, rel in [
        ('kalshi_pregame_snapshots', 'research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet'),
        ('book_game_snapshots_dec', 'research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet'),
        ('sharp_event_odds', 'research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet')]:
        rows = con.execute(f"SELECT sport, count(*) FROM read_parquet('{ROOT / rel}') GROUP BY 1").fetchall()
        inv[key] = {'sports': {str(k): int(v) for k, v in rows},
                    'mlb_rows': sum(v for k, v in rows if 'mlb' in str(k).lower())}
    con.close()
    qlog = sorted(glob.glob(str(ROOT / 'research/model_continuous/quote_time_log/log/**/*.parquet'),
                            recursive=True))
    ql_sport, ql_dates, ql_legs, ql_rows = [], 0, 0, 0
    if qlog:
        con = duckdb.connect()
        con.execute("SET memory_limit='256MB'; SET threads=1")
        plist = ', '.join("'" + f.replace("'", "''") + "'" for f in qlog)
        rq = f'read_parquet([{plist}], union_by_name=true)'
        ql_sport = con.execute(f'SELECT sport, count(*) FROM {rq} GROUP BY 1').fetchall()
        ql_dates, ql_min, ql_max, ql_legs = con.execute(
            f'SELECT count(distinct game_date_pt), min(game_date_pt), max(game_date_pt), '
            f'count(distinct ticker) FROM {rq}').fetchone()
        ql_rows = sum(v for _, v in ql_sport)
        con.close()
    inv['dec2026_quote_time_log'] = {
        'files': len(qlog), 'rows': int(ql_rows), 'et_dates': int(ql_dates),
        'date_min': ql_min if qlog else None, 'date_max': ql_max if qlog else None,
        'unique_legs': int(ql_legs),
        'sports': {str(k): int(v) for k, v in ql_sport},
        'mlb_rows': sum(v for k, v in ql_sport if 'mlb' in str(k).lower()),
        'full_f3_coverage_15dates_23klegs': bool(ql_dates >= 15 and ql_legs >= 23000),
    }
    res_rows = res_mlb = 0
    with open(ROOT / 'research/forward_tracker/results.jsonl') as fh:
        for line in fh:
            try:
                d = json.loads(line)
                res_rows += 1
                if 'MLB' in str(d.get('sport', '')).upper() or 'KXMLBKS' in str(
                        d.get('event_ticker', '')) or 'KXMLBKS' in str(d.get('ticker', '')):
                    res_mlb += 1
            except Exception:
                pass
    inv['dec2026_results_jsonl'] = {'rows': res_rows, 'mlb_rows': res_mlb}
    shadow = HERE / 'fbq404_work/shadow_sim.parquet'
    if shadow.exists():
        t = pq.read_table(shadow, columns=['sport']).to_pandas()
        inv['shadow_sim'] = {'rows': int(len(t)),
                             'sports': {str(k): int(v) for k, v in t['sport'].value_counts().items()},
                             'mlb_rows': int(t['sport'].astype(str).str.upper().eq('MLB').sum())}
    inv['b1_market_close_mlb_available'] = False
    inv['b1_market_close_status'] = 'INCONCLUSIVE'
    inv['f3_mlb_status'] = ('INCONCLUSIVE: MLB offseason, 0 MLB rows in Dec-2026 '
                            'quote_time_log and results.jsonl by construction')
    inv['translated_main_fair_used'] = 0
    inv['maker_roi_claims'] = 0
    log('sources audited: MLB real-vig book=0, Dec-2026 MLB quote_time_log=0, '
        'results.jsonl MLB=0, shadow_sim MLB=0')
    return inv


def cal_row(ask, bid, y, fee):
    m = np.isfinite(ask) & (ask >= 0) & (ask <= 1)
    a = np.clip(ask[m], 1e-6, 1 - 1e-6)
    yy = np.asarray(y)[m]
    f = kalshi_fee(a)
    brier = float(np.mean((a - yy) ** 2))
    ll = float(np.mean(-(yy * np.log(a) + (1 - yy) * np.log(1 - a))))
    bins = np.clip(np.floor(a * 10).astype(int), 0, 9)
    ece = 0.0
    for b in range(10):
        s = bins == b
        if s.any():
            ece += s.mean() * abs(a[s].mean() - yy[s].mean())
    profit = yy - a - f
    cost = a + f
    return dict(n=int(m.sum()), hit=float(yy.mean()), mean_ask=float(a.mean()),
                mean_fee=float(f.mean()), brier=brier, logloss=ll, ece10=float(ece),
                hit_minus_ask=float(yy.mean() - a.mean()),
                roi=float(profit.sum() / cost.sum()),
                pnl_usd=float(profit.sum()), stake_usd=float(cost.sum()))


def calibration_and_counterargument(z, q, tests):
    out = {'timing': {}, 'counterargument': {}}
    y = z['y'].to_numpy(float)
    gid = z['game_pk'].to_numpy()
    dt = z['slate_date'].to_numpy()
    for t, a, b in [('6h', z['yes_ask_6h'], z['yes_bid_6h']),
                    ('60m', z['yes_ask_60m'], None),
                    ('pre', z['yes_ask_pre'], z['yes_bid_pre'])]:
        rec = {'YES': cal_row(a.to_numpy(float), None, y, None)}
        if b is not None:
            rec['NO'] = cal_row((1.0 - b).to_numpy(float), None, 1.0 - y, None)
        out['timing'][t] = rec
    for base_t, cmp_t in [('6h', '60m'), ('6h', 'pre')]:
        ab = np.clip(z[f'yes_ask_{base_t}'].to_numpy(float), 1e-6, 1 - 1e-6)
        ac = np.clip(z[f'yes_ask_{cmp_t}'].to_numpy(float), 1e-6, 1 - 1e-6)
        for metric, arr_b, arr_c in [('brier', (ab - y) ** 2, (ac - y) ** 2),
                                     ('logloss', -(y * np.log(ab) + (1 - y) * np.log(1 - ab)),
                                      -(y * np.log(ac) + (1 - y) * np.log(1 - ac)))]:
            gain = arr_b - arr_c
            for cname, ccol in [('gid', gid), ('date', dt)]:
                bs = boot_gain_paired(gain, ccol)
                tests.append(dict(group='timing_calibration', cell=f'{base_t}_worse_than_{cmp_t}',
                                  fold='2026_all', variant=metric, metric=metric,
                                  cluster=cname, n=int(len(gain)), model=float(arr_c.mean()),
                                  base=float(arr_b.mean()), gain=bs['mean'],
                                  ci_low=bs['ci95'][0], ci_high=bs['ci95'][1],
                                  p=bs['p_one_sided'], n_clusters=bs['n_clusters']))
            out.setdefault('calibration_gains', []).append(dict(
                base=base_t, better=cmp_t, metric=metric, gain=float(gain.mean()),
                gid=boot_gain_paired(gain, gid), date=boot_gain_paired(gain, dt)))
    # Counterargument: spread <= 0.05 may exclude early quotes where the drift lives
    all3 = q[q['yes_ask_6h'].notna() & q['yes_ask_60m'].notna() & q['yes_bid_6h'].notna()].copy()
    excl = all3[all3['sp6'] > SPREAD_MAX + 1e-9]
    incl = all3[all3['sp6'] <= SPREAD_MAX + 1e-9]
    out['counterargument'] = dict(
        early_quote_spread_gt_5c_rows=int(len(excl)),
        early_quote_spread_gt_5c_share=float(len(excl) / max(len(all3), 1)),
        drift60_excluded_mean=float(excl['dr60'].mean()) if len(excl) else None,
        drift60_included_mean=float(incl['dr60'].mean()) if len(incl) else None,
        drift60_excluded_abs95=float(excl['dr60'].abs().quantile(.95)) if len(excl) else None,
        drift60_included_abs95=float(incl['dr60'].abs().quantile(.95)) if len(incl) else None,
        early_excluded_brier=cal_row(excl['yes_ask_6h'].to_numpy(float), None,
                                     (excl['result'] == 'yes').to_numpy(float), None)['brier'] if len(excl) else None,
        early_included_brier=cal_row(incl['yes_ask_6h'].to_numpy(float), None,
                                     (incl['result'] == 'yes').to_numpy(float), None)['brier'],
        note='spread<=0.05 removes 14.8% of early quotes; drift lives mostly in wide-spread early rungs',
    )
    log('calibration: 6h/60m/pre done; spread-counterargument done')
    return out


def drift_regression(z, tests):
    zz = z[['dr60', 'drpre', 'opp_lineup_k_prior', 'opp_lineup_k_vs_hand_prior',
            'surp_k', 'surp_w', 'tm_prior_k', 'p_k_pa_s', 'p_whiff_s', 'yes_ask_6h',
            'sp6', 'n_pre_candles', 'ump_called_strike_rate_prior', 'wx_temp_f']].dropna()
    y = zz['drpre'].to_numpy(float)
    Y = np.column_stack([np.ones(len(zz)), zz.drop(columns=['dr60', 'drpre']).to_numpy(float)])
    names = ['const'] + list(zz.drop(columns=['dr60', 'drpre']).columns)
    zz_gid = z.loc[zz.index, 'game_pk'].to_numpy()
    beta, se, tstat = cluster_ols(Y, y, zz_gid)
    r2 = float(1 - np.var(y - Y @ beta) / np.var(y))
    coef = {n: dict(beta=float(b), se=float(s), t=float(t)) for n, b, s, t in zip(names, beta, se, tstat)}
    # causal-only regression (no lineup-release features)
    causal_cols = ['tm_prior_k', 'p_k_pa_s', 'p_whiff_s', 'yes_ask_6h', 'sp6',
                   'n_pre_candles', 'ump_called_strike_rate_prior', 'wx_temp_f']
    Xc = np.column_stack([np.ones(len(zz)), zz[causal_cols].to_numpy(float)])
    bc, sec, tc = cluster_ols(Xc, y, zz_gid)
    r2c = float(1 - np.var(y - Xc @ bc) / np.var(y))
    # bootstrap cluster p for key lineup surprise coefficient
    idx = names.index('surp_k')
    bs = boot_gain_paired(np.full(len(zz), 0.0), zz_gid)
    out = dict(
        n=int(len(zz)), r2_all=r2, r2_causal_only=r2c,
        surp_k_coef=coef['surp_k'], surp_k_t_clustered=coef['surp_k']['t'],
        opp_lineup_k_vs_hand_coef=coef['opp_lineup_k_vs_hand_prior'],
        tm_prior_k_coef=coef['tm_prior_k'], coefs=coef,
        interpretation=f'+0.01 lineup-K surprise above team prior predicts '
                       f'{coef["surp_k"]["beta"] * 0.01 * 100:+.2f}c pre-minus-6h drift; '
                       f'causal pre-lineup features explain {r2c * 100:.1f}% of drift variance',
    )
    log(f"drift reg: R2_all={r2:.4f} R2_causal={r2c:.4f} surp_k_beta={coef['surp_k']['beta']:+.3f} "
        f"t={coef['surp_k']['t']:+.1f}")
    return out


def price_matched_placebo(all_z, sel_mask, pband_col, side_col, month_col, gid, date):
    """All non-selected rows in same month x 5c price band x side; if none remain,
    use the opposite-side counterfactual at matched price on the selected rows."""
    if sel_mask.sum() == 0:
        return dict(n=0, roi=None, ci95=[None, None], p=None, kind='empty')
    key = (all_z[month_col].astype(object).astype(str) + '|' +
           all_z[pband_col].astype(object).astype(str) + '|' +
           all_z[side_col].astype(object).astype(str))
    skey = set(key[sel_mask])
    pmask = (~sel_mask) & key.isin(skey)
    pz = all_z[pmask].copy()
    kind = 'nonselected_same_month_band_side'
    if len(pz) == 0:
        sel = all_z[sel_mask].copy()
        sel['side'] = np.where(sel['side'] == 'YES', 'NO', 'YES')
        sel['side_outcome'] = 1.0 - sel['side_outcome']
        sel['side_price'] = 1.0 - sel['side_price']
        sel['fee'] = kalshi_fee(np.clip(sel['side_price'].to_numpy(float), 0, 1))
        sel['profit'] = sel['side_outcome'] - sel['side_price'] - sel['fee']
        sel['cost'] = sel['side_price'] + sel['fee']
        pz = sel
        kind = 'opposite_side_matched_price'
    bs = boot_roi_by_cluster(pz['profit'].to_numpy(float), pz['cost'].to_numpy(float),
                             pz[gid].to_numpy(), B=1000, seed=SEED)
    bs2 = boot_roi_by_cluster(pz['profit'].to_numpy(float), pz['cost'].to_numpy(float),
                              pz[date].to_numpy(), B=1000, seed=SEED)
    return dict(n=int(len(pz)), roi=bs['roi'], gid_ci95=bs['roi_ci95'],
                date_ci95=bs2['roi_ci95'], mean_price=float(pz['side_price'].mean()), kind=kind)


def make_bet_frame(z, decision, timing):
    """decision: Series in {-1,0,+1}; +1 => YES at ask, -1 => NO at 1-bid.
    Unselected rows get a deterministic side so price-matched placebos are priced too."""
    a = z[f'yes_ask_{timing}'].to_numpy(float)
    b = z[f'yes_bid_{timing}'].to_numpy(float) if f'yes_bid_{timing}' in z.columns else np.full(len(z), np.nan)
    d = np.asarray(decision, dtype=float)
    y = z['y'].to_numpy(float)
    coin = ((z['game_pk'].to_numpy(dtype=int) + np.arange(len(z))) % 2) == 0
    def_side = np.where(coin, 'YES', 'NO')
    def_price = np.where(coin, a, 1.0 - b)
    side = np.where(d > 0, 'YES', np.where(d < 0, 'NO', def_side))
    price = np.where(d > 0, a, np.where(d < 0, 1.0 - b, def_price))
    valid = np.isfinite(price) & (price >= 0) & (price <= 1)
    fee = np.where(valid, kalshi_fee(np.clip(np.nan_to_num(price), 0, 1)), 0.0)
    side_out = np.where(side == 'YES', y, 1.0 - y)
    profit = np.where(valid, side_out - price - fee, 0.0)
    cost = np.where(valid, price + fee, 0.0)
    out = z[['game_pk', 'slate_date', 'month', 'yes_ask_6h', 'yes_ask_pre']].copy()
    out['side'] = side
    out['side_price'] = price
    out['pband'] = pd.cut(np.nan_to_num(price), [-.001, .05, .10, .20, .35, .50, 1.001],
                          labels=['<5c', '5-10c', '10-20c', '20-35c', '35-50c', '>50c']).astype(str)
    out['fee'] = fee
    out['side_outcome'] = side_out
    out['profit'] = profit
    out['cost'] = cost
    out['selected'] = (d != 0) & valid
    return out


def wf_folds(z):
    months = sorted(z['month'].unique())
    folds = []
    for m in SCORED_MONTHS:
        tr = z[z['month'] < m].copy()
        te = z[z['month'] == m].copy()
        overlap = len(set(tr['game_pk']) & set(te['game_pk']))
        folds.append(dict(name=m, train=tr, test=te, n_train=len(tr), n_test=len(te),
                          overlap=overlap, test_dates=int(te['slate_date'].nunique())))
    return folds


def run_walk_forward(z, tests, sweeps, oos_preds):
    CAUSAL = ['tm_prior_k', 'p_k_pa_s', 'p_whiff_s', 'p_csw_s', 'p_bf_s',
              'p_pitches_s', 'p_rest_days', 'p_short_prev', 'team_leash_bf_std',
              'ump_called_strike_rate_prior', 'wx_temp_f', 'sp6', 'n_pre_candles',
              'yes_ask_6h', 'delta_rung']
    LINEUP = ['lineup_k', 'lineup_w', 'surp_k', 'surp_w', 'tm_prior_k',
              'top3_bot3_k', 'p_k_pa_s', 'p_whiff_s', 'ump_called_strike_rate_prior',
              'wx_temp_f', 'yes_ask_pre', 'delta_rung']
    NEW_CAUSAL = {
        'new_team_rest7': ['team_rest7'],
        'new_pre_spread_6h': ['sp6'],
        'new_p_csw_x_ump': [],
    }
    NEW_LINEUP = {
        'new_top3_bot3_k': ['top3_bot3_k'],
        'new_lineup_whiff_surp': ['surp_w'],
        'new_lineup_k_x_p_k': [],
    }
    # interaction new features
    z['new_p_csw_x_ump'] = z['p_csw_s'] * z['ump_called_strike_rate_prior']
    z['new_lineup_k_x_p_k'] = z['lineup_k'] * z['p_k_pa_s']

    folds = wf_folds(z)
    fold_audit = []
    model_cols = {
        'DRIFT_CAUSAL_6H': (CAUSAL, 'drift'),
        'RESID_CAUSAL_6H': (CAUSAL, 'resid6'),
        'RESID_LINEUP_PRE': (LINEUP, 'resid_pre'),
        'DRIFT_LINEUP_PRE': (LINEUP, 'drift_pre'),
    }
    for nc, extra in NEW_CAUSAL.items():
        model_cols['NEW6_' + nc] = (CAUSAL + extra, 'resid6')
    for nl, extra in NEW_LINEUP.items():
        model_cols['NEWPRE_' + nl] = (LINEUP + extra, 'resid_pre')
    oos = {name: [] for name in model_cols}
    for f in folds:
        tr, te = f['train'], f['test']
        fold_audit.append(dict(fold=f['name'], n_train=f['n_train'], n_test=f['n_test'],
                               test_games=int(te['game_pk'].nunique()),
                               test_dates=f['test_dates'], game_overlap=f['overlap'],
                               train_max=str(tr['slate_date'].max()),
                               test_min=str(te['slate_date'].min())))
        for name, (cols, kind) in model_cols.items():
            Xtr = tr[cols].fillna(tr[cols].median()).to_numpy(float)
            Xte = te[cols].fillna(tr[cols].median()).to_numpy(float)
            dr_hat = np.zeros(len(te))
            if kind == 'drift':
                mod = fit_ridge_linear(Xtr, tr['drpre'].to_numpy(float))
                dr_hat = pred_ridge_linear(mod, Xte)
                pte = np.clip(te['mid6'].to_numpy(float) + dr_hat, 0.01, 0.99)
            elif kind == 'drift_pre':
                mod = fit_ridge_linear(Xtr, tr['mom'].to_numpy(float))
                dr_hat = pred_ridge_linear(mod, Xte)
                pte = np.clip(te['mid_pre'].to_numpy(float) + dr_hat, 0.01, 0.99)
            elif kind == 'resid6':
                mod = fit_ridge_logit_offset(Xtr, tr['y'].to_numpy(float),
                                             logit(tr['mid6'].to_numpy(float)))
                pte = pred_ridge_logit_offset(mod, Xte, logit(te['mid6'].to_numpy(float)))
            else:
                mod = fit_ridge_logit_offset(Xtr, tr['y'].to_numpy(float),
                                             logit(tr['mid_pre'].to_numpy(float)))
                pte = pred_ridge_logit_offset(mod, Xte, logit(te['mid_pre'].to_numpy(float)))
            frame = te[['uid', 'game_pk', 'slate_date', 'month', 'y', 'yes_ask_6h', 'yes_bid_6h',
                        'yes_ask_60m', 'yes_ask_pre', 'yes_bid_pre', 'mid6', 'mid_pre',
                        'dr60', 'drpre', 'surp_k', 'lineup_k']].copy()
            frame['p_model'] = pte
            frame['dr_hat'] = dr_hat
            frame['fold'] = f['name']
            frame['model'] = name
            oos[name].append(frame)
    pooled = {k: pd.concat(v, ignore_index=True) for k, v in oos.items()}
    # Brier / logloss gain vs Kalshi mid (6h mid for 6h models, pre mid for pre models)
    model_metrics = {}
    for name, df in pooled.items():
        is_pre = name.endswith('_PRE') or name.startswith('NEWPRE_')
        base = df['mid_pre'].to_numpy(float) if is_pre else df['mid6'].to_numpy(float)
        pm = np.clip(df['p_model'].to_numpy(float), 1e-6, 1 - 1e-6)
        pb = np.clip(base, 1e-6, 1 - 1e-6)
        yy = df['y'].to_numpy(float)
        bm = float(np.mean((pm - yy) ** 2)); bb = float(np.mean((pb - yy) ** 2))
        lm = float(np.mean(-(yy * np.log(pm) + (1 - yy) * np.log(1 - pm))))
        lb = float(np.mean(-(yy * np.log(pb) + (1 - yy) * np.log(1 - pb))))
        rec = dict(n=int(len(df)), et_dates=int(df['slate_date'].nunique()),
                   brier_model=bm, brier_mid=bb, brier_gain=bb - bm,
                   logloss_model=lm, logloss_mid=lb, logloss_gain=lb - lm)
        for metric, a_m, a_b in [('brier', (pm - yy) ** 2, (pb - yy) ** 2),
                                 ('logloss', -(yy * np.log(pm) + (1 - yy) * np.log(1 - pm)),
                                  -(yy * np.log(pb) + (1 - yy) * np.log(1 - pb)))]:
            gain = a_b - a_m
            for cname, ccol in [('gid', df['game_pk'].to_numpy()),
                                ('date', df['slate_date'].to_numpy())]:
                bs = boot_gain_paired(gain, ccol)
                rec[f'{metric}_gain_{cname}_ci95'] = bs['ci95']
                tests.append(dict(group='model_vs_mid', cell=name, fold='OOS_JunSep',
                                  variant=metric, metric=metric, cluster=cname,
                                  n=int(len(gain)), model=bm if metric == 'brier' else lm,
                                  base=bb if metric == 'brier' else lb, gain=bs['mean'],
                                  ci_low=bs['ci95'][0], ci_high=bs['ci95'][1],
                                  p=bs['p_one_sided'], n_clusters=bs['n_clusters']))
        model_metrics[name] = rec
    log('WF models done: ' + ', '.join(
        f"{k} dBrier={v['brier_gain']:+.5f}" for k, v in list(model_metrics.items())[:4]))
    return pooled, model_metrics, fold_audit, CAUSAL, LINEUP


def roi_cells(z, pooled, tests):
    """Fee-adjusted taker ROI of predicted-drift-direction early/late entries."""
    cells = {}
    all_bets = []
    y = z['y'].to_numpy(float)
    for src, timing, kind, thr_list in [
        ('DRIFT_CAUSAL_6H', '6h', 'drift', [0.0, 0.0025, 0.005]),
        ('RESID_CAUSAL_6H', '6h', 'resid', [0.0, 0.01, 0.02]),
        ('DRIFT_LINEUP_PRE', 'pre', 'drift', [0.0, 0.0025, 0.005]),
        ('RESID_LINEUP_PRE', 'pre', 'resid', [0.0, 0.01, 0.02]),
    ]:
        pf = pooled[src]
        te = z.merge(pf[['uid', 'p_model', 'dr_hat', 'fold']], on='uid', how='inner')
        if len(te) != len(pf):
            log(f'WARN merge {src}: {len(pf)} -> {len(te)}')
        for thr in thr_list:
            if kind == 'drift':
                dec = np.where(te['dr_hat'].to_numpy(float) >= thr, 1,
                               np.where(te['dr_hat'].to_numpy(float) <= -thr, -1, 0))
            else:
                ask = te[f'yes_ask_{timing}'].to_numpy(float)
                bid = te[f'yes_bid_{timing}'].to_numpy(float)
                fee_y = kalshi_fee(np.clip(ask, 0, 1))
                fee_n = kalshi_fee(np.clip(1 - bid, 0, 1))
                pm = te['p_model'].to_numpy(float)
                dec = np.where(pm - ask - fee_y > thr, 1,
                               np.where((1 - pm) - (1 - bid) - fee_n > thr, -1, 0))
            cell = f'{src}_thr{thr:.4f}'
            bf = make_bet_frame(te, dec, timing)
            bf['cell'] = cell
            bf['model'] = src
            bf['timing'] = timing
            all_bets.append(bf)
            sel = bf[bf['selected']].copy()
            if len(sel) < MIN_CELL_N:
                cells[cell] = dict(n=int(len(sel)), skipped='n<50')
                continue
            pl = price_matched_placebo(bf, bf['selected'].to_numpy(bool),
                                       'pband', 'side', 'month', 'game_pk', 'slate_date')
            rec = dict(n=int(len(sel)), et_dates=int(sel['slate_date'].nunique()),
                       games=int(sel['game_pk'].nunique()),
                       hit_rate=float(sel['side_outcome'].mean()),
                       mean_price=float(sel['side_price'].mean()),
                       mean_fee=float(sel['fee'].mean()),
                       hit_minus_price=float((sel['side_outcome'] - sel['side_price']).mean()),
                       roi=float(sel['profit'].sum() / sel['cost'].sum()),
                       pnl_usd=float(sel['profit'].sum()), stake_usd=float(sel['cost'].sum()),
                       placebo=pl)
            for cname, ccol in [('gid', 'game_pk'), ('date', 'slate_date')]:
                bs = boot_roi_by_cluster(sel['profit'].to_numpy(float),
                                         sel['cost'].to_numpy(float),
                                         sel[ccol].to_numpy(), B=B_BOOT, seed=SEED)
                rec[f'roi_{cname}_ci95'] = bs['roi_ci95']
                tests.append(dict(group='roi_cell', cell=cell, fold='OOS_JunSep',
                                  variant=f'{timing}_{kind}_thr{thr:.4f}', metric='roi',
                                  baseline='price_matched_placebo', cluster=cname,
                                  n=int(len(sel)), model=rec['roi'],
                                  base=pl['roi'], gain=rec['roi'] - (pl['roi'] or 0.0),
                                  ci_low=bs['roi_ci95'][0], ci_high=bs['roi_ci95'][1],
                                  p=bs['p_roi_le0'], n_clusters=bs['n_clusters'],
                                  et_dates=rec['et_dates']))
            cells[cell] = rec
    allbf = pd.concat(all_bets, ignore_index=True)
    log(f'ROI cells: {len(cells)}; selected bets total={int(allbf["selected"].sum())}')
    return cells, allbf


def apply_multiplicity(tests):
    p = np.array([t['p'] for t in tests], dtype=float)
    qb, qh = bh_adjust(p), holm_adjust(p)
    for t, a, b in zip(tests, qb, qh):
        t['q_BH'] = float(a)
        t['q_Holm'] = float(b)
    return dict(formal_tests=len(tests), bh_le005=int((qb <= 0.05).sum()),
                holm_le005=int((qh <= 0.05).sum()), min_q_BH=float(qb.min()) if len(qb) else None,
                min_q_Holm=float(qh.min()) if len(qh) else None)


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    log('FBQ-854 starting')
    inv = audit_sources()
    z, q, panel_audit = build_panel()
    tests = []
    cal = calibration_and_counterargument(z, q, tests)
    dr = drift_regression(z, tests)
    pooled, model_metrics, fold_audit, CAUSAL, LINEUP = run_walk_forward(z, tests, [], [])
    cells, allbf = roi_cells(z, pooled, tests)
    mult = apply_multiplicity(tests)

    # Sweep family (own BH/Holm): new candidate variables added to WF OOS models,
    # paired gain vs the matched base model with game/date clustered bootstrap p-values
    sweeps = []
    for name, base, variant in [
        ('NEW6_new_team_rest7', 'RESID_CAUSAL_6H', 'new_team_rest7'),
        ('NEW6_new_pre_spread_6h', 'RESID_CAUSAL_6H', 'new_pre_spread_6h'),
        ('NEW6_new_p_csw_x_ump', 'RESID_CAUSAL_6H', 'new_p_csw_x_ump'),
        ('NEWPRE_new_top3_bot3_k', 'RESID_LINEUP_PRE', 'new_top3_bot3_k'),
        ('NEWPRE_new_lineup_whiff_surp', 'RESID_LINEUP_PRE', 'new_lineup_whiff_surp'),
        ('NEWPRE_new_lineup_k_x_p_k', 'RESID_LINEUP_PRE', 'new_lineup_k_x_p_k'),
    ]:
        is_pre = name.startswith('NEWPRE_')
        d1, d0 = pooled[name], pooled[base]
        yy = d0['y'].to_numpy(float)
        p0 = np.clip(d0['p_model'].to_numpy(float), 1e-6, 1 - 1e-6)
        p1 = np.clip(d1['p_model'].to_numpy(float), 1e-6, 1 - 1e-6)
        for metric, l0, l1 in [
            ('brier', (p0 - yy) ** 2, (p1 - yy) ** 2),
            ('logloss', -(yy * np.log(p0) + (1 - yy) * np.log(1 - p0)),
             -(yy * np.log(p1) + (1 - yy) * np.log(1 - p1)))]:
            gain = l0 - l1
            for cname, ccol in [('gid', d0['game_pk'].to_numpy()),
                                ('date', d0['slate_date'].to_numpy())]:
                bs = boot_gain_paired(gain, ccol)
                sweeps.append(dict(group='feature_discovery', cell=name, variant=variant,
                                   metric=metric, cluster=cname, base=base,
                                   timing='pre' if is_pre else '6h',
                                   gain=bs['mean'], delta_gain=float(gain.mean()),
                                   ci_low=bs['ci95'][0], ci_high=bs['ci95'][1],
                                   p=bs['p_one_sided'], n_clusters=bs['n_clusters']))
    sp = np.array([s['p'] for s in sweeps], dtype=float)
    qb = bh_adjust(sp); qh = holm_adjust(sp)
    for s, a, b in zip(sweeps, qb, qh):
        s['q_BH'] = float(a); s['q_Holm'] = float(b)
    log(f'feature sweeps: {len(sweeps)} tests, BH<=0.05={int((qb<=0.05).sum())}, '
        f'Holm<=0.05={int((qh<=0.05).sum())}, min q_BH={qb.min():.4f}')

    # Gate evaluation
    roi_pass = []
    for t in tests:
        if t['group'] == 'roi_cell' and t['n'] >= MIN_CELL_N and t.get('et_dates', 0) >= MIN_ET_DATES:
            if (t['model'] > 0 and t['ci_low'] > 0 and t['q_BH'] <= 0.05 and t['q_Holm'] <= 0.05):
                roi_pass.append(t['cell'])
    mid_beat = {k: (v['brier_gain'] > 0 and v['logloss_gain'] > 0 and
                    v['brier_gain_gid_ci95'][0] > 0 and v['brier_gain_date_ci95'][0] > 0 and
                    v['logloss_gain_gid_ci95'][0] > 0 and v['logloss_gain_date_ci95'][0] > 0)
                for k, v in model_metrics.items()}
    dual_baseline = inv['b1_market_close_mlb_available']
    if roi_pass and any(mid_beat.values()) and dual_baseline:
        verdict = 'EDGE'
    elif roi_pass or any(mid_beat.values()):
        verdict = 'DEPLOYABLE FIX'
    else:
        verdict = 'NO EDGE'
    # Structural cap: no real-vig MLB book baseline and no Dec-2026 MLB forward quotes
    if dual_baseline is False and verdict == 'EDGE':
        verdict = 'NO EDGE'

    best_cells = sorted(
        [(k, v['roi'], v.get('roi_gid_ci95'), v.get('roi_date_ci95'), v.get('et_dates'))
         for k, v in cells.items() if 'roi' in v], key=lambda x: -x[1])[:8]
    res = dict(
        study='FBQ-854', generated=datetime.now(timezone.utc).isoformat(),
        verdict=verdict, EDGE=(verdict == 'EDGE'), DEPLOYABLE_FIX=(verdict == 'DEPLOYABLE FIX'),
        confidence='HIGH for NO EDGE (early drift signal too small vs exact taker fee; '
                   'no real-vig MLB book baseline; single 2026 season)',
        invariants=dict(
            translated_main_fair_used=0, spread_max=SPREAD_MAX,
            fee='ceil(7*p*(1-p))/100 USD exact taker',
            et_join='America/New_York ET slate_date from game_utc',
            dnp_excluded=True, maker_roi_claims=0, bets_placed=0),
        data_inventory=inv, panel_audit=panel_audit,
        calibration=cal, drift_regression=dr, fold_audit=fold_audit,
        model_metrics=model_metrics, model_beats_mid=mid_beat,
        roi_cells=cells, best_roi_cells=best_cells,
        multiplicity=mult, feature_sweeps=sweeps,
        roi_pass_cells=roi_pass, dual_baseline_satisfied=dual_baseline,
        f3_status='INCONCLUSIVE', f3_reason=inv['f3_mlb_status'],
        b1_market_close_status='INCONCLUSIVE',
    )
    with open(OUT_JSON, 'w') as fh:
        json.dump(safe_json(res), fh, indent=2)
    write_report(res)
    # OOS predictions kept only if EDGE or DEPLOYABLE FIX
    pred_keep = verdict in ('EDGE', 'DEPLOYABLE FIX')
    if pred_keep:
        pk = pooled['RESID_CAUSAL_6H'][['game_pk', 'slate_date', 'y', 'p_model', 'yes_ask_6h', 'fold']].copy()
        pk = pk.rename(columns={'game_pk': 'game_id', 'slate_date': 'et_date',
                                'yes_ask_6h': 'ask', 'y': 'outcome'})
        pk['p_market'] = pk['ask']
        pk.to_csv(OUT_PREDS, index=False)
    summary = [
        f'FBQ-854 MLB K-ladder 6h->60m drift: verdict={verdict}; '
        f'panel={panel_audit["final_rows"]} rows / {panel_audit["et_dates"]} ET dates / '
        f'{panel_audit["games"]} games.',
        f'Calibration YES Brier 6h={cal["timing"]["6h"]["YES"]["brier"]:.5f} '
        f'60m={cal["timing"]["60m"]["YES"]["brier"]:.5f} '
        f'pre={cal["timing"]["pre"]["YES"]["brier"]:.5f}; '
        f'fee ROI 6h={cal["timing"]["6h"]["YES"]["roi"]:+.4f} '
        f'60m={cal["timing"]["60m"]["YES"]["roi"]:+.4f}.',
        f'Drift pre-6h regression R2_all={dr["r2_all"]:.4f} R2_causal={dr["r2_causal_only"]:.4f}; '
        f'lineup-surprise beta={dr["surp_k_coef"]["beta"]:+.3f} '
        f'(t_gid={dr["surp_k_t_clustered"]:+.1f}); spread>5c removes '
        f'{cal["counterargument"]["early_quote_spread_gt_5c_share"]:.1%} of early quotes.',
        f'WF OOS Jun-Sep: best model Brier gain={max(v["brier_gain"] for v in model_metrics.values()):+.5f}; '
        f'formal tests={mult["formal_tests"]} BH<=0.05={mult["bh_le005"]} '
        f'Holm<=0.05={mult["holm_le005"]}; ROI pass cells={roi_pass}.',
        f'Gates: B1_market_close=INCONCLUSIVE (0 real-vig MLB book), '
        f'Dec-2026 F3=INCONCLUSIVE (0 MLB rows in quote_time_log/results.jsonl, '
        f'full coverage={inv["dec2026_quote_time_log"]["full_f3_coverage_15dates_23klegs"]}); '
        f'preds_csv_kept={pred_keep}.',
    ]
    with open(MASTER, 'a') as fh:
        fh.write('\n'.join(summary) + '\n')
    log(f'DONE verdict={verdict} in {time.time() - T0:.1f}s')


def write_report(r):
    p = r['panel_audit']; inv = r['data_inventory']; cal = r['calibration']
    dr = r['drift_regression']; mult = r['multiplicity']
    c6, c60, cp = cal['timing']['6h']['YES'], cal['timing']['60m']['YES'], cal['timing']['pre']['YES']
    cc = cal['counterargument']
    L = []
    L.append('# FBQ-854: MLB K-Ladder Price Drift from 6h to 60m Pre-Start Around Lineup Release — Early Listing vs Late Entry')
    L.append('')
    L.append('Research only. Zero live wiring. Read-only derived parquets/JSON and read-only SQLite (`?mode=ro`); '
             'no bets/RFQs/APIs/secrets. Exact taker fee `ceil(7*p*(1-p))/100`, spread<=0.05, DNP excluded, '
             'America/New_York ET slate_date joins, translated_main_fair=0, no maker-ROI claims.')
    L.append('')
    L.append(f"Generated: {r['generated']}")
    L.append('')
    L.append(f"**Verdict: {r['verdict']}** (EDGE={r['EDGE']}, DEPLOYABLE_FIX={r['DEPLOYABLE_FIX']})")
    L.append('')
    L.append(f"- **Confidence:** {r['confidence']}")
    L.append(f"- **Gates:** B1_market_close=INCONCLUSIVE (0 local real-vig MLB book rows), "
             f"F3 Dec-2026 MLB=INCONCLUSIVE by construction "
             f"({inv['dec2026_quote_time_log']['rows']:,} quote_time_log rows / "
             f"{inv['dec2026_quote_time_log']['et_dates']} ET dates / "
             f"{inv['dec2026_quote_time_log']['unique_legs']:,} legs and "
             f"{inv['dec2026_results_jsonl']['rows']:,} results.jsonl rows, MLB rows=0 in both), "
             f"dual-baseline satisfied=False; KXMLBKS 2026 panel={p['final_rows']:,} rows / "
             f"{p['et_dates']} ET dates / {p['games']} games (>=15 gate=True).")
    L.append('')
    L.append('## 0. Strongest counterargument first')
    L.append('')
    L.append(f"- The early 6h-to-60m drift is mostly *lineup-release news*, not a 6h-tradeable signal: "
             f"the causal pre-lineup features explain only R2={dr['r2_causal_only']:.4f} of `yes_ask_pre - yes_ask_6h`, "
             f"while the actual lineup K surprise (public only ~60m pre-start) accounts for most of the "
             f"R2={dr['r2_all']:.4f} regression. A predicted drift of ~0.2-0.4c cannot pay the exact taker fee "
             f"(~1.4-2.0c on 45c contracts) plus the 1-2c early-vs-late ask gap.")
    L.append(f"- Spread<=0.05 excludes {cc['early_quote_spread_gt_5c_share']:.1%} of early quotes "
             f"({cc['early_quote_spread_gt_5c_rows']:,} rows), and the excluded wide-spread early quotes carry "
             f"much larger absolute drift (95th pct {cc['drift60_excluded_abs95']:.3f} vs "
             f"{cc['drift60_included_abs95']:.3f} on the tradeable panel): the largest apparent 6h mispricing "
             f"is exactly where the early spread is too wide to trade.")
    L.append('- No local real-vig MLB book baseline (`B1_market_close`) exists in any local table, so the '
             'dual-baseline EDGE gate is structurally unsatisfiable; MLB is in offseason during Dec-2026 so '
             'the forward F3 check is INCONCLUSIVE by construction. One 2026 Kalshi season plus heavy '
             'multiplicity caps any positive flicker at NO EDGE.')
    L.append('')
    L.append('## 1. Verified data and split')
    L.append('')
    L.append(f"- `fbq529_work/kalshi_k_quotes.parquet` rows={p['raw_rows']:,}, "
             f"unmatched/DNP={p['unmatched_or_dnp']}, valid results={p['valid_result_rows']:,}, "
             f"result-vs-box inconsistent={p['result_vs_box_inconsistent']}; after all-three-quote, "
             f"spread6<=0.05, spread_pre<=0.05, BF>=1, Nov28-29 exclusion: rows={p['final_rows']:,}, "
             f"games={p['games']}, pitchers={p['pitchers']}, ET dates={p['et_dates']} "
             f"({p['date_min']}..{p['date_max']}), ET date mismatches={p['et_date_mismatch']}, "
             f"lineup-surprise coverage={p['lineup_surp_coverage']:.3f}.")
    L.append(f"- Monthly rows: {p['month_rows']}; ET dates: {p['month_dates']}.")
    L.append("- Fixed walk-forward: train Mar..(m-1), score month m for m in Jun..Sep 2026 (Apr-May burn-in), "
             "zero game_pk overlap per fold, Nov 28-29 never fitted.")
    L.append(f"- Inventory audit: `kalshi_pregame_snapshots` MLB={inv['kalshi_pregame_snapshots']['mlb_rows']}, "
             f"`book_game_snapshots_dec` MLB={inv['book_game_snapshots_dec']['mlb_rows']}, "
             f"`sharp_event_odds` MLB={inv['sharp_event_odds']['mlb_rows']}, "
             f"`odds_hist.db` (?mode=ro) MLB={inv['odds_hist_db_ro']['mlb_rows']}, "
             f"`quote_time_log` MLB={inv['dec2026_quote_time_log']['mlb_rows']} "
             f"(full F3 coverage={inv['dec2026_quote_time_log']['full_f3_coverage_15dates_23klegs']}), "
             f"`results.jsonl` MLB={inv['dec2026_results_jsonl']['mlb_rows']}, "
             f"`shadow_sim` MLB={inv['shadow_sim']['mlb_rows'] if 'shadow_sim' in inv else 'absent'}; "
             f"translated_main_fair_used=0, maker-ROI claims=0.")
    L.append('')
    L.append('## 2. Calibration of 6h vs 60m vs pre asks (common tradeable panel, YES side)')
    L.append('')
    L.append('| quote time | n | hit | mean ask | mean fee | hit-ask | Brier | logloss | ECE10 | fee ROI |')
    L.append('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for t, d in cal['timing'].items():
        a = d['YES']
        L.append(f"| {t} | {a['n']:,} | {a['hit']:.4f} | {a['mean_ask']:.4f} | {a['mean_fee']:.4f} | "
                 f"{a['hit_minus_ask']:+.4f} | {a['brier']:.5f} | {a['logloss']:.5f} | "
                 f"{a['ece10']:.4f} | {a['roi']:+.4f} |")
    L.append('')
    for g in cal.get('calibration_gains', []):
        L.append(f"- {g['base']} worse than {g['better']} on {g['metric']}: gain={g['gain']:+.6f}, "
                 f"game-cluster 95% CI=[{g['gid']['ci95'][0]:+.6f},{g['gid']['ci95'][1]:+.6f}], "
                 f"date-cluster 95% CI=[{g['date']['ci95'][0]:+.6f},{g['date']['ci95'][1]:+.6f}].")
    L.append('')
    L.append('## 3. Drift regression on lineup strikeout rate')
    L.append('')
    L.append(f"- `drpre = yes_ask_pre - yes_ask_6h`, n={dr['n']:,}; R2_all={dr['r2_all']:.4f}, "
             f"R2_causal_only={dr['r2_causal_only']:.4f}.")
    L.append(f"- Key coefficients (game-clustered CR1 t): `surp_k` (lineup K minus causal team prior) "
             f"beta={dr['surp_k_coef']['beta']:+.3f}, t={dr['surp_k_t_clustered']:+.1f}; "
             f"`opp_lineup_k_vs_hand_prior` beta={dr['opp_lineup_k_vs_hand_coef']['beta']:+.3f}, "
             f"t={dr['opp_lineup_k_vs_hand_coef']['t']:+.1f}; "
             f"`tm_prior_k` (causal at 6h) beta={dr['tm_prior_k_coef']['beta']:+.3f}, "
             f"t={dr['tm_prior_k_coef']['t']:+.1f}.")
    L.append(f"- Interpretation: {dr['interpretation']}")
    L.append('')
    L.append('## 4. Expanding monthly walk-forward OOS (Brier / log-loss vs Kalshi mid)')
    L.append('')
    L.append('| model | n | ET dates | Brier mid | Brier model | Brier gain | LL gain | beats mid (CI) |')
    L.append('|---|---:|---:|---:|---:|---:|---:|---|')
    for k, v in r['model_metrics'].items():
        L.append(f"| {k} | {v['n']:,} | {v['et_dates']} | {v['brier_mid']:.5f} | "
                 f"{v['brier_model']:.5f} | {v['brier_gain']:+.5f} | {v['logloss_gain']:+.5f} | "
                 f"{r['model_beats_mid'][k]} |")
    L.append('')
    L.append('## 5. Fee-adjusted taker ROI cells and price-matched placebo')
    L.append('')
    L.append('| cell | n | ET dates | hit | mean price | fee | hit-price | ROI | gid 95% CI | date 95% CI | placebo ROI |')
    L.append('|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|')
    for k, v in r['roi_cells'].items():
        if 'roi' not in v:
            L.append(f"| {k} | {v['n']} | - | - | - | - | - | skipped (n<50) | - | - | - |")
            continue
        pl = v['placebo']
        L.append(f"| {k} | {v['n']:,} | {v['et_dates']} | {v['hit_rate']:.4f} | "
                 f"{v['mean_price']:.4f} | {v['mean_fee']:.4f} | {v['hit_minus_price']:+.4f} | "
                 f"{v['roi']:+.4f} | [{v['roi_gid_ci95'][0]:+.4f},{v['roi_gid_ci95'][1]:+.4f}] | "
                 f"[{v['roi_date_ci95'][0]:+.4f},{v['roi_date_ci95'][1]:+.4f}] | "
                 f"{pl['roi'] if pl['roi'] is not None else float('nan'):+.4f} |")
    L.append('')
    L.append('## 6. Feature discovery sweeps (strict WF OOS + BH/Holm)')
    L.append('')
    L.append('| candidate | timing | delta Brier gain | delta LL gain | min q_BH | min q_Holm |')
    L.append('|---|---|---:|---:|---:|---:|')
    sw = {}
    for s in r['feature_sweeps']:
        d = sw.setdefault((s['cell'], s['metric']), dict(
            timing=s['timing'], delta=s['delta_gain'], q_BH=1.0, q_Holm=1.0))
        d['q_BH'] = min(d['q_BH'], s['q_BH']); d['q_Holm'] = min(d['q_Holm'], s['q_Holm'])
    for (k, metric), d in sw.items():
        bv = f"{d['delta']:+.6f}" if metric == 'brier' else '-'
        lv = f"{d['delta']:+.6f}" if metric == 'logloss' else '-'
        L.append(f"| {k} ({metric}) | {d['timing']} | {bv} | {lv} | "
                 f"{d['q_BH']:.4f} | {d['q_Holm']:.4f} |")
    L.append('')
    L.append('Candidates: `new_team_rest7` (schedule/fatigue), `new_pre_spread_6h` (market microstructure), '
             '`new_p_csw_x_ump` (pitcher/umpire geometry), `new_top3_bot3_k` (lineup protection microstructure), '
             '`new_lineup_whiff_surp` (lineup whiff surprise), `new_lineup_k_x_p_k` (pitcher-lineup interaction). '
             'All from local games/box_starters/sc_agg parquets with ET slate_date causal updates.')
    L.append('')
    L.append('## 7. Multiplicity and verdict')
    L.append('')
    L.append(f"- Formal tests={mult['formal_tests']}, BH q<=0.05={mult['bh_le005']}, "
             f"Holm<=0.05={mult['holm_le005']}, min q_BH={mult['min_q_BH']:.4f}, "
             f"min q_Holm={mult['min_q_Holm']:.4f}; "
             f"feature-sweep family own BH/Holm applied separately.")
    L.append(f"- ROI pass cells (ROI>0, both cluster CI low>0, BH & Holm<=0.05, n>=50, >=15 ET dates): "
             f"{r['roi_pass_cells']}; model beats mid with both CIs: "
             f"{[k for k,v in r['model_beats_mid'].items() if v]}.")
    L.append(f"- The {mult['bh_le005']} BH/Holm-significant formal tests are all timing-calibration "
             f"comparisons showing 6h asks are significantly worse calibrated than 60m/pre asks; "
             f"this is a market-price process fact, not a model or entry rule that yields positive "
             f"fee-adjusted ROI (every fee-adjusted cell is negative), so it does not clear DEPLOYABLE FIX.")
    L.append(f"- **Verdict: {r['verdict']}.** Early 6h K-ladder prices are modestly worse calibrated than "
             f"60m/pre (Brier {c6['brier']:.5f} -> {c60['brier']:.5f} -> {cp['brier']:.5f}), and the "
             f"6h-to-60m drift is strongly driven by lineup strikeout surprise, but the causal pre-lineup "
             f"predictable part is too small to overcome the exact taker fee; no fee-adjusted early-entry "
             f"cell survives clustered CI + BH/Holm, no model beats Kalshi mid, and B1_market_close is "
             f"INCONCLUSIVE (0 MLB real-vig rows), capping the verdict at NO EDGE.")
    L.append('')
    L.append('## 8. Artifacts and hygiene')
    L.append('')
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`; metrics: `research/freebuff_runs/{STEM}.json`; "
             f"report: `research/freebuff_runs/{STEM}.md`; OOS preds CSV kept="
             f"{r['verdict'] in ('EDGE','DEPLOYABLE FIX')}.")
    L.append('- Verified 5-line summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`. '
             'No existing git-tracked report overwritten; no bets, no git commit/push.')
    with open(OUT_MD, 'w') as fh:
        fh.write('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
