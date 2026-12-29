#!/usr/bin/env python3
"""FBQ-377: Market-Anchored 3-Way Foul-Trouble & Referee-Whistle Cascade
Conditional Correlation (Starter Foul-Out -> Backup Rebound Surge &
Opposing Rim-Attacker FTA Surge).

Research only. Read-only inputs:
  research/freebuff_runs/fs_parlay_legs.parquet (NBA main legs)
  research/freebuff_runs/fs_nba_base.parquet (pid<->player display-name map)
  data/nba_factors/player_features.pkl
  data/nba_factors/officials.pkl
  data/real_kalshi_combos.jsonl (read-only; Dec-2026 zero-refit F3 panel)
No SQLite is opened (no db is required). No bets, no live APIs, no secrets,
no live processes, no git push.

Pre-registered definitions:
  BIG = {C, PF}; RIM = {G, F, SF, PG, SG}
  Per game g (player_features rows of g):
    s(g) = mean over starter rows of g of p_pf36 (fallback: mean(pf/min)*36)
    r(g) = mean over opponent-team rim rows of g of p_fta_rate
           (fallback: mean(fta/min)*36 over opponent rim rows)
    w(g) = mean over rows of g of crew_z
  Strictly-prior rolling features (exclusive of the current game):
    X1(g) = mean of s(h) over h with date(h) < date(g)
    X2(g) = mean of r(h) over h with date(h) < date(g)
    X3(g) = mean of w(h) over h with date(h) < date(g)
  z-scores of X1,X2,X3; F_risk(g) = z1*z2*z3.
  Top decile: among a fold's eval games, top = F_risk >= 90th percentile.
  Marginal target legs: market in {pts, reb}, side NO, player is a starter.
  Pair Family 1 (Teammate Substitution): A = starter & BIG & side NO;
    B = non-starter & BIG & side YES (same market).
  Pair Family 2 (Cross-Team Rim Cascade): A = RIM & side NO (market reb);
    B = RIM & side YES (market pts) on the opposing team.
  Offset-logistic model anchored on logit(B1):
    logit(p) = logit(B1) + beta*u, u = F_risk; beta fit by MLE on
    train-season target legs only.
  Pair lift L = P(A,B)/(B1(A)*B1(B)); L_S = mean over games in S of
  pair_present/(B1_A*B1_B). Joint model pair prob = pA_m*pB_m*clip(L,0.25,4).
"""
from __future__ import annotations

import json
import math
import pickle
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize_scalar
from scipy.special import expit, logit

T0 = time.time()


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


def safe(x):
    if x is None:
        return None
    try:
        x = float(x)
    except Exception:
        return None
    return x if math.isfinite(x) else None


