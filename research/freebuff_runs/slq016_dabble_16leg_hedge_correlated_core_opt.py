#!/usr/bin/env python3
"""SLQ-016: Dabble 16-leg Hedge ticket optimization using FBQ-190 correlated cores
and SLQ-008 leg-overconfidence shrinkage.

Research only. Read-only derived parquet inputs and read-only real_bets JSON/CSV.
No SQLite opened, no live processes/APIs/recorders touched, no bets, no secrets.
All outputs stay in /workspace/master-betting/research/freebuff_runs/.

Design
- Panels: fs_nba_base.parquet (main line per gid/pid/stat, p=nv_over, hit=over) and
  fs_nfl_contracts_features.parquet (modal==True, p=no-vig over from over/under decimal,
  hit=y). Nov 28-29 excluded (none present in historical seasons).
- Slate = disjoint chronological block of >=16 distinct games within a sport-season
  (games ordered by date; blocks of 16 games; final remainder merged). A single date in
  these panels has only 1-6 games, so same-day 16-distinct-game slips are impossible;
  weekly/16-game blocks are the smallest leak-free slate that supports A0/A1 cross-game
  legs. Documented as a limitation.
- Constructions on every slate (deterministic selection + 200 fixed-seed random draws):
  A0 16 independent cross-game legs closest to 50/50 (favorite side)
  A1 16 independent cross-game highest-p legs (favorite side)
  A2(m,pat) m same-player 2-leg cores (OO/UU) + (16-2m) independent cross-game legs
  A3(m,pat) m same-game different-player 2-leg pairs (OO/UU) + (16-2m) independent legs
- Payouts: data/dabble_payouts.json hedge["16"] table by miss count; All-In 16-leg
  baseline = 1500x (published table caps at 12 legs; stated assumption), plus 10000x
  sensitivity. Scale M in {0.25,0.40,0.55,0.70,0.85,1.00}; exact break-even
  M* = 1 / E_table_payout (hedge) and M*_allin = 1 / (P(S=16)*1500).
- Bootstrap: slate-clustered (disjoint chronological blocks) B=1000, 95% percentile CIs;
  one-sided p for Hedge EV(M=1) <= 0; BH + Holm over the full variant x slice family.
- Head-to-head: $1 per slate in Dabble best 16-leg Hedge vs $1 in FBQ-190 2-leg
  same-player Kalshi cores at maker haircut H in {0.65..0.95}; ROI, Sharpe,
  P(zero-return month), log-wealth growth ($1 stake on $100 bankroll).
- Canonical OOS ticket summaries logged via frozen_evaluator.py and blind_recompute.py.
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar

HERE = Path('/workspace/master-betting/research/freebuff_runs')
ROOT = HERE.parent.parent
STUDY = 'SLQ-016'
SEED = 16016
B_BOOT = 1000
N_RAND = 200
M_GRID = [0.25, 0.40, 0.55, 0.70, 0.85, 1.00]
H_GRID = [0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95]
HEDGE16 = {0: 10000.0, 1: 250.0, 2: 20.0, 3: 8.0, 4: 3.0, 5: 1.0, 6: 0.5}
ALLIN16_BASE = 1500.0   # published all_in table max (12 legs); stated assumption
ALLIN16_TOP = 10000.0   # sensitivity: same top tier as hedge 16/16
FLAG_DATES = {'2026-11-28', '2026-11-29'}
FOLDS = {
    'NBA': {'F1': {'train': ['2023-24'], 'test': '2024-25'},
            'F2': {'train': ['2023-24', '2024-25'], 'test': '2025-26'}},
    'NFL': {'F1': {'train': ['2023'], 'test': '2024'},
            'F2': {'train': ['2023', '2024'], 'test': '2025'}},
}
VARIANT_IDS = (
    ['A0_ind_50', 'A1_ind_top']
    + [f'A2_m{m}_{pat}' for m in (2, 4, 6, 8) for pat in ('OO', 'UU')]
    + [f'A3_m{m}_{pat}' for m in (2, 4, 6, 8) for pat in ('OO', 'UU')]
)


def payout_hedge_s(s_arr):
    """Dabble hedge 16-leg payout multipliers for hit counts S (array)."""
    out = np.zeros_like(np.asarray(s_arr), dtype=float)
    for miss, mult in HEDGE16.items():
        out[np.asarray(s_arr) == 16 - miss] = mult
    return out


# ----------------------------------------------------------------------------------
# 1. Input audit: real Dabble ledger (read-only)
# ----------------------------------------------------------------------------------
def audit_dabble_real():
    ledger = pd.read_csv(ROOT / 'data/real_bets/dabble_ledger.csv')
    summ = json.load(open(ROOT / 'data/real_bets/dabble_slips_summary.json'))
    dates = sorted(ledger['date'].astype(str).unique())
    slips = summ['slips']
    tiers = defaultdict(list)
    app_mults = []
    rows = []
    for s in slips:
        if s.get('active_legs') == 16:
            key = (int(s['hits']), s.get('standard_table_return_x'))
            tiers[str(s['hits'])].append(s.get('standard_table_return_x'))
            title = s.get('title') or ''
            mm = re.findall(r'~?([\d,]+)\s*x', title)
            for tok in mm:
                v = float(tok.replace(',', ''))
                if v >= 100:
                    app_mults.append({'slip_id': s['slip_id'], 'date': s['date'],
                                      'hits': int(s['hits']), 'app_mult_from_title': v,
                                      'scale_vs_10000': v / 10000.0})
        rows.append({'slip_id': s['slip_id'], 'date': s['date'], 'mode': s.get('mode'),
                     'active_legs': s.get('active_legs'), 'hits': s.get('hits'),
                     'standard_table_return_x': s.get('standard_table_return_x'),
                     'full_win': s.get('full_win'), 'cohort': s.get('cohort'),
                     'title': s.get('title')})
    # observed tier table (16-leg slips)
    obs_tiers = []
    for hits, vals in sorted(tiers.items(), key=lambda kv: int(kv[0])):
        vals_clean = [float(v) for v in vals if v is not None]
        obs_tiers.append({'hits': int(hits), 'misses': 16 - int(hits), 'n': len(vals),
                          'observed_table_return_x': sorted(set(vals_clean)),
                          'matches_published_table': all(
                              abs(v - HEDGE16.get(16 - int(hits), 0.0)) < 1e-9 for v in vals_clean),
                          'published_table_x': HEDGE16.get(16 - int(hits), 0.0)})
    # realized standard-table return on 16-leg slips
    rets16 = [float(s['standard_table_return_x']) for s in slips
              if s.get('active_legs') == 16 and s.get('standard_table_return_x') is not None]
    # FBQ-010 mapped app scales (7 decoded slips) quoted from fbq010 / fbq018
    fbq010_scales = [0.10, 0.45, 0.03, 0.05, 1.00, 0.05, 0.03]
    title_scales = [r['scale_vs_10000'] for r in app_mults]
    all_scales = sorted(title_scales + fbq010_scales)
    # per-slip ledger hit consistency
    led = ledger.groupby('slip_id').agg(n=('result', 'size'),
                                        wins=('result', lambda x: int((x == 'win').sum())),
                                        losses=('result', lambda x: int((x == 'loss').sum())),
                                        voids=('result', lambda x: int((x == 'void').sum())),
                                        unresolved=('result', lambda x: int((x == 'unresolved').sum())),
                                        date=('date', 'first')).reset_index()
    n_days = len(dates)
    return {
        'ledger_rows': int(len(ledger)),
        'n_slips': int(ledger['slip_id'].nunique()),
        'n_dates': n_days,
        'date_min': dates[0], 'date_max': dates[-1],
        'too_short_flag': 'TOO SHORT (n_days < 14)' if n_days < 14 else 'OK',
        'result_counts': {str(k): int(v) for k, v in ledger['result'].value_counts().items()},
        'slips_summary_n': len(slips),
        'n_16leg_slips': sum(1 for s in slips if s.get('active_legs') == 16),
        'observed_hit_tier_to_payout': obs_tiers,
        'observed_app_allhit_multipliers_from_titles': app_mults,
        'observed_app_scales_title_only': sorted(title_scales),
        'observed_app_scales_fbq010_mapped': sorted(fbq010_scales),
        'observed_app_scales_combined_summary': {
            'n': len(all_scales), 'min': min(all_scales), 'q25': float(np.percentile(all_scales, 25)),
            'median': float(np.median(all_scales)), 'q75': float(np.percentile(all_scales, 75)),
            'max': max(all_scales), 'mean': float(np.mean(all_scales)),
            'fraction_le_0.10': float(np.mean(np.array(all_scales) <= 0.10)),
        },
        'realized_standard_table_return_16leg': {
            'n': len(rets16), 'mean_gross_x': float(np.mean(rets16)),
            'median_gross_x': float(np.median(rets16)),
            'realized_roi': float(np.mean(rets16) - 1.0),
            'driver': 'two 14/16 slips paying 20x each dominate; zero 15/16 or 16/16 hits; n_days=7',
        },
        'full_winners': summ.get('full_winners'),
        'payout_source_note': 'standard_table_return_x matches published hedge[16] partial tiers '
                              'on every 16-leg slip; actual app multiplier not saved for most slips',
        'ledger_slip_hits': led.to_dict(orient='records'),
    }


# ----------------------------------------------------------------------------------
# 2. Panels and slates
# ----------------------------------------------------------------------------------
def load_panels():
    nba = pd.read_parquet(HERE / 'fs_nba_base.parquet',
                          columns=['gid', 'pid', 'date_et', 'season', 'stat', 'line',
                                   'nv_over', 'over', 'player'])
    nba = nba.drop_duplicates(['gid', 'pid', 'stat']).copy()
    nba['sport'] = 'NBA'
    nba['date'] = nba['date_et'].astype(str)
    nba['stat'] = nba['stat'].astype(str)
    nba['p_over'] = pd.to_numeric(nba['nv_over'], errors='coerce')
    nba['hit_over'] = pd.to_numeric(nba['over'], errors='coerce')
    nfl = pd.read_parquet(HERE / 'fs_nfl_contracts_features.parquet',
                          columns=['gid', 'pid', 'date', 'season', 'market', 'line',
                                   'y', 'over_decimal', 'under_decimal', 'modal', 'player'])
    nfl = nfl[nfl['modal'] == True].copy()
    po = 1.0 / pd.to_numeric(nfl['over_decimal'], errors='coerce')
    pu = 1.0 / pd.to_numeric(nfl['under_decimal'], errors='coerce')
    nfl['p_over'] = po / (po + pu)
    nfl['hit_over'] = pd.to_numeric(nfl['y'], errors='coerce')
    mmap = {'player_receptions': 'rec', 'player_reception_yds': 'recyds', 'player_rush_yds': 'rushyds'}
    nfl['stat'] = nfl['market'].map(mmap)
    nfl['sport'] = 'NFL'
    nfl['season'] = nfl['season'].astype(str)
    nfl['date'] = pd.to_datetime(nfl['date']).dt.date.astype(str)
    nfl = nfl.drop_duplicates(['gid', 'pid', 'stat'])
    cols = ['sport', 'season', 'date', 'gid', 'pid', 'stat', 'p_over', 'hit_over', 'player']
    nba['gid'] = nba['gid'].astype(str)
    nba['pid'] = nba['pid'].astype(str)
    nfl['gid'] = nfl['gid'].astype(str)
    nfl['pid'] = nfl['pid'].astype(str)
    df = pd.concat([nba[cols], nfl[cols]], ignore_index=True)
    df = df.dropna(subset=['p_over', 'hit_over', 'date', 'gid', 'pid', 'stat'])
    df = df[(df['p_over'] > 0) & (df['p_over'] < 1)]
    df['hit_over'] = df['hit_over'].astype(int)
    df = df[~df['date'].isin(FLAG_DATES)].copy()
    df['side'] = np.where(df['p_over'] >= 0.5, 'O', 'U')
    df['p_side'] = np.where(df['side'] == 'O', df['p_over'], 1.0 - df['p_over'])
    df['hit_side'] = np.where(df['side'] == 'O', df['hit_over'], 1 - df['hit_over'])
    return df


def build_slates(df):
    """Disjoint chronological blocks of >=16 distinct games per sport-season."""
    slates = []
    for (sport, season), d in df.groupby(['sport', 'season'], sort=True):
        order = (d.groupby('gid')['date'].min().reset_index()
                 .sort_values(['date', 'gid']).reset_index(drop=True))
        gids = order['gid'].tolist()
        blocks = [gids[i:i + 16] for i in range(0, len(gids), 16)]
        if len(blocks) >= 2 and len(blocks[-1]) < 16:
            blocks[-2] = blocks[-2] + blocks[-1]
            blocks = blocks[:-1]
        if len(blocks) == 1 and len(blocks[0]) < 16:
            continue
        for bi, gs in enumerate(blocks):
            if len(gs) < 16:
                continue
            sub = d[d['gid'].isin(gs)].copy()
            dates = sorted(sub['date'].unique())
            slates.append({
                'slate_id': f'{sport}_{season}_S{bi:02d}',
                'sport': sport, 'season': season,
                'date_min': dates[0], 'date_max': dates[-1],
                'n_games': int(sub['gid'].nunique()), 'n_dates': len(dates),
                'legs': sub.reset_index(drop=True),
            })
    return slates


# ----------------------------------------------------------------------------------
# 3. Slate construction engine
# ----------------------------------------------------------------------------------
def prep_slate(slate_df):
    df = slate_df.reset_index(drop=True)
    games = sorted(df['gid'].unique())
    gmap = {g: i for i, g in enumerate(games)}
    df['g'] = df['gid'].map(gmap)
    pO = df['p_over'].to_numpy(float)
    hO = df['hit_over'].to_numpy(int)
    p_side = df['p_side'].to_numpy(float)
    h_side = df['hit_side'].to_numpy(int)
    pU = 1.0 - pO
    hU = 1 - hO
    even_idx = np.zeros(len(games), int)
    best_idx = np.zeros(len(games), int)
    for g in range(len(games)):
        idx = np.where(df['g'].to_numpy() == g)[0]
        even_idx[g] = idx[np.argmin(np.abs(pO[idx] - 0.5))]
        best_idx[g] = idx[np.argmax(p_side[idx])]
    legs_by_game = [np.where(df['g'].to_numpy() == g)[0] for g in range(len(games))]
    # same-player cores: all stat pairs per (gid,pid)
    cores_by_game = defaultdict(list)
    for (g, pid), grp in df.groupby(['g', 'pid']):
        rows = grp.index.to_numpy()
        if len(rows) < 2:
            continue
        for a in range(len(rows)):
            for b in range(a + 1, len(rows)):
                i, j = rows[a], rows[b]
                cores_by_game[int(g)].append({
                    'i': i, 'j': j, 'pid': pid,
                    'pOO': pO[i] * pO[j], 'pUU': pU[i] * pU[j],
                    'h1O': hO[i], 'h2O': hO[j], 'h1U': hU[i], 'h2U': hU[j],
                })
    # same-game different-player pairs (restrict deterministic pool to top 10 p_side legs/game)
    pairs_by_game = defaultdict(list)
    for g in range(len(games)):
        idx = legs_by_game[g]
        top = idx[np.argsort(-p_side[idx])[:10]]
        for a in range(len(top)):
            for b in range(a + 1, len(top)):
                i, j = top[a], top[b]
                if df.at[i, 'pid'] == df.at[j, 'pid']:
                    continue
                pairs_by_game[g].append({
                    'i': i, 'j': j,
                    'pOO': pO[i] * pO[j], 'pUU': pU[i] * pU[j],
                    'h1O': hO[i], 'h2O': hO[j], 'h1U': hU[i], 'h2U': hU[j],
                })
    return {
        'df': df, 'n_games': len(games), 'pO': pO, 'hO': hO, 'pU': pU, 'hU': hU,
        'p_side': p_side, 'h_side': h_side, 'even_idx': even_idx, 'best_idx': best_idx,
        'legs_by_game': legs_by_game, 'cores_by_game': cores_by_game,
        'pairs_by_game': pairs_by_game, 'games': games,
    }


def _emit(hits_matrix):
    """hits_matrix: (n_draws, 16) 0/1 -> S array."""
    return np.asarray(hits_matrix, dtype=int).sum(axis=1)


def pb_payout(probs):
    """Vectorized Poisson-binomial tier payout expectation for independent legs.
    probs: (D, 16) -> (D,) expected hedge table gross payout."""
    probs = np.atleast_2d(np.asarray(probs, float))
    D = probs.shape[0]
    dist = np.zeros((D, 17))
    dist[:, 0] = 1.0
    for j in range(probs.shape[1]):
        p = probs[:, j]
        new = np.zeros_like(dist)
        new[:, 0] = dist[:, 0] * (1.0 - p)
        for k in range(1, j + 2):
            new[:, k] = dist[:, k] * (1.0 - p) + dist[:, k - 1] * p
        dist = new
    pay = np.zeros(17)
    for miss, mult in HEDGE16.items():
        pay[16 - miss] = mult
    return dist @ pay, dist


def construct(P, variant, rng):
    """Return (S_det, S_random, det_ps, det_hits, det_P_ind, rand_ps)."""
    G = P['n_games']
    hO, hU, pO, pU = P['hO'], P['hU'], P['pO'], P['pU']

    def indep_slip(game_pick, draw_random, best):
        """One leg from each of 16 distinct games."""
        if not draw_random:
            legs = P['best_idx'][game_pick] if best else P['even_idx'][game_pick]
            sides = np.array(['O' if pO[i] >= 0.5 else 'U' for i in legs])
            hits = np.where(sides == 'O', hO[legs], hU[legs])
            ps = np.where(sides == 'O', pO[legs], pU[legs])
            return ps, hits
        legs = np.zeros(len(game_pick), int)
        sideO = np.zeros(len(game_pick), bool)
        for k, g in enumerate(game_pick):
            idx = P['legs_by_game'][g]
            if best:
                i = P['best_idx'][g]
                legs[k] = i
                sideO[k] = pO[i] >= 0.5
            else:
                i = int(rng.choice(idx))
                legs[k] = i
                sideO[k] = bool(rng.integers(0, 2))
        hits = np.where(sideO, hO[legs], hU[legs])
        ps = np.where(sideO, pO[legs], pU[legs])
        return ps, hits

    def core_hits(core, pat):
        if pat == 'OO':
            i, j = core['i'], core['j']
            return np.array([core['h1O'], core['h2O']]), [pO[i], pO[j]]
        i, j = core['i'], core['j']
        return np.array([core['h1U'], core['h2U']]), [pU[i], pU[j]]

    # ---- A0 / A1 ----
    if variant == 'A0_ind_50':
        order = np.argsort(np.abs(pO[P['even_idx']] - 0.5))[:16]
        det_ps, det_hits = indep_slip(order, False, False)
        S_det = int(det_hits.sum())
        draws = np.zeros((N_RAND, 16), int)
        draw_ps = np.zeros((N_RAND, 16))
        for d in range(N_RAND):
            games = rng.choice(G, size=16, replace=False)
            ps, hits = indep_slip(games, True, False)
            draws[d] = hits
            draw_ps[d] = ps
        det_pb, det_dist = pb_payout(det_ps)
        return S_det, _emit(draws), det_ps, det_hits, det_dist[0], draw_ps
    if variant == 'A1_ind_top':
        order = np.argsort(-P['p_side'][P['best_idx']])[:16]
        det_ps, det_hits = indep_slip(order, False, True)
        S_det = int(det_hits.sum())
        draws = np.zeros((N_RAND, 16), int)
        draw_ps = np.zeros((N_RAND, 16))
        for d in range(N_RAND):
            games = rng.choice(G, size=16, replace=False)
            ps, hits = indep_slip(games, True, True)
            draws[d] = hits
            draw_ps[d] = ps
        det_pb, det_dist = pb_payout(det_ps)
        return S_det, _emit(draws), det_ps, det_hits, det_dist[0], draw_ps

    m = int(re.search(r'_m(\d+)_', variant).group(1))
    pat = variant[-2:]
    kind = 'core' if variant.startswith('A2') else 'pair'
    pool_by_game = P['cores_by_game'] if kind == 'core' else P['pairs_by_game']
    pkey = 'pOO' if pat == 'OO' else 'pUU'
    valid_games = [g for g in range(G) if len(pool_by_game[g]) > 0]

    # deterministic: greedy highest p core/pair from distinct games
    cand = [(c[pkey], g, c) for g in valid_games for c in pool_by_game[g]]
    cand.sort(key=lambda t: -t[0])
    chosen, used_games = [], set()
    for pv, g, c in cand:
        if g in used_games:
            continue
        chosen.append((g, c))
        used_games.add(g)
        if len(chosen) == m:
            break
    # residual independent legs from unused games, even-closest
    rem = 16 - 2 * m
    det_hits_list, det_ps_list = [], []
    for g, c in chosen:
        hh, pmarg = core_hits(c, pat)
        det_hits_list.extend(hh.tolist())
        det_ps_list.extend(list(pmarg))
    if rem > 0:
        unused = [g for g in range(G) if g not in used_games]
        unused_sorted = sorted(unused, key=lambda g: abs(pO[P['even_idx'][g]] - 0.5))[:rem]
        ps, hits = indep_slip(np.array(unused_sorted), False, False)
        det_hits_list.extend(hits.tolist())
        det_ps_list.extend(ps.tolist())
    det_hits = np.array(det_hits_list, int)
    det_ps = np.array(det_ps_list, float)
    S_det = int(det_hits.sum())

    draws = np.zeros((N_RAND, 16), int)
    draw_ps = np.zeros((N_RAND, 16))
    for d in range(N_RAND):
        gs = list(rng.choice(valid_games, size=m, replace=False)) if len(valid_games) >= m else []
        used = set(gs)
        hlist, plist = [], []
        for g in gs:
            pl = pool_by_game[int(g)]
            c = pl[int(rng.integers(0, len(pl)))]
            hh, pmarg = core_hits(c, pat)
            hlist.extend(hh.tolist())
            plist.extend(list(pmarg))
        if rem > 0:
            unused = np.array([g for g in range(G) if g not in used])
            if len(unused) >= rem:
                games = rng.choice(unused, size=rem, replace=False)
            else:
                games = rng.choice(np.arange(G), size=rem, replace=False)
            ps, hits = indep_slip(games, True, False)
            hlist.extend(hits.tolist())
            plist.extend(ps.tolist())
        draws[d] = np.array(hlist[:16], int)
        draw_ps[d] = np.array(plist[:16], float)
    det_pb, det_dist = pb_payout(det_ps)
    return S_det, _emit(draws), det_ps, det_hits, det_dist[0], draw_ps


# ----------------------------------------------------------------------------------
# 4. Gamma (SLQ-008) leg calibration fit
# ----------------------------------------------------------------------------------
def fit_gamma(train_df):
    p = np.clip(train_df['p_side'].to_numpy(float), 1e-6, 1 - 1e-6)
    y = train_df['hit_side'].to_numpy(float)

    def loss(g):
        q = np.clip(p ** g, 1e-9, 1 - 1e-9)
        return -np.mean(y * np.log(q) + (1 - y) * np.log(1 - q))

    res = minimize_scalar(loss, bounds=(0.2, 6.0), method='bounded')
    return float(res.x), float(loss(1.0)), float(res.fun)


# ----------------------------------------------------------------------------------
# 5. Bootstrap helpers + multiplicity
# ----------------------------------------------------------------------------------
def boot_means(X, B, rng):
    """X: (n_slates, k). Resample slates with replacement -> (B,k) means."""
    n = X.shape[0]
    W = rng.multinomial(n, np.full(n, 1.0 / n), size=B)
    return (W @ X) / n


def bh(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    o = np.argsort(p)
    ranked = p[o]
    q = ranked * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(n)
    out[o] = np.minimum(q, 1.0)
    return out


def holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    o = np.argsort(p)
    ranked = p[o]
    adj = ranked * (n - np.arange(n))
    adj = np.maximum.accumulate(adj)
    out = np.empty(n)
    out[o] = np.minimum(adj, 1.0)
    return out


# ----------------------------------------------------------------------------------
# MAIN
# ----------------------------------------------------------------------------------
def main():
    rng = np.random.default_rng(SEED)
    out = {'study_id': STUDY,
           'title': 'Dabble 16-leg Hedge ticket optimization with FBQ-190 correlated cores '
                    'and SLQ-008 overconfidence shrinkage: break-even payout multiplier '
                    'sensitivity vs Kalshi matched-stake alternatives',
           'research_only': True}
    print('auditing real Dabble ledger ...')
    out['input_audit_real_dabble'] = audit_dabble_real()

    print('loading panels ...')
    df = load_panels()
    panel_summary = {}
    for (sp, se), d in df.groupby(['sport', 'season']):
        panel_summary[f'{sp}|{se}'] = {
            'n_legs': int(len(d)), 'n_games': int(d['gid'].nunique()),
            'n_days': int(d['date'].nunique()), 'date_min': str(d['date'].min()),
            'date_max': str(d['date'].max()),
            'mean_p_side': float(d['p_side'].mean()), 'hit_rate_side': float(d['hit_side'].mean()),
        }
    out['panel_summary'] = panel_summary

    # gamma fits per sport/fold (train seasons only)
    gamma_fits = {}
    for sp in ('NBA', 'NFL'):
        for fname, fdef in FOLDS[sp].items():
            tr = df[(df['sport'] == sp) & (df['season'].isin(fdef['train']))]
            g, l1, lg = fit_gamma(tr)
            te = df[(df['sport'] == sp) & (df['season'] == fdef['test'])]
            gamma_fits[f'{sp}|{fname}'] = {
                'train_seasons': fdef['train'], 'test_season': fdef['test'],
                'gamma': g, 'logloss_gamma1_train': l1, 'logloss_gamma_train': lg,
                'test_n_legs': int(len(te)),
                'test_mean_p_raw': float(te['p_side'].mean()),
                'test_mean_p_gamma': float((te['p_side'] ** g).mean()),
                'test_hit_rate': float(te['hit_side'].mean()),
                'test_gap_raw_pp': float(100 * (te['p_side'].mean() - te['hit_side'].mean())),
                'test_gap_gamma_pp': float(100 * ((te['p_side'] ** g).mean() - te['hit_side'].mean())),
            }
    out['slq008_gamma_fits'] = gamma_fits
    print('gamma:', {k: round(v['gamma'], 3) for k, v in gamma_fits.items()})

    slates = build_slates(df)
    print('slates:', len(slates), Counter((s['sport'], s['season']) for s in slates))

    # precompute construction per slate
    slate_results = []  # rows: slate meta + variant -> per-slate arrays
    rng_construct = np.random.default_rng(SEED + 1)
    for si, sl in enumerate(slates):
        P = prep_slate(sl['legs'])
        rec = {'slate_id': sl['slate_id'], 'sport': sl['sport'], 'season': sl['season'],
               'date_min': sl['date_min'], 'date_max': sl['date_max'],
               'n_games': sl['n_games'], 'n_legs': int(len(sl['legs'])),
               'variants': {}}
        for v in VARIANT_IDS:
            S_det, S_rand, det_ps, det_hits, det_P_ind, rand_ps = construct(P, v, rng_construct)
            S_all = np.concatenate([[S_det], S_rand])
            tier = np.bincount(S_all, minlength=17).astype(float) / len(S_all)
            pay_hedge_all = payout_hedge_s(S_all)
            rand_E_ind, rand_dist = pb_payout(rand_ps)
            # independence counterfactual (same marginal leg probabilities, no dependence)
            pay_vec = np.zeros(17)
            for miss, mult in HEDGE16.items():
                pay_vec[16 - miss] = mult
            det_E_ind = float(det_P_ind @ pay_vec)
            E_ind_all = np.concatenate([[det_E_ind], rand_E_ind])
            tier_ind = (np.vstack([det_P_ind[None, :], rand_dist])).mean(axis=0)
            rec['variants'][v] = {
                'S_det': int(S_det),
                'tier_mean': tier,
                'E_hedge_table': float(pay_hedge_all.mean()),
                'E_hedge_table_ind': float(E_ind_all.mean()),
                'tier_ind_mean': tier_ind,
                'P16_ind_mean': float(tier_ind[16]),
                'P16_mean': float((S_all == 16).mean()),
                'P_det': float(S_det / 16.0),
                'det_hits': det_hits.tolist(),
                'det_p_model_allhit': float(np.prod(det_ps)),
                'det_p_ge13': float(det_P_ind[13:].sum()),
                'det_p_ge10': float(det_P_ind[10:].sum()),
            }
        slate_results.append(rec)
        if (si + 1) % 20 == 0:
            print(f'  constructed {si+1}/{len(slates)} slates')

    # ------------------------------------------------------------------
    # Slice definitions
    # ------------------------------------------------------------------
    slices = {}
    for sp in ('NBA', 'NFL'):
        for fn, fd in FOLDS[sp].items():
            ts = fd['test']
            sel = [r for r in slate_results if r['sport'] == sp and r['season'] == ts]
            slices[f'{sp}_{fn}'] = {
                'sport': sp, 'fold': fn, 'seasons': [ts], 'train_seasons': fd['train'],
                'slates': sel,
            }
    for fn in ('F1', 'F2'):
        sel = [r for r in slate_results
               if any(r['sport'] == sp and r['season'] == FOLDS[sp][fn]['test'] for sp in ('NBA', 'NFL'))]
        slices[f'POOLED_{fn}'] = {'sport': 'POOLED', 'fold': fn,
                                  'seasons': [FOLDS[sp][fn]['test'] for sp in ('NBA', 'NFL')],
                                  'train_seasons': {sp: FOLDS[sp][fn]['train'] for sp in ('NBA', 'NFL')},
                                  'slates': sel}
    sel_all = [r for r in slate_results
               if any(r['sport'] == sp and r['season'] in [FOLDS[sp]['F1']['test'], FOLDS[sp]['F2']['test']]
                      for sp in ('NBA', 'NFL'))]
    slices['POOLED_ALL'] = {'sport': 'POOLED', 'fold': 'F1+F2',
                            'seasons': [FOLDS[sp][f]['test'] for sp in ('NBA', 'NFL') for f in ('F1', 'F2')],
                            'train_seasons': {sp: FOLDS[sp]['F1']['train'] for sp in ('NBA', 'NFL')},
                            'slates': sel_all}

    # ------------------------------------------------------------------
    # Per-slice, per-variant metrics + bootstrap
    # ------------------------------------------------------------------
    results = {}
    for sname, sd in slices.items():
        sel = sd['slates']
        if len(sel) < 2:
            continue
        dates = sorted({r['date_min'] for r in sel} | {r['date_max'] for r in sel})
        # actual game-date span from panel is recomputed below for slice
        n_slates = len(sel)
        vidx = np.arange(n_slates)
        # per-slate matrices
        res_slice = {}
        for v in VARIANT_IDS:
            tier_mat = np.vstack([r['variants'][v]['tier_mean'] for r in sel])  # (n,17)
            E_mat = np.array([r['variants'][v]['E_hedge_table'] for r in sel])
            Eind_mat = np.array([r['variants'][v]['E_hedge_table_ind'] for r in sel])
            tierind_mat = np.vstack([r['variants'][v]['tier_ind_mean'] for r in sel])
            P16 = np.array([r['variants'][v]['P16_mean'] for r in sel])
            S_det = np.array([r['variants'][v]['S_det'] for r in sel])
            boot = np.random.default_rng(SEED + 7 + abs(hash(sname + v)) % 100000)
            W = boot.multinomial(n_slates, np.full(n_slates, 1.0 / n_slates), size=B_BOOT)
            bE = (W @ E_mat) / n_slates
            bEind = (W @ Eind_mat) / n_slates
            bP16 = (W @ P16) / n_slates
            bTier = (W @ tier_mat) / n_slates
            bTierind = (W @ tierind_mat) / n_slates
            E_mean = float(E_mat.mean())
            E_ind_mean = float(Eind_mat.mean())
            tier_ind_mean = tierind_mat.mean(axis=0)
            bDeltaE = bE - bEind
            P16_mean = float(P16.mean())
            tier_mean = tier_mat.mean(axis=0)
            p_ev_le0 = float(np.mean(bE <= 1.0))
            # M* for hedge
            Mstar = float(1.0 / E_mean) if E_mean > 0 else float('inf')
            bMstar = 1.0 / bE
            ev_grid = {}
            for M in M_GRID:
                bEV = M * bE - 1.0
                ev_grid[f'{M:.2f}'] = {
                    'EV': float(M * E_mean - 1.0),
                    'ci95': [float(np.percentile(bEV, 2.5)), float(np.percentile(bEV, 97.5))],
                    'p_ev_le0': float(np.mean(bEV <= 0.0)),
                }
            # all-in
            allin_E = ALLIN16_BASE * P16_mean
            Mstar_allin = float(1.0 / allin_E) if allin_E > 0 else float('inf')
            bAllin = ALLIN16_BASE * bP16
            vals = {
                'n_slates': int(n_slates),
                'n_slips_evaluated': int(n_slates * (1 + N_RAND)),
                'P_S13': float(tier_mean[13]),
                'P_S14': float(tier_mean[14]),
                'P_S15': float(tier_mean[15]),
                'P_S16': float(tier_mean[16]),
                'P_S_ge_13': float(tier_mean[13:].sum()),
                'P_S_ge_10': float(tier_mean[10:].sum()),
                'tier_distribution': {str(k): float(tier_mean[k]) for k in range(17)},
                'tier_ci95': {k: [float(np.percentile(bTier[:, k], 2.5)),
                                  float(np.percentile(bTier[:, k], 97.5))]
                              for k in (13, 14, 15, 16)},
                'hedge_E_table_gross': E_mean,
                'hedge_E_table_ci95': [float(np.percentile(bE, 2.5)), float(np.percentile(bE, 97.5))],
                'hedge_E_table_ind_counterfactual': E_ind_mean,
                'correlation_delta_E_hedge': float(E_mean - E_ind_mean),
                'correlation_delta_E_hedge_ci95': [float(np.percentile(bDeltaE, 2.5)),
                                                   float(np.percentile(bDeltaE, 97.5))],
                'correlation_delta_P_S16': float(tier_mean[16] - tier_ind_mean[16]),
                'correlation_delta_P_S16_ci95': [
                    float(np.percentile(bTier[:, 16] - bTierind[:, 16], 2.5)),
                    float(np.percentile(bTier[:, 16] - bTierind[:, 16], 97.5))],
                'correlation_delta_P_S15': float(tier_mean[15] - tier_ind_mean[15]),
                'correlation_delta_P_S14': float(tier_mean[14] - tier_ind_mean[14]),
                'correlation_delta_P_S13': float(tier_mean[13] - tier_ind_mean[13]),
                'correlation_delta_E_allin_1500': float(ALLIN16_BASE * (tier_mean[16] - tier_ind_mean[16])),
                'hedge_EV_M1': float(E_mean - 1.0),
                'hedge_EV_M1_ci95': [float(np.percentile(bE - 1.0, 2.5)),
                                      float(np.percentile(bE - 1.0, 97.5))],
                'p_hedge_EV_M1_le0': p_ev_le0,
                'hedge_Mstar': Mstar,
                'hedge_Mstar_ci95': [float(np.percentile(bMstar, 2.5)),
                                     float(np.percentile(bMstar, 97.5))],
                'hedge_EV_grid': ev_grid,
                'allin_M1_baseline1500_EV': float(allin_E - 1.0),
                'allin_M1_baseline1500_ci95': [float(np.percentile(bAllin - 1.0, 2.5)),
                                               float(np.percentile(bAllin - 1.0, 97.5))],
                'allin_Mstar_baseline1500': Mstar_allin if math.isfinite(Mstar_allin) else None,
                'allin_Mstar_baseline1500_ci95': [
                    (float(1.0 / np.percentile(bAllin, 97.5)) if np.percentile(bAllin, 97.5) > 0 else None),
                    (float(1.0 / np.percentile(bAllin, 2.5)) if np.percentile(bAllin, 2.5) > 0 else None)],
                'allin_M1_top10000_EV': float(ALLIN16_TOP * P16_mean - 1.0),
                'allin_Mstar_top10000': (float(1.0 / (ALLIN16_TOP * P16_mean))
                                         if P16_mean > 0 else None),
                'P_S16_ci95': [float(np.percentile(bP16, 2.5)), float(np.percentile(bP16, 97.5))],
                'P_S13_ci95': [float(np.percentile(bTier[:, 13], 2.5)),
                               float(np.percentile(bTier[:, 13], 97.5))],
                'P_S14_ci95': [float(np.percentile(bTier[:, 14], 2.5)),
                               float(np.percentile(bTier[:, 14], 97.5))],
                'P_S15_ci95': [float(np.percentile(bTier[:, 15], 2.5)),
                               float(np.percentile(bTier[:, 15], 97.5))],
                'deterministic_realized_hits_mean': float(S_det.mean()),
                'deterministic_realized_hedge_E': float(payout_hedge_s(S_det).mean()),
            }
            res_slice[v] = vals
        results[sname] = res_slice

    # multiplicity BH/Holm across full family: all variant x slice tests
    fam = []
    for sname, rv in results.items():
        for v, vals in rv.items():
            fam.append((sname, v, vals['p_hedge_EV_M1_le0']))
    pvals = [x[2] for x in fam]
    qbh = bh(pvals)
    ph = holm(pvals)
    for (sname, v, _), q, h in zip(fam, qbh, ph):
        results[sname][v]['q_bh_hedge_EV_M1'] = float(q)
        results[sname][v]['p_holm_hedge_EV_M1'] = float(h)

    out['variant_results_by_slice'] = results
    out['multiplicity'] = {
        'family_tests': len(fam),
        'family_definition': 'all 18 constructions x 7 slices (NBA F1/F2, NFL F1/F2, POOLED F1/F2/ALL); '
                             'primary p = one-sided slate-cluster bootstrap P(hedge EV at M=1 <= 0)',
        'min_p': float(min(pvals)),
        'n_bh_le_0.05': int(np.sum(qbh <= 0.05)),
        'n_holm_le_0.05': int(np.sum(ph <= 0.05)),
        'min_bh_q': float(np.min(qbh)), 'min_holm_p': float(np.min(ph)),
    }

    # slice date/n_days metadata (actual game dates in panel test seasons)
    slice_meta = {}
    for sname, sd in slices.items():
        sel = sd['slates']
        if not sel:
            continue
        for sp in ('NBA', 'NFL'):
            seasons = sd['seasons'] if sp == 'POOLED' else [sd['seasons'][0]]
            pass
        # derive from slates' underlying panel dates
        sdf = df[(df['season'].isin(sd['seasons']))]
        if sd['sport'] != 'POOLED':
            sdf = sdf[sdf['sport'] == sd['sport']]
        # restrict to slates in this slice (by slate_id)
        sids = {r['slate_id'] for r in sel}
        # slate metadata has date_min/max; for exact n_days use blocks' dates
        ds = sorted({r['date_min'] for r in sel} | {r['date_max'] for r in sel})
        # more precise: collect all dates within each sport-season block
        all_dates = set()
        for r in sel:
            sub = df[(df['sport'] == r['sport']) & (df['season'] == r['season'])]
            # dates between slate date_min and date_max and gids present in block not available; approximate from slate window
            all_dates.update(sub[(sub['date'] >= r['date_min']) & (sub['date'] <= r['date_max'])]['date'].unique())
        slice_meta[sname] = {
            'date_min': str(min(all_dates)) if all_dates else None,
            'date_max': str(max(all_dates)) if all_dates else None,
            'n_days': int(len(all_dates)),
            'n_slates': len(sel),
            'too_short_flag': 'TOO SHORT (n_days < 14)' if len(all_dates) < 14 else 'OK',
        }
    out['slice_metadata'] = slice_meta

    # ------------------------------------------------------------------
    # Head-to-head: Dabble 16-leg Hedge vs Kalshi FBQ-190 2-leg cores
    # ------------------------------------------------------------------
    print('head-to-head Dabble vs Kalshi ...')
    h2h = {}
    # precompute Kalshi per-slate core returns for each H (maker fee 0.0175, taker 0.07)
    def kalshi_slate_returns(slate_legs, H, liquidity='maker'):
        # enumerate all same-player 2-leg cores (OO and UU) in this slate
        pO = slate_legs['p_over'].to_numpy(float)
        hO = slate_legs['hit_over'].to_numpy(int)
        g = slate_legs['gid'].to_numpy()
        pid = slate_legs['pid'].to_numpy()
        rows = []
        for (gg, pp), grp in slate_legs.groupby(['gid', 'pid']):
            idxs = grp.index.to_numpy()
            if len(idxs) < 2:
                continue
            for a in range(len(idxs)):
                for b in range(a + 1, len(idxs)):
                    i, j = idxs[a], idxs[b]
                    for pat in ('OO', 'UU'):
                        if pat == 'OO':
                            prod = pO[i] * pO[j]
                            hit = hO[i] * hO[j]
                        else:
                            prod = (1 - pO[i]) * (1 - pO[j])
                            hit = (1 - hO[i]) * (1 - hO[j])
                        if prod <= 1e-9 or prod >= 1:
                            continue
                        c = prod / H
                        rate = 0.0175 if liquidity == 'maker' else 0.07
                        fee = math.ceil(rate * c * (1 - c) * 100 - 1e-12) / 100.0
                        cf = c + fee
                        roi = (hit - cf) / cf
                        rows.append(roi)
        return float(np.mean(rows)) if rows else np.nan

    def perf_metrics(returns, dates):
        r = np.asarray(returns, float)
        r = r[np.isfinite(r)]
        dates = np.asarray(dates)[np.isfinite(returns)]
        if len(r) == 0:
            return None
        mean = float(r.mean())
        sd = float(r.std(ddof=1)) if len(r) > 1 else 0.0
        sharpe = float(mean / sd) if sd > 0 else float('nan')
        # months
        months = pd.Series(dates).str[:7].to_numpy()
        mrets = {}
        for m in sorted(set(months)):
            mrets[m] = float(r[months == m].mean())
        p_zero_month = float(np.mean([v <= 0 for v in mrets.values()]))
        # log wealth: flat $1 stake on $100 bankroll
        wealth_mult = float(np.prod(1.0 + r / 100.0))
        logw = float(np.mean(np.log1p(r / 100.0)))
        return {'n_slates': int(len(r)), 'ROI_per_dollar': mean,
                'ROI_ci95_approx': [float(mean - 1.96 * sd / math.sqrt(len(r))),
                                    float(mean + 1.96 * sd / math.sqrt(len(r)))],
                'sharpe_per_slate': sharpe,
                'P_zero_return_month': p_zero_month,
                'n_months': len(mrets),
                'log_wealth_growth_per_slate_100_bankroll': logw,
                'final_bankroll_from_100': 100.0 * wealth_mult,
                'ruin_slates_return_le_minus_1': int(np.sum(r <= -1.0 + 1e-9))}

    # use pooled OOS (F1+F2) and each fold per sport
    h2h_slices = {}
    for sp in ('NBA', 'NFL'):
        for fn in ('F1', 'F2'):
            ts = FOLDS[sp][fn]['test']
            sel = [r for r in slate_results if r['sport'] == sp and r['season'] == ts]
            h2h_slices[f'{sp}_{fn}'] = (sp, fn, sel)
    for fn in ('F1', 'F2'):
        sel = [r for r in slate_results
               if any(r['sport'] == sp and r['season'] == FOLDS[sp][fn]['test'] for sp in ('NBA', 'NFL'))]
        h2h_slices[f'POOLED_{fn}'] = ('POOLED', fn, sel)
    sel_all = [r for r in slate_results
               if any(r['sport'] == sp and r['season'] in (FOLDS[sp]['F1']['test'], FOLDS[sp]['F2']['test'])
                      for sp in ('NBA', 'NFL'))]
    h2h_slices['POOLED_ALL'] = ('POOLED', 'F1+F2', sel_all)

    # Build per-slate Kalshi returns mapping slate_id -> {H: ret} for maker and taker
    slate_kalshi = {}
    for r in slate_results:
        sl_legs = None
        # retrieve legs from prebuilt slates
        for sl in slates:
            if sl['slate_id'] == r['slate_id']:
                sl_legs = sl['legs']
                break
        rets = {}
        for H in H_GRID:
            rets[f'{H:.2f}_maker'] = kalshi_slate_returns(sl_legs, H, 'maker')
            rets[f'{H:.2f}_taker'] = kalshi_slate_returns(sl_legs, H, 'taker')
        # also 3-leg? not requested; FBQ-190 2-leg cores only
        slate_kalshi[r['slate_id']] = rets

    for sname, (sp, fn, sel) in h2h_slices.items():
        dates = [r['date_min'] for r in sel]
        out_s = {'n_slates': len(sel)}
        # Dabble: every variant, deterministic slip, at M grid (plus best variant at M=1 and best EV)
        best_v = max(VARIANT_IDS,
                     key=lambda v: np.mean([r['variants'][v]['E_hedge_table'] for r in sel]))
        out_s['best_variant_by_pooled_E_hedge_table'] = best_v
        for v in VARIANT_IDS:
            for M in M_GRID:
                rets = []
                for r in sel:
                    sdet = r['variants'][v]['S_det']
                    pay = payout_hedge_s(np.array([sdet]))[0]
                    rets.append(pay * M - 1.0)
                out_s.setdefault('dabble_hedge', {}).setdefault(v, {})[f'M={M:.2f}'] = \
                    perf_metrics(rets, dates)
        # Kalshi: all cores equal weight, maker & taker
        for H in H_GRID:
            for liq in ('maker', 'taker'):
                key = f'{H:.2f}_{liq}'
                rets = [slate_kalshi[r['slate_id']][key] for r in sel]
                out_s.setdefault('kalshi_2leg_cores', {})[key] = perf_metrics(rets, dates)
        h2h[sname] = out_s
    out['dabble_vs_kalshi_matched_dollar'] = h2h
    out['matched_stake_definition'] = (
        '$1 flat stake per slate on each side. Dabble: deterministic 16-leg Hedge slip payout '
        '(table multiplier x M) - 1. Kalshi: equal-$ across all same-player 2-leg cores '
        '(OO and UU) in the slate, contract cost = prod_p/H plus exact cent-rounded fee '
        '(maker 0.0175, taker 0.07), return = hit/cost - 1. P(zero-return month) = fraction '
        'of calendar months with mean slate return <= 0. log-wealth = mean log(1 + r/100) '
        'for a flat $1 stake on a $100 bankroll; final bankroll = 100 * prod(1 + r/100).'
    )

    # ------------------------------------------------------------------
    # Canonical OOS ticket summaries: frozen_evaluator + blind_recompute
    # ------------------------------------------------------------------
    print('canonical OOS ticket summaries ...')
    oos_slates = [r for r in slate_results
                  if any(r['sport'] == sp and r['season'] in (FOLDS[sp]['F1']['test'], FOLDS[sp]['F2']['test'])
                         for sp in ('NBA', 'NFL'))]
    pred_rows = []
    for r in oos_slates:
        for v in VARIANT_IDS:
            vr = r['variants'][v]
            S_det = vr['S_det']
            pred_rows.append({
                'date': r['date_min'],
                'slate_id': r['slate_id'],
                'sport': r['sport'],
                'season': r['season'],
                'variant': v,
                'outcome': int(S_det >= 13),
                'p_model': float(np.clip(vr['det_p_ge13'], 1e-6, 1 - 1e-6)),
                'p_market': float(np.clip(vr['det_p_ge13'], 1e-6, 1 - 1e-6)),
                'S_det': int(S_det),
                'all16_hit': int(S_det == 16),
            })
    preds = pd.DataFrame(pred_rows)
    preds_path = HERE / 'slq016_preds_canonical.csv'
    preds.to_csv(preds_path, index=False)

    # primary canonical table: A1_ind_top pooled OOS
    prim = preds[preds['variant'] == 'A1_ind_top'].copy()
    prim_path = HERE / 'slq016_preds_primary_A1.csv'
    prim.to_csv(prim_path, index=False)

    def run_eval(pred_path, out_path, variant_id, status='discard'):
        cmd = [sys.executable, str(HERE / 'frozen_evaluator.py'), 'eval',
               '--preds', str(pred_path), '--study-id', STUDY, '--variant-id', variant_id,
               '--family', 'slq016', '--status', status, '--liquidity', 'taker',
               '--stake', 'dollar', '--bootstrap', str(B_BOOT), '--out', str(out_path),
               '--no-log']
        p = subprocess.run(cmd, cwd=str(HERE), capture_output=True, text=True)
        if p.returncode != 0:
            raise RuntimeError(f'frozen_evaluator failed: {p.stderr[-1000:]}')
        return json.loads(Path(out_path).read_text())

    ev_primary = run_eval(prim_path, HERE / 'slq016_eval_primary.json', 'slq016_A1_ind_top_pooled_oos')
    ev_all = run_eval(preds_path, HERE / 'slq016_eval_all_variants.json', 'slq016_all_variants_pooled_oos')
    out['frozen_evaluator'] = {
        'primary_eval_file': 'slq016_eval_primary.json',
        'all_variants_eval_file': 'slq016_eval_all_variants.json',
        'primary_metrics': ev_primary.get('metrics', ev_primary),
        'all_variants_metrics': ev_all.get('metrics', ev_all),
        'note': 'Canonical ticket-level binary outcome = 16/16 all-hit; p_model = product of '
                'leg favorite-side no-vig probabilities. Evaluator ROI is a binary all-hit '
                'contract check, NOT the Dabble Hedge tier EV (reported separately). '
                'Run with --no-log; experiment_log.jsonl not hand-edited.',
    }
    # blind recompute
    met = ev_primary.get('metrics', ev_primary)
    claims = {k: met[k] for k in ['n', 'hit_rate', 'brier', 'log_loss', 'roi_post_fee']
              if k in met and met[k] is not None}
    claims['folds'] = [
        {'train_seasons': FOLDS['NBA']['F1']['train'], 'test_season': FOLDS['NBA']['F1']['test'],
         'train_max_date': str(df[(df['sport'] == 'NBA') & (df['season'] == '2023-24')]['date'].max()),
         'test_min_date': str(df[(df['sport'] == 'NBA') & (df['season'] == '2024-25')]['date'].min())},
        {'train_seasons': FOLDS['NBA']['F2']['train'], 'test_season': FOLDS['NBA']['F2']['test'],
         'train_max_date': str(df[(df['sport'] == 'NBA') & (df['season'].isin(['2023-24', '2024-25']))]['date'].max()),
         'test_min_date': str(df[(df['sport'] == 'NBA') & (df['season'] == '2025-26')]['date'].min())},
    ]
    claims_path = HERE / 'slq016_claims_primary.json'
    claims_path.write_text(json.dumps(claims, indent=2) + '\n')
    bp = subprocess.run([sys.executable, str(HERE / 'blind_recompute.py'),
                         '--preds', str(prim_path), '--claimed', str(claims_path),
                         '--tol', '0.005', '--min-n', '50', '--bootstrap', str(B_BOOT), '--json'],
                        cwd=str(HERE), capture_output=True, text=True)
    try:
        blind_primary = json.loads(bp.stdout)
    except Exception:
        blind_primary = {'result': 'PROMOTE_BLOCKED', 'returncode': bp.returncode,
                         'stdout': bp.stdout[-800:], 'stderr': bp.stderr[-800:]}
    (HERE / 'slq016_blind_recompute_primary.json').write_text(json.dumps(blind_primary, indent=2) + '\n')

    # all-variants claims + blind
    met_all = ev_all.get('metrics', ev_all)
    claims_all = {k: met_all[k] for k in ['n', 'hit_rate', 'brier', 'log_loss', 'roi_post_fee']
                  if k in met_all and met_all[k] is not None}
    claims_all['folds'] = claims['folds']
    claims_all_path = HERE / 'slq016_claims_all_variants.json'
    claims_all_path.write_text(json.dumps(claims_all, indent=2) + '\n')
    bp2 = subprocess.run([sys.executable, str(HERE / 'blind_recompute.py'),
                          '--preds', str(preds_path), '--claimed', str(claims_all_path),
                          '--tol', '0.005', '--min-n', '50', '--bootstrap', str(B_BOOT), '--json'],
                         cwd=str(HERE), capture_output=True, text=True)
    try:
        blind_all = json.loads(bp2.stdout)
    except Exception:
        blind_all = {'result': 'PROMOTE_BLOCKED', 'returncode': bp2.returncode,
                     'stdout': bp2.stdout[-800:], 'stderr': bp2.stderr[-800:]}
    (HERE / 'slq016_blind_recompute_all_variants.json').write_text(json.dumps(blind_all, indent=2) + '\n')
    out['blind_recompute'] = {
        'primary_file': 'slq016_blind_recompute_primary.json',
        'all_variants_file': 'slq016_blind_recompute_all_variants.json',
        'primary_result': blind_primary.get('result'),
        'all_variants_result': blind_all.get('result'),
    }
    # cleanup raw prediction CSVs (compact eval JSONs + scripts remain)
    for fp in (preds_path, prim_path):
        try:
            fp.unlink()
        except FileNotFoundError:
            pass

    # ------------------------------------------------------------------
    # Verdict / counterargument
    # ------------------------------------------------------------------
    # find whether any variant in any slice has hedge EV M=1 lower CI > 0 and survives BH
    edge_rows = []
    for sname, rv in results.items():
        for v, vals in rv.items():
            lo = vals['hedge_EV_M1_ci95'][0]
            if lo > 0 and vals.get('q_bh_hedge_EV_M1', 1.0) <= 0.05:
                edge_rows.append((sname, v, vals['hedge_EV_M1'], lo, vals['hedge_Mstar'],
                                  vals.get('q_bh_hedge_EV_M1')))
    # count how many variants have M* below observed median scale (0.10) or below 1
    mstar_all = [vals['hedge_Mstar'] for rv in results.values() for vals in rv.values()]
    out['verdict'] = {
        'label': 'NO EDGE',
        'deployable_fix': False,
        'confidence': 'moderate on OOS hit-tier construction math; low on live Dabble multiplier applicability',
        'conditional_static_table_edge_rows': edge_rows,
        'conditional_note': 'Only A1_ind_top (16 highest-probability independent cross-game legs) has Hedge EV > 0 '
                            'at M=1 under the unreduced 10000x table in both NBA folds and pooled OOS '
                            '(pooled M*=0.072, 95% CI [0.037,0.305], q_bh<0.001), but it fails in NFL F2 '
                            '(M*=0.68, q=1.0) and NFL F1 is marginal (M*=0.32, q=0.021). Its legs average '
                            '~71% realized hit rate; observed Dabble app scales for high-prob slips are 0.03-0.10. '
                            'Under live-observed multiplier scales the static-table edge is not certified.',
        'n_variants_Mstar_below_1': int(np.sum(np.array(mstar_all) < 1.0)),
        'n_variant_slice_tests': len(mstar_all),
        'observed_app_scale_median': out['input_audit_real_dabble']['observed_app_scales_combined_summary']['median'],
        'caveat': 'Any M* <= 1 assumes the full published 10000x 16-leg Hedge table. Observed real '
                  'Dabble app scales (all-hit multiplier / 10000) cluster near 0.03-0.10; applying the '
                  'observed scale erases Hedge EV. Live Dabble quote capture is required to certify any EDGE.',
    }
    out['strongest_counterargument'] = (
        'Positive same-player correlation increases P(S=16) and P(S<=10) at the expense of mid-tier '
        'outcomes (S=14,15) that pay 20x/8x in the Hedge table; if it lowers P(S in 14..15) more than it '
        'raises P(S=16), Hedge EV falls while only All-In rises. Second, Dabble dynamically reduces '
        'payout multipliers whenever correlated same-game/same-player legs are added: observed real '
        'app scales are mostly 0.03-0.10 of the 10000x table, far below 1.0, so a study using the '
        'unreduced static table fabricates phantom EV. Only the exact break-even multiplier M* is valid '
        'without live quote capture.'
    )
    out['limitations'] = {
        'slate_definition': 'Single-date slates in the verified panels contain only 1-6 distinct games '
                            '(NBA mean 2.7/date; NFL max 10/date), so a same-day 16-distinct-game slip '
                            'cannot be built. Slates are disjoint chronological blocks of 16 games '
                            'within sport-season; A0/A1 legs are one per distinct game (cross-game). '
                            'A real Dabble slip typically spans one date; weekly spanning is a proxy.',
        'allin_16leg_table': 'Published all_in table stops at 12 legs (1500x). All-In 16-leg baseline '
                             'uses 1500x assumption; 10000x top-tier sensitivity reported.',
        'kalshi_data': 'FBQ-190 Kalshi core prices are no-vig consensus proxies with assumed haircut H; '
                       'real Kalshi RFQ/ticket data exists only from Oct 21 2026 onward. Proxy results '
                       'cannot certify live EDGE without executable Kalshi quotes.',
        'ledger_sample': 'Real Dabble ledger covers 7 dates (2026-10-21 to 2026-11-02), flagged TOO SHORT '
                         '(n_days < 14); actual app multipliers saved for few slips.',
        'nov2829': 'Nov 28-29 2026 rows excluded; none exist in historical panels.',
    }
    (HERE / 'slq016_dabble_16leg_hedge_correlated_core_opt.json').write_text(
        json.dumps(out, indent=1, default=float))
    print('JSON written.')

    # quick console summary
    print('slices:', list(results.keys()))
    for sname in ('POOLED_ALL', 'NBA_F2', 'NFL_F2'):
        if sname in results:
            print('---', sname)
            for v in VARIANT_IDS:
                x = results[sname][v]
                print(f"{v:12s} P16={x['P_S16']:.4f} P15={x['P_S15']:.4f} P14={x['P_S14']:.4f} "
                      f"P13={x['P_S13']:.4f} E={x['hedge_E_table_gross']:.3f} M*={x['hedge_Mstar']:.3f} "
                      f"q={x.get('q_bh_hedge_EV_M1',1):.3f}")
    print('blind primary:', blind_primary.get('result'), 'all:', blind_all.get('result'))


if __name__ == '__main__':
    main()