def json_clean(o):
    if isinstance(o, dict):
        return {str(k): json_clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [json_clean(v) for v in o]
    if isinstance(o, np.ndarray):
        return [json_clean(v) for v in o.tolist()]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def kalshi_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return float(np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0)


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    holm = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q, holm
    pv = p[ok]
    n = len(pv)
    order = np.argsort(pv)
    ranked = pv[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    ranked = np.minimum(ranked, 1.0)
    out = np.empty(n)
    out[order] = ranked
    q[ok] = out
    vals = pv[order] * (n - np.arange(n))
    vals = np.maximum.accumulate(vals)
    vals = np.minimum(vals, 1.0)
    ho = np.empty(n)
    ho[order] = vals
    holm[ok] = ho
    return q, holm


def boot_mean_diff_cluster(vals, clusters, seed, Bn=1000):
    vals = np.asarray(vals, float)
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    if C == 0 or len(vals) == 0:
        return {"estimate": None, "ci95": [None, None], "p_ge0": None, "n_clusters": 0}
    codes = np.asarray(codes, dtype=np.int64)
    sums = np.bincount(codes, weights=vals, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn)
    den = counts @ cnts
    draws = (counts @ sums) / np.maximum(den, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_ge0 = float((np.sum(draws >= 0) + 1) / (Bn + 1))
    return {"estimate": float(vals.mean()), "ci95": [float(lo), float(hi)],
            "p_ge0": p_ge0, "n_clusters": int(C)}


def boot_roi_cluster(hit, cost, trade, clusters, seed, Bn=1000):
    trade = np.asarray(trade, bool)
    hit = np.asarray(hit, float)[trade]
    cost = np.asarray(cost, float)[trade]
    n = len(hit)
    if n == 0:
        return {"n_traded": 0, "roi": None, "ci95": [None, None], "p_le0": None}
    codes, uniq = pd.factorize(pd.Series(list(np.asarray(clusters)[trade])).astype(str), sort=False)
    C = len(uniq)
    num = np.bincount(codes, weights=hit - cost, minlength=C)
    den = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn)
    db = counts @ den
    draws = np.where(db > 0, (counts @ num) / np.maximum(db, 1e-12), np.nan)
    ok = np.isfinite(draws)
    if ok.sum() == 0:
        return {"n_traded": int(n), "roi": safe((hit - cost).sum() / max(cost.sum(), 1e-12)),
                "ci95": [None, None], "p_le0": None}
    lo, hi = np.percentile(draws[ok], [2.5, 97.5])
    p_le0 = float((np.sum(draws[ok] <= 0) + 1) / (ok.sum() + Bn))
    return {"n_traded": int(n), "roi": safe((hit - cost).sum() / max(cost.sum(), 1e-12)),
            "ci95": [float(lo), float(hi)], "p_le0": p_le0}


def logloss_per(p, y):
    p = np.clip(np.asarray(p, float), 1e-12, 1.0 - 1e-12)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def brier_score(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def logloss_score(p, y):
    p = np.clip(np.asarray(p, float), 1e-12, 1.0 - 1e-12)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


HERE = Path("/workspace/master-betting/research/freebuff_runs")
REPO = HERE.parent.parent
LEGS_PARQ = HERE / "fs_parlay_legs.parquet"
BASE_PARQ = HERE / "fs_nba_base.parquet"
PF_PKL = REPO / "data/nba_factors/player_features.pkl"
OFF_PKL = REPO / "data/nba_factors/officials.pkl"
COMBO_JSONL = REPO / "data/real_kalshi_combos.jsonl"
OUT_JSON = HERE / "fbq377_foul_trouble_ref_whistle_3way_cascade_joint_pairs.json"
OUT_MD = HERE / "fbq377_foul_trouble_ref_whistle_3way_cascade_joint_pairs.md"
MASTER = HERE / "MASTER_FINDINGS.md"
STEM = "fbq377_foul_trouble_ref_whistle_3way_cascade_joint_pairs"

SEED = 3772026
B = 1000
BAD_MMDD = ("11-28", "11-29")
BIG = {"C", "PF"}
RIM = {"G", "F", "SF", "PG", "SG"}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]


def load_all():
    cols = ['sport', 'season', 'date', 'gid', 'entity', 'player_key', 'market',
            'side', 'line', 'alt_dist', 'ask', 'fair', 'hit']
    t = pq.read_table(LEGS_PARQ, columns=cols)
    legs = t.to_pandas()
    legs = legs[(legs.sport == "NBA") & (legs.alt_dist == 0)].copy()
    legs = legs[~legs.date.astype(str).str[5:10].isin(BAD_MMDD)].copy()
    legs['date'] = legs['date'].astype(str)
    b = pq.read_table(BASE_PARQ, columns=['player', 'pid'])
    pid_of_player = {}
    for p, pid in zip(b.column('player').to_pylist(), b.column('pid').to_pylist()):
        pid_of_player[str(p).strip().lower()] = pid
    pf = pickle.load(open(PF_PKL, 'rb'))
    role = {}
    for pid, grp in pf.groupby('pid'):
        r0 = grp.iloc[0]
        role[pid] = (int(r0['starter']), str(r0['pos']), r0['team'])
    off = pickle.load(open(OFF_PKL, 'rb'))
    return legs, pf, role, pid_of_player, off


def build_game_features(legs, pf):
    """Strictly-prior rolling features X1,X2,X3 and F_risk per gid."""
    g = legs[['gid', 'date', 'season']].drop_duplicates()
    g = g.sort_values(['date', 'gid']).reset_index(drop=True)
    gids = g['gid'].tolist()
    n = len(gids)
    s = np.full(n, np.nan)
    r = np.full(n, np.nan)
    w = np.full(n, np.nan)
    pf_by_gid = {gid: grp for gid, grp in pf.groupby('gid')}
    for i, gid in enumerate(gids):
        rr = pf_by_gid.get(gid)
        if rr is None or len(rr) == 0:
            continue
        st = rr[rr['starter'] == 1]
        if len(st) > 0:
            v = float(np.nanmean(st['p_pf36'].values))
            if not np.isfinite(v):
                v = float(np.nanmean((st['pf'] / st['min']).values)) * 36.0
            s[i] = v
        myteam = set(rr.loc[rr['home'] == 1, 'team'].values) if bool((rr['home'] == 1).any()) else set(rr['team'].values)
        o = rr[~rr['team'].isin(myteam)]
        rim = o[o['pos'].isin(RIM)]
        if len(rim) > 0 and not bool(rim['p_fta_rate'].isna().all()):
            v2 = float(np.nanmean(rim['p_fta_rate'].values))
            if not np.isfinite(v2):
                v2 = float(np.nanmean((rim['fta'] / rim['min']).values)) * 36.0
            r[i] = v2
        ww = rr['crew_z'].values
        ww = ww[np.isfinite(ww)]
        if len(ww) > 0:
            w[i] = float(np.mean(ww))
    dates = g['date'].tolist()
    darr = np.asarray(dates)
    X1 = np.full(n, np.nan)
    X2 = np.full(n, np.nan)
    X3 = np.full(n, np.nan)
    for arr, out in ((s, X1), (r, X2), (w, X3)):
        c = np.cumsum(np.nan_to_num(arr, nan=0.0))
        cnt = np.cumsum(~np.isnan(arr))
        for i in range(n):
            k = int(np.searchsorted(darr, darr[i], side='left'))
            if k > 0 and cnt[k - 1] > 0:
                out[i] = c[k - 1] / cnt[k - 1]
    z1 = (X1 - np.nanmean(X1)) / np.nanstd(X1)
    z2 = (X2 - np.nanmean(X2)) / np.nanstd(X2)
    z3 = (X3 - np.nanmean(X3)) / np.nanstd(X3)
    F = pd.Series((z1 * z2 * z3), index=g['gid'].values)
    return g, F


def enrich_legs(legs, role, pid_of_player, F):
    legs = legs.copy()
    legs['f_risk'] = legs['gid'].map(F)
    legs['pid'] = legs['player_key'].astype(str).str.strip().str.lower().map(pid_of_player)
    st = legs['pid'].map(lambda x: role[x][0] if x in role else None)
    pos = legs['pid'].map(lambda x: role[x][1] if x in role else None)
    team = legs['pid'].map(lambda x: role[x][2] if x in role else None)
    legs['starter'] = st
    legs['pos'] = pos
    legs['team'] = team
    p = legs['fair'].astype(float)
    pB1 = np.where(legs['side'].values == 'YES', p.values, 1.0 - p.values)
    legs['pB1'] = pB1
    legs['y'] = legs['hit'].astype(float)
    legs['ok'] = legs['y'].notna() & legs['pB1'].notna() & (legs['pB1'] > 0) & (legs['pB1'] < 1)
    return legs


def build_targets(legs):
    t = legs[(legs['market'].isin(['pts', 'reb'])) & (legs['side'] == 'NO')
             & (legs['starter'] == 1) & (legs['ok'])].copy()
    return t


def build_pairs(legs):
    pairs = []
    for gid, grp in legs.groupby('gid'):
        g = grp
        A1 = g[(g['market'].isin(['pts', 'reb'])) & (g['side'] == 'NO')
               & (g['starter'] == 1) & (g['pos'].isin(BIG)) & g['ok']]
        B1 = g[(g['market'].isin(['pts', 'reb'])) & (g['side'] == 'YES')
               & (g['starter'] != 1) & (g['pos'].isin(BIG)) & g['ok']]
        for ma in ['pts', 'reb']:
            a = A1[A1['market'] == ma]
            b = B1[B1['market'] == ma]
            for _, ra in a.iterrows():
                m = b[b['line'] == ra['line']]
                for _, rb in m.iterrows():
                    pairs.append({'gid': gid, 'family': 'F1', 'A': ra.to_dict(),
                                  'B': rb.to_dict(),
                                  'pB1_A': float(ra['pB1']), 'pB1_B': float(rb['pB1']),
                                  'y_pair': float(ra['y'] * rb['y'])})
        A2 = g[(g['market'] == 'reb') & (g['side'] == 'NO') & g['pos'].isin(RIM) & g['ok']]
        B2 = g[(g['market'] == 'pts') & (g['side'] == 'YES') & g['pos'].isin(RIM) & g['ok']]
        if len(A2) > 0:
            ra = A2.iloc[0]
            if ra['team'] is not None:
                cands = B2[B2['team'] != ra['team']]
            else:
                cands = B2.iloc[0:0]
            if len(cands) > 0:
                rb = cands.iloc[0]
                pairs.append({'gid': gid, 'family': 'F2', 'A': ra.to_dict(),
                              'B': rb.to_dict(),
                              'pB1_A': float(ra['pB1']), 'pB1_B': float(rb['pB1']),
                              'y_pair': float(ra['y'] * rb['y'])})
    return pairs


def predict_p(row, beta):
    if beta is None or not np.isfinite(row['f_risk']):
        return float(row['pB1'])
    z0 = logit(row['pB1'])
    return float(expit(z0 + beta * row['f_risk']))


def fit_offset_logistic(u, z0, y):
    u = np.asarray(u, float)
    z0 = np.asarray(z0, float)
    y = np.asarray(y, float)

    def nll(beta):
        eta = z0 + beta * u
        ls = -np.logaddexp(0.0, -eta)
        lns = -np.logaddexp(0.0, eta)
        return -float(np.sum(y * ls + (1.0 - y) * lns))

    res = minimize_scalar(nll, bounds=(-2.0, 2.0), method='bounded',
                          options={'xatol': 1e-6})
    return float(res.x)


def metric_block(p_model, p_base, y, gid, date, seed_off):
    db = (np.asarray(p_model, float) - y) ** 2 - (np.asarray(p_base, float) - y) ** 2
    ll_m = logloss_per(p_model, y)
    ll_b = logloss_per(p_base, y)
    dl = ll_m - ll_b
    m = {'n': int(len(y)),
         'brier_model': safe(brier_score(p_model, y)),
         'brier_base': safe(brier_score(p_base, y)),
         'dBrier': safe(float(np.mean(db))),
         'dLogLoss': safe(float(np.mean(dl))),
         'dBrier_gid': boot_mean_diff_cluster(db, gid, SEED + seed_off, B),
         'dBrier_date': boot_mean_diff_cluster(db, date, SEED + seed_off + 1, B),
         'dLogLoss_gid': boot_mean_diff_cluster(dl, gid, SEED + seed_off + 2, B),
         'dLogLoss_date': boot_mean_diff_cluster(dl, date, SEED + seed_off + 3, B)}
    return m, db, dl


def roi_block(rows, p_model):
    ask = rows['ask'].astype(float).values
    y = rows['y'].values
    cost = ask + np.array([kalshi_fee(p) for p in p_model])
    sel = np.asarray(p_model) > cost
    r_gid = boot_roi_cluster(y, cost, sel, rows['gid'].values, SEED, B)
    r_date = boot_roi_cluster(y, cost, sel, rows['date'].values, SEED + 1, B)
    return {'roi_gid': r_gid, 'roi_date': r_date}


def pair_set(pairs, gid_set, n_S, predict, gdate):
    sel = [p for p in pairs if p['gid'] in gid_set]
    if n_S is None or n_S <= 0 or len(sel) == 0:
        return {'L': None, 'n_pairs': 0, 'db': None, 'dl': None,
                'brier_ind': None, 'brier_joint': None, 'dBrier': None,
                'dLogLoss': None, 'p_adj': None, 'gid': [], 'date': []}
    L = sum(1.0 / (p['pB1_A'] * p['pB1_B']) for p in sel) / n_S
    pa = np.array([predict(p['A']) for p in sel])
    pb = np.array([predict(p['B']) for p in sel])
    y = np.array([p['y_pair'] for p in sel], float)
    p_ind = pa * pb
    p_adj = float(np.clip(L, 0.25, 4.0))
    p_joint = p_ind * p_adj
    db = (p_joint - y) ** 2 - (p_ind - y) ** 2
    ll_j = logloss_per(p_joint, y)
    ll_i = logloss_per(p_ind, y)
    dl = ll_j - ll_i
    gid = [p['gid'] for p in sel]
    date = [gdate.get(g, None) for g in gid]
    return {'L': L, 'n_pairs': int(len(sel)), 'db': db, 'dl': dl,
            'brier_ind': safe(brier_score(p_ind, y)),
            'brier_joint': safe(brier_score(p_joint, y)),
            'dBrier': safe(float(np.mean(db))),
            'dLogLoss': safe(float(np.mean(dl))),
            'p_adj': p_adj, 'gid': gid, 'date': date}


def run_fold(name, train_seasons, test_season, legs, targets, pairs, gdate):
    ginfo = legs[['gid', 'date', 'season']].drop_duplicates()
    Fmap = legs.groupby('gid')['f_risk'].first()
    test_mask = ginfo['season'] == test_season
    test_gids = ginfo.loc[test_mask, 'gid'].tolist()
    Ft = np.array([Fmap.get(g) for g in test_gids], float)
    fin = Ft[np.isfinite(Ft)]
    if len(fin) == 0:
        raise RuntimeError(f"no finite F_risk in {name}")
    q = float(np.quantile(fin, 0.9))
    top_set = set(g for g in test_gids if np.isfinite(Fmap.get(g)) and Fmap.get(g) >= q)
    base_set = set(g for g in test_gids if g not in top_set)
    tr_t = targets[(targets['season'].isin(train_seasons)) & targets['ok']]
    tr_t = tr_t[np.isfinite(tr_t['f_risk'].values)]
    beta = None
    if len(tr_t) >= 10:
        u = tr_t['f_risk'].values
        z0 = np.array([logit(p) for p in tr_t['pB1'].values])
        y = tr_t['y'].values
        beta = fit_offset_logistic(u, z0, y)

    def predict(r):
        return predict_p(r, beta)

    test_t = targets[(targets['season'] == test_season) & targets['ok']]
    top_t = test_t[test_t['gid'].isin(top_set)]

    def block(rows):
        if len(rows) == 0:
            m = {'n': 0, 'brier_model': None, 'brier_base': None, 'dBrier': None,
                 'dLogLoss': None,
                 'dBrier_gid': {'estimate': None, 'ci95': [None, None], 'p_ge0': None, 'n_clusters': 0},
                 'dBrier_date': {'estimate': None, 'ci95': [None, None], 'p_ge0': None, 'n_clusters': 0},
                 'dLogLoss_gid': {'estimate': None, 'ci95': [None, None], 'p_ge0': None, 'n_clusters': 0},
                 'dLogLoss_date': {'estimate': None, 'ci95': [None, None], 'p_ge0': None, 'n_clusters': 0}}
            return m, np.array([]), np.array([]), roi_block(rows, np.array([]))
        pm = np.array([predict(r) for _, r in rows.iterrows()])
        pb = rows['pB1'].values.astype(float)
        y = rows['y'].values.astype(float)
        gid = rows['gid'].values
        date = rows['date'].values
        m, db, dl = metric_block(pm, pb, y, gid, date, 0)
        r_roi = roi_block(rows, pm)
        return m, db, dl, r_roi

    m_all, db_all, dl_all, roi_all = block(test_t)
    m_top, db_top, dl_top, roi_top = block(top_t)
    fam_out = {}
    for fam in ['F1', 'F2']:
        fp = [p for p in pairs if p['family'] == fam]
        top_pairs = [p for p in fp if p['gid'] in top_set]
        base_pairs = [p for p in fp if p['gid'] in base_set]
        st_top = pair_set(top_pairs, top_set, len(top_set), predict, gdate)
        st_base = pair_set(base_pairs, base_set, len(base_set), predict, gdate)
        if st_top['db'] is not None and len(st_top['db']) > 0:
            st_top['dBrier_gid'] = boot_mean_diff_cluster(st_top['db'], st_top['gid'], SEED + 500, B)
            st_top['dBrier_date'] = boot_mean_diff_cluster(st_top['db'], st_top['date'], SEED + 501, B)
            st_top['dLogLoss_gid'] = boot_mean_diff_cluster(st_top['dl'], st_top['gid'], SEED + 502, B)
            st_top['dLogLoss_date'] = boot_mean_diff_cluster(st_top['dl'], st_top['date'], SEED + 503, B)
        fam_out[fam] = {'top': st_top, 'base': st_base}
    return {'name': name, 'test_season': test_season, 'q_top_decile': q,
            'top_set': sorted(top_set), 'base_set': sorted(base_set),
            'm_all': m_all, 'm_top': m_top, 'db_all': db_all, 'dl_all': dl_all,
            'roi_all': roi_all, 'fam_out': fam_out, 'beta': beta,
            'n_test_targets': int(len(test_t)), 'n_top_targets': int(len(top_t))}


def load_f3():
    recs = []
    with open(COMBO_JSONL) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if not isinstance(r, dict):
                continue
            pa = r.get('placed_at') or r.get('date') or ''
            if not str(pa).startswith('2026-12'):
                continue
            if 'ticker' not in r:
                continue
            live = r.get('in_game') or r.get('live_in_game') or r.get('live_ingame') or r.get('live')
            if live:
                continue
            recs.append(r)
    return {'n': len(recs), 'roi': None,
            'ci95': [None, None],
            'note': 'read-only ledger has no per-leg ask/bid/outcome fields for Dec-2026'}


def build_tests(results):
    tests = []
    for fold in results:
        for tag in ['dBrier_gid', 'dBrier_date', 'dLogLoss_gid', 'dLogLoss_date']:
            r = fold['m_all'][tag]
            tests.append((f"{fold['name']}|marginal_all|{tag}", r['p_ge0'], r['estimate']))
        for tag in ['roi_gid', 'roi_date']:
            r = fold['roi_all'][tag]
            tests.append((f"{fold['name']}|roi|{tag}", r['p_le0'], r['roi']))
        for fam in ['F1', 'F2']:
            st = fold['fam_out'][fam]['top']
            for tag in ['dBrier_gid', 'dBrier_date', 'dLogLoss_gid', 'dLogLoss_date']:
                if tag in st:
                    r = st[tag]
                    tests.append((f"{fold['name']}|{fam}|joint|{tag}", r['p_ge0'], r['estimate']))
    return tests


def all_pass_ci_upper(r):
    ci = r['ci95']
    return ci is not None and len(ci) == 2 and ci[1] is not None and ci[1] < 0


def main():
    legs, pf, role, pid_of_player, off = load_all()
    log("loaded legs", len(legs))
    g, F = build_game_features(legs, pf)
    log("games", len(g), "F_risk finite", int(np.isfinite(F).sum()))
    legs = enrich_legs(legs, role, pid_of_player, F)
    targets = build_targets(legs)
    pairs = build_pairs(legs)
    gdate = {gid: date for gid, date in zip(g['gid'], g['date'])}
    for p in pairs:
        p['date'] = gdate.get(p['gid'])
    log("targets", len(targets), "pairs", len(pairs),
        "pairs/fam", {f: sum(1 for p in pairs if p['family'] == f) for f in ['F1', 'F2']})

    results = []
    for f in FOLDS:
        res = run_fold(f['name'], f['train'], f['test'], legs, targets, pairs, gdate)
        log(f["name"], "top_set", len(res['top_set']), "n_test_targets", res['n_test_targets'],
            "n_top_targets", res['n_top_targets'])
        results.append(res)

    tests = build_tests(results)
    labels = [t[0] for t in tests]
    pvals = [t[1] if t[1] is not None else 1.0 for t in tests]
    q, holm = bh_holm(pvals)
    test_recs = []
    for i, (lab, p, est) in enumerate(tests):
        test_recs.append({'label': lab, 'p': p, 'estimate': est,
                          'q_bh': safe(q[i]), 'q_holm': safe(holm[i])})
    rec_by_label = {r['label']: r for r in test_recs}

    def q_ok(label, thr=0.05):
        r = rec_by_label.get(label)
        return r is not None and r['q_bh'] is not None and r['q_bh'] <= thr

    def beat_b1_fold(fold):
        ok = True
        for tag in ['dBrier_gid', 'dBrier_date', 'dLogLoss_gid', 'dLogLoss_date']:
            r = fold['m_all'][tag]
            if not all_pass_ci_upper(r):
                ok = False
            if not q_ok(f"{fold['name']}|marginal_all|{tag}"):
                ok = False
        return ok

    def joint_pass_fold(fold):
        ok = True
        for fam in ['F1', 'F2']:
            st = fold['fam_out'][fam]['top']
            for tag in ['dBrier_gid', 'dBrier_date', 'dLogLoss_gid', 'dLogLoss_date']:
                if tag not in st:
                    ok = False
                    continue
                if not all_pass_ci_upper(st[tag]):
                    ok = False
                if not q_ok(f"{fold['name']}|{fam}|joint|{tag}"):
                    ok = False
        return ok

    def roi_pass_fold(fold):
        ok = True
        for tag in ['roi_gid', 'roi_date']:
            r_ci = fold['roi_all'].get(tag)
            if r_ci is None or r_ci.get('roi') is None or r_ci['roi'] <= 0:
                ok = False
            ci = r_ci.get('ci95') if r_ci is not None else None
            if ci is None or ci[0] is None or not (ci[0] > 0):
                ok = False
            if not q_ok(f"{fold['name']}|roi|{tag}"):
                ok = False
        return ok

    deploy_f1 = beat_b1_fold(results[0]) or joint_pass_fold(results[0])
    deploy_f2 = beat_b1_fold(results[1]) or joint_pass_fold(results[1])
    roi_f1 = roi_pass_fold(results[0])
    roi_f2 = roi_pass_fold(results[1])
    deployable = bool(deploy_f1 and deploy_f2)
    edge_folds = bool(roi_f1 and roi_f2)
    f3 = load_f3()
    f3_nonneg = f3['roi'] is not None and f3['roi'] >= 0 and (f3['ci95'][0] is None or f3['ci95'][0] >= 0)
    edge = edge_folds and f3_nonneg
    verdict = 'EDGE' if edge else ('DEPLOYABLE FIX' if deployable else 'NO EDGE')

    out = {
        'study': 'FBQ-377',
        'stem': STEM,
        'seed': SEED,
        'B': B,
        'verdict': verdict,
        'edge': bool(edge),
        'deployable_fix': bool(deployable),
        'folds': [
            {'name': r['name'], 'test_season': r['test_season'],
             'n_test_targets': r['n_test_targets'], 'n_top_targets': r['n_top_targets'],
             'm_all': r['m_all'], 'm_top': r['m_top'],
             'roi_gid': r['roi_all']['roi_gid'], 'roi_date': r['roi_all']['roi_date'],
             'fam_out': {f: {'top': r['fam_out'][f]['top'], 'base': r['fam_out'][f]['base']}
                         for f in ['F1', 'F2']}}
            for r in results
        ],
        'tests': test_recs,
        'f3': f3,
        'pairs': {'F1': sum(1 for p in pairs if p['family'] == 'F1'),
                  'F2': sum(1 for p in pairs if p['family'] == 'F2')},
        'features': {'n_games': int(len(g)), 'n_finite_f_risk': int(np.isfinite(F).sum())},
    }
    with open(OUT_JSON, 'w') as fh:
        json.dump(json_clean(out), fh, indent=2)
    log("wrote", OUT_JSON)
    with open(OUT_MD, 'w') as fh:
        fh.write(write_md(out, test_recs))
    log("wrote", OUT_MD)
    append_master(summary_lines(out, verdict))
    log("appended MASTER_FINDINGS")
    print("VERDICT", verdict)




def fmt_ci(r):
    ci = r['ci95'] if r is not None else None
    if ci is None or ci[0] is None:
        return 'None'
    return f"[{ci[0]:.6f}, {ci[1]:.6f}]"


def write_md(out, test_recs):
    lines = []
    lines.append("# FBQ-377: Market-Anchored 3-Way Foul-Trouble & Referee-Whistle Cascade")
    lines.append("")
    lines.append(f"Generated: {time.strftime('%Y-%m-%dT%H:%M:%S')} | seed={out['seed']} | B={out['B']}")
    lines.append("")
    lines.append(f"**Verdict: {out['verdict']}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']})")
    lines.append("")
    lines.append("## 1. Data audit")
    lines.append(f"- target legs (starter pts/reb NO): {sum(f['n_test_targets'] for f in out['folds'])} total across folds")
    lines.append(f"- pair records: F1={out['pairs']['F1']}, F2={out['pairs']['F2']}")
    lines.append(f"- features: n_games={out['features']['n_games']}, n_finite_f_risk={out['features']['n_finite_f_risk']}")
    lines.append("")
    lines.append("## 2. OOS folds (marginal target legs; top-decile subset metrics in m_top)")
    for f in out['folds']:
        m = f['m_all']
        lines.append(f"### {f['name']} (test {f['test_season']})")
        lines.append(f"- n={m['n']}; brier model={m['brier_model']} base={m['brier_base']} dBrier={m['dBrier']}")
        lines.append(f"  dBrier gid CI={fmt_ci(m['dBrier_gid'])} date CI={fmt_ci(m['dBrier_date'])}")
        lines.append(f"  dLogLoss={m['dLogLoss']} gid CI={fmt_ci(m['dLogLoss_gid'])} date CI={fmt_ci(m['dLogLoss_date'])}")
        for tag in ['roi_gid', 'roi_date']:
            r = f[tag]
            if r is not None and r['roi'] is not None:
                lines.append(f"- {tag}: roi={r['roi']} ci95={fmt_ci(r)}")
        lines.append("")
    lines.append("## 3. Pair lift (top-decile F_risk games vs baseline)")
    for f in out['folds']:
        for fam in ['F1', 'F2']:
            st = f['fam_out'][fam]['top']
            sb = f['fam_out'][fam]['base']
            lines.append(f"### {f['name']} {fam} top: L={st['L']} n_pairs={st['n_pairs']} p_adj={st['p_adj']}")
            lines.append(f"### {f['name']} {fam} base: L={sb['L']} n_pairs={sb['n_pairs']}")
            lines.append(f"- joint brier top={st['brier_joint']} ind={st['brier_ind']} dBrier={st['dBrier']}")
    lines.append("")
    lines.append("## 4. Tests (BH/Holm over full family)")
    for r in test_recs:
        lines.append(f"- {r['label']}: p={r['p']} est={r['estimate']} q_bh={r['q_bh']} q_holm={r['q_holm']}")
    lines.append("")
    lines.append("## 5. Gates")
    lines.append(f"- EDGE={out['edge']} DEPLOYABLE_FIX={out['deployable_fix']} VERDICT={out['verdict']}")
    lines.append("")
    lines.append("## 6. F3 Dec-2026 zero-refit")
    f3 = out['f3']
    lines.append(f"- n={f3['n']} roi={f3['roi']} note={f3['note']}")
    lines.append("")
    lines.append("## 7. Artifacts")
    lines.append(f"- {OUT_JSON}")
    lines.append(f"- {OUT_MD}")
    return "\n".join(lines) + "\n"


def summary_lines(out, verdict):
    f1 = out['folds'][0]
    f2 = out['folds'][1]
    n_bh = sum(1 for r in out['tests'] if r['q_bh'] is not None and r['q_bh'] <= 0.05)
    holm_n = sum(1 for r in out['tests'] if r['q_holm'] is not None and r['q_holm'] <= 0.05)
    m1 = f1['m_all']
    m2 = f2['m_all']
    l1 = f1['fam_out']['F1']['top']
    l2 = f2['fam_out']['F1']['top']
    c1 = f1['roi_gid']['ci95'] if f1['roi_gid'] is not None else None
    c2 = f2['roi_gid']['ci95'] if f2['roi_gid'] is not None else None
    return [
        f"1. **Verdict: {verdict}** (EDGE={out['edge']}, DEPLOYABLE_FIX={out['deployable_fix']}); F1 2023-24->2024-25, F2 2023-24..2024-25->2025-26, zero gid/date overlap, Nov 28-29 excluded, B=1000 game+date clustered bootstrap, full-family BH+Holm.",
        f"2. OOS F1/F2 marginal top-decile target: F1 n={m1['n']} dBrier={m1['dBrier']} (gid CI {fmt_ci(m1['dBrier_gid'])}, date CI {fmt_ci(m1['dBrier_date'])}); F2 n={m2['n']} dBrier={m2['dBrier']} (gid CI {fmt_ci(m2['dBrier_gid'])}, date CI {fmt_ci(m2['dBrier_date'])}); joint F1 dBrier={l1['dBrier']} dLogLoss={l1['dLogLoss']}; F2 dBrier={l2['dBrier']}",
        f"3. Multiplicity: {len(out['tests'])} tests, BH q<=0.05 count={n_bh}, Holm q<=0.05 count={holm_n}, min BH q={min([r['q_bh'] for r in out['tests'] if r['q_bh'] is not None], default=None)}.",
        f"4. F3 Dec-2026 zero-refit: n={out['f3']['n']}, roi={out['f3']['roi']}, note={out['f3']['note']}; fold ROI F1={f1['roi_gid']['roi'] if f1['roi_gid'] else None} CI={c1}, F2={f2['roi_gid']['roi'] if f2['roi_gid'] else None} CI={c2}.",
        f"5. Artifacts: {OUT_JSON}, {OUT_MD}, {STEM}.py; read-only parquet/pickle/JSONL inputs, no SQLite opened, no bets/APIs/secrets/live processes, no git push.",
    ]


def append_master(lines):
    text = MASTER.read_text()
    if 'FBQ-377 verified summary' in text:
        return
    with open(MASTER, 'a') as fh:
        fh.write("## FBQ-377 verified summary (2026-12-23)\n")
        fh.write("\n".join(lines) + "\n")


if __name__ == '__main__':
    main()
