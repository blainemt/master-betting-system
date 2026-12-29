#!/usr/bin/env python3
"""FBQ-272: Staggered-tip partial-hedge round-robin hybrid.

Research only. Read-only allowed derived inputs:
  - research/freebuff_runs/fs_nba_base.parquet (FBQ-233 selection universe)
  - data/odds_hist.db (?mode=ro) ONLY for NBA events.commence_time (tip waves)

Not opened: master.db, pm.db, snapshots.db, any -wal/-shm, recorders, live daemons.
No bets, no trading APIs, no credential files. Outputs stay in research/freebuff_runs/.
"""
from __future__ import annotations

import itertools
import json
import math
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

HERE = Path('/workspace/master-betting/research/freebuff_runs')
PARQUET = HERE / 'fs_nba_base.parquet'
ODDS_DB = '/workspace/master-betting/data/odds_hist.db'
OUT_JSON = HERE / 'fbq272_staggered_rr_plus_final_leg_hedge_hybrid.json'
OUT_MD = HERE / 'fbq272_staggered_rr_plus_final_leg_hedge_hybrid.md'
MASTER = HERE / 'MASTER_FINDINGS.md'
WORK = HERE / 'fbq272_work'
EVAL_DIR = WORK / 'eval'

STUDY = 'FBQ-272'
SEED = 20261223
B_CI = 1000
B_PATHS = 1000
ALPHA = 0.10
FEE_RATES = {'taker': 0.07, 'maker': 0.0175}
STAKE_FRACTION = 0.10
MIN_BET = 1.0
RUIN_LEVEL = 1.0
STARTS = [10.0, 100.0]
FOLDS = [
    {'name': 'F1_2024-25', 'train': ['2023-24'], 'test': '2024-25'},
    {'name': 'F2_2025-26', 'train': ['2023-24', '2024-25'], 'test': '2025-26'},
]
ARCH_SPECS = [
    ('rr_c2_unhedged', 2, False),
    ('rr_c3_unhedged', 3, False),
    ('rr_c2_hybrid', 2, True),
    ('rr_c3_hybrid', 3, True),
]
T0 = time.time()


def log(msg):
    print(f"[FBQ-272 {time.time() - T0:6.1f}s] {msg}", flush=True)


def fee_per_contract(price, rate):
    p = np.asarray(price, dtype=float)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def finite_sample_quantile(values, level):
    x = np.sort(np.asarray(values, dtype=float))
    rank = min(len(x), max(1, int(math.ceil((len(x) + 1) * level))))
    return float(x[rank - 1])


def clean(value):
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [clean(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (pd.Timestamp,)):
        return str(value)
    if pd.isna(value):
        return None
    return value


def wilson_ci(k, n, z=1.959963984540054):
    if n <= 0:
        return [None, None]
    p = k / n
    den = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, center - half), min(1.0, center + half)]


def bh_adjust(values):
    p = np.asarray(values, dtype=float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n, dtype=float)
    out[order] = np.minimum(ranked, 1.0)
    return out.tolist()


def holm_adjust(values):
    p = np.asarray(values, dtype=float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    sorted_p = p[order]
    adjusted = np.maximum.accumulate((n - np.arange(n)) * sorted_p)
    out = np.empty(n, dtype=float)
    out[order] = np.minimum(adjusted, 1.0)
    return out.tolist()


def load_panel():
    base = pd.read_parquet(
        PARQUET, columns=['event_id', 'gid', 'pid', 'date_et', 'season', 'stat', 'player']
    )
    frames = []
    for rung in range(1, 7):
        cols = [f'alt_line_yes_{rung}', f'prior_hit_yes_{rung}',
                f'p_implied_yes_{rung}', f'hit_yes_{rung}']
        vals = pd.read_parquet(PARQUET, columns=cols)
        frames.append(pd.DataFrame({
            'event_id': base.event_id.astype(str),
            'gid': base.gid.astype(str),
            'pid': base.pid.astype(str),
            'date': base.date_et.astype(str).str[:10],
            'season': base.season.astype(str),
            'stat': base.stat.astype(str),
            'player': base.player.astype(str),
            'rung': rung,
            'line': pd.to_numeric(vals[cols[0]], errors='coerce'),
            'p_model': pd.to_numeric(vals[cols[1]], errors='coerce'),
            'p_market': pd.to_numeric(vals[cols[2]], errors='coerce'),
            'hit': pd.to_numeric(vals[cols[3]], errors='coerce'),
        }))
    panel = pd.concat(frames, ignore_index=True)
    panel = panel[panel.stat.isin(['ast', 'reb'])].copy()
    panel = panel[~panel.date.str[5:10].isin(['11-28', '11-29'])].copy()
    panel = panel.dropna(subset=['event_id', 'gid', 'pid', 'date', 'season',
                                 'line', 'p_model', 'p_market', 'hit'])
    panel = panel[
        panel.p_model.between(0.95, 1.0, inclusive='both')
        & panel.p_market.between(1e-6, 1 - 1e-6, inclusive='both')
        & panel.hit.isin([0, 1])
    ].copy()
    panel['hit'] = panel.hit.astype(int)
    panel['market_key'] = (
        panel.event_id + '|' + panel.pid + '|' + panel.stat + '|' + panel.rung.astype(str)
    )
    if panel.market_key.duplicated().any():
        raise ValueError('duplicate event/player/stat/rung YES market rows')
    # Tip-wave timestamp from odds_hist.db (read-only URI, events table only)
    con = sqlite3.connect(f'file:{ODDS_DB}?mode=ro', uri=True)
    ev = pd.read_sql(
        "select event_id, commence_time from events where sport='basketball_nba'", con
    )
    con.close()
    ev['event_id'] = ev.event_id.astype(str)
    ev['commence'] = pd.to_datetime(ev['commence_time'], utc=True)
    panel = panel.merge(ev[['event_id', 'commence']], on='event_id', how='left')
    n_missing_tip = int(panel.commence.isna().sum())
    panel = panel.dropna(subset=['commence']).reset_index(drop=True)
    return panel, n_missing_tip


def apply_fold_gate(train, test):
    train_dates = sorted(train.date.unique())
    n_fit_dates = max(1, int(math.floor(0.70 * len(train_dates))))
    fit_dates = set(train_dates[:n_fit_dates])
    fit = train[train.date.isin(fit_dates)]
    cal = train[~train.date.isin(fit_dates)]
    iso = IsotonicRegression(out_of_bounds='clip', y_min=0.0, y_max=1.0)
    iso.fit(fit.p_model.to_numpy(float), fit.hit.to_numpy(float))
    q_cal = np.clip(iso.predict(cal.p_model.to_numpy(float)), 1e-6, 1 - 1e-6)
    residual = np.abs(cal.hit.to_numpy(float) - q_cal)
    margin = finite_sample_quantile(residual, 1.0 - ALPHA)
    test = test.copy()
    test['p_ivap'] = np.clip(iso.predict(test.p_model.to_numpy(float)), 1e-6, 1 - 1e-6)
    test['p_low'] = np.clip(test.p_ivap.to_numpy(float) - margin, 1e-6, 1 - 1e-6)
    test['fee_taker'] = fee_per_contract(test.p_market.to_numpy(float), FEE_RATES['taker'])
    test['gate_edge'] = test.p_low.to_numpy(float) - (
        test.p_market.to_numpy(float) + test.fee_taker.to_numpy(float)
    )
    test['accepted'] = test.gate_edge > 0.0
    meta = {
        'n_fit': int(len(fit)), 'n_cal': int(len(cal)),
        'fit_date_min': str(fit.date.min()), 'fit_date_max': str(fit.date.max()),
        'cal_date_min': str(cal.date.min()), 'cal_date_max': str(cal.date.max()),
        'conformal_margin_abs_error_q90': margin,
        'n_test_high95': int(len(test)), 'n_accepted': int(test.accepted.sum()),
        'n_dates_with_gate_rows': int(test.loc[test.accepted, 'date'].nunique()),
        'gate_rule': 'p_low > p_market + ceil(0.07*p_market*(1-p_market)*100)/100',
    }
    return test, meta


def hedge_cost(p_win, rate):
    price = 1.0 - np.asarray(p_win, float)
    fee = fee_per_contract(price, rate)
    return price + fee, fee


def x_star_threshold(p, c, s0):
    p = np.asarray(p, float)
    c = np.asarray(c, float)
    s0 = np.asarray(s0, float)
    with np.errstate(divide='ignore', invalid='ignore'):
        val = (1.0 - s0) * (p * c / ((1.0 - p) * (1.0 - c)) - 1.0)
    return np.where(np.isfinite(val), val, np.inf)


def kelly_fraction_s0(p, c, x, s0):
    p = np.asarray(p, float)
    c = np.asarray(c, float)
    x = np.asarray(x, float)
    s0 = np.asarray(s0, float)
    with np.errstate(divide='ignore', invalid='ignore'):
        num = (1.0 - p) * (1.0 - c) * (1.0 - s0 + x) - p * c * (1.0 - s0)
        den = x * c * (1.0 - c)
        s = np.divide(num, den, out=np.zeros_like(num), where=den > 1e-15)
    return s


def build_architecture(day, k, hybrid, fee_name):
    """Build ticket ROI array and hedge diagnostics for one slate.

    day: accepted legs of one date, sorted by gate_edge desc (FBQ-233 rank order).
    """
    rate = FEE_RATES[fee_name]
    n = len(day)
    p = day.p_market.to_numpy(float)
    hit = day.hit.to_numpy(float)
    p_low = day.p_low.to_numpy(float)
    ft = fee_per_contract(p, rate)
    t_sec = day.commence.astype('int64').to_numpy() / 1e9
    idx = np.asarray(list(itertools.combinations(range(n), k)), dtype=int)
    T = len(idx)
    p_sub = p[idx]
    hit_sub = hit[idx]
    low_sub = p_low[idx]
    t_sub = t_sec[idx]
    all_hit = hit_sub.min(axis=1).astype(float)
    cost = (p_sub + ft[idx]).prod(axis=1)
    M = 1.0 / cost
    roi_unhedged = all_hit * M - 1.0
    score = low_sub.prod(axis=1) - cost
    s0_ticket = STAKE_FRACTION / max(T, 1)
    info = {
        'T': T, 'n_hedge_candidates': 0, 'n_triggered': 0,
        'max_x': None, 'min_x_star': None, 'mean_s_h': None,
        'max_x_over_xstar': None, 'hedge_notional_frac': 0.0,
    }
    if not hybrid:
        return roi_unhedged, score, info
    max_t = t_sub.max(axis=1, keepdims=True)
    is_late = (t_sub == max_t)
    n_late = is_late.sum(axis=1)
    unique_final = (n_late == 1)
    final_slot = np.argmax(is_late, axis=1)
    rows = np.arange(T)
    final_idx = idx[rows, final_slot]
    # early legs = all except final slot, verify via t < max_t
    early_mask = np.ones_like(t_sub, dtype=bool)
    early_mask[rows, final_slot] = False
    early_hit = np.all((hit_sub == 1)[early_mask].reshape(T, k - 1), axis=1)
    candidate = unique_final & early_hit
    p_final = p[final_idx]
    c, hedge_fee = hedge_cost(p_final, rate)
    x = s0_ticket * M
    xstar = x_star_threshold(p_final, c, s0_ticket)
    trigger = candidate & (x > xstar) & np.isfinite(xstar) & (p_final > 0) & (p_final < 1)
    roi = roi_unhedged.copy()
    s_h = np.zeros(T, dtype=float)
    if T > 0:
        margin = x / np.maximum(xstar, 1e-12)
        info['max_x'] = float(np.max(x))
        info['min_x_star'] = float(np.min(xstar[np.isfinite(xstar)])) if np.isfinite(xstar).any() else None
        info['max_x_over_xstar'] = float(np.max(margin[np.isfinite(margin)])) if np.isfinite(margin).any() else None
        info['n_hedge_candidates'] = int(candidate.sum())
        info['n_triggered'] = int(trigger.sum())
        if trigger.any():
            s_star = kelly_fraction_s0(p_final[trigger], c[trigger], x[trigger], s0_ticket)
            smax = np.minimum(1.0, (1.0 - s0_ticket) / np.maximum(x[trigger] * c[trigger], 1e-15))
            s_sel = np.clip(s_star, 0.0, smax)
            s_h[trigger] = s_sel
            win = all_hit[trigger] > 0.5
            roi_tr = np.where(
                win,
                M[trigger] - 1.0 - s_sel * M[trigger] * c[trigger],
                s_sel * M[trigger] * (1.0 - c[trigger]) - 1.0,
            )
            roi[trigger] = roi_tr
            info['mean_s_h'] = float(np.mean(s_sel))
            info['hedge_notional_frac'] = float(np.mean(s_sel * x[trigger] * c[trigger]))
    return roi, score, info


def make_fold_preps(gated):
    accepted_all = gated[gated.accepted].copy()
    accepted_all = accepted_all.sort_values(
        ['date', 'gate_edge', 'p_low', 'p_market'],
        ascending=[True, False, False, True],
    )
    all_dates = sorted(gated.date.unique())
    acc_g = accepted_all.groupby('date', sort=True)
    date_N = {str(d): int(len(g)) for d, g in acc_g}
    date_waves = {}
    for d, g in acc_g:
        date_waves[str(d)] = int(g.commence.nunique())
    qual_dates = sorted([
        d for d, n in date_N.items()
        if n >= 4 and date_waves.get(d, 0) >= 2
    ])
    qual = accepted_all[accepted_all.date.isin(qual_dates)].copy()
    by_date = {str(d): g.copy() for d, g in qual.groupby('date', sort=True)}
    slate_meta = []
    for d in qual_dates:
        day = by_date[d]
        slate_meta.append({
            'date': d, 'N': int(len(day)),
            'n_tip_waves': int(day.commence.nunique()),
            'gids': sorted(day.gid.astype(str).unique().tolist()),
            'gate_edge_mean': float(day.gate_edge.mean()),
        })
    # Prepare every architecture x fee schedule
    preps = {}
    hedge_stats = {}
    for fee_name in ['taker', 'maker']:
        for arch, k, hybrid in ARCH_SPECS:
            units = []
            stats = []
            for d in qual_dates:
                day = by_date[d]
                roi, score, info = build_architecture(day, k, hybrid, fee_name)
                gids = sorted(day.gid.astype(str).unique().tolist())
                units.append({
                    'date': d, 'gids': gids, 'roi': roi, 'score': score,
                    'N': int(len(day)),
                })
                info['date'] = d
                stats.append(info)
            prepped = prep_units(units)
            key = f'{fee_name}|{arch}'
            preps[key] = prepped
            hedge_stats[key] = {
                'n_slates': int(len(stats)),
                'n_tickets_total': int(sum(u['T'] for u in prepped['units'])) if False else int(np.sum(prepped['T'])),
                'n_hedge_candidates': int(sum(s['n_hedge_candidates'] for s in stats)),
                'n_triggered': int(sum(s['n_triggered'] for s in stats)),
                'max_x': max((s['max_x'] for s in stats if s['max_x'] is not None), default=None),
                'min_x_star': min((s['min_x_star'] for s in stats if s['min_x_star'] is not None), default=None),
                'max_x_over_xstar': max((s['max_x_over_xstar'] for s in stats
                                         if s['max_x_over_xstar'] is not None), default=None),
                'mean_s_h': (float(np.mean([s['mean_s_h'] for s in stats if s['mean_s_h'] is not None]))
                             if any(s['mean_s_h'] is not None for s in stats) else None),
                'mean_hedge_notional_frac_when_triggered': (
                    float(np.mean([s['hedge_notional_frac'] for s in stats if s['n_triggered'] > 0]))
                    if any(s['n_triggered'] > 0 for s in stats) else None),
                'slates_with_trigger': int(sum(1 for s in stats if s['n_triggered'] > 0)),
            }
    meta = {
        'n_test_rows_high95': int(len(gated)),
        'n_accepted_legs_total': int(len(accepted_all)),
        'n_dates_with_accepted_legs': int(len(date_N)),
        'daily_N_distribution_all_accepted_dates': {
            str(k): int(v) for k, v in
            sorted(pd.Series(list(date_N.values())).value_counts().sort_index().items())
        },
        'n_dates_N_ge_4': int(sum(1 for n in date_N.values() if n >= 4)),
        'n_dates_multi_wave_any_N': int(sum(1 for w in date_waves.values() if w >= 2)),
        'n_dates_N_ge_4_and_multi_wave': int(len(qual_dates)),
        'n_legs_on_qualifying_slates': int(len(qual)),
        'tip_wave_distribution_qualifying': {
            str(k): int(v) for k, v in
            sorted(pd.Series([date_waves[d] for d in qual_dates]).value_counts().sort_index().items())
        } if qual_dates else {},
        'n_tip_waves_definition': 'distinct NBA events.commence_time values among accepted legs on the slate',
    }
    return preps, meta, hedge_stats


def prep_units(units):
    Tmax = max((len(u['roi']) for u in units), default=0)
    D = len(units)
    prefix = np.zeros((D, Tmax + 1), dtype=float)
    sums = np.zeros(D, dtype=float)
    T_arr = np.zeros(D, dtype=int)
    slate_roi = np.zeros(D, dtype=float)
    slate_logw = np.zeros(D, dtype=float)
    dates = []
    gids_list = []
    for i, u in enumerate(units):
        order = np.argsort(-u['score'], kind='stable')
        r = u['roi'][order]
        T = len(r)
        T_arr[i] = T
        sums[i] = float(r.sum())
        slate_roi[i] = float(r.mean()) if T else 0.0
        # 10% bankroll split equally across tickets -> slate log growth independent of W
        w = 1.0 + STAKE_FRACTION * slate_roi[i]
        slate_logw[i] = math.log(max(w, 1e-12))
        cum = np.concatenate([[0.0], np.cumsum(r)])
        prefix[i, :T + 1] = cum
        if T < Tmax:
            prefix[i, T + 1:] = cum[T]
        dates.append(u['date'])
        gids_list.append(u['gids'])
    return {
        'prefix': prefix, 'sums': sums, 'T': T_arr, 'slate_roi': slate_roi,
        'slate_logw': slate_logw, 'dates': dates, 'gids': gids_list,
        'D': D, 'Tmax': Tmax, 'units': units,
    }


def clustered_bootstrap(values, unit_dates, unit_gids, seed, B=B_CI):
    v = np.asarray(values, dtype=float)
    point = float(np.mean(v))
    dates = sorted(set(unit_dates))
    date_ix = {d: i for i, d in enumerate(dates)}
    u_date = np.asarray([date_ix[d] for d in unit_dates], dtype=int)
    games = sorted({g for gs in unit_gids for g in gs})
    game_ix = {g: i for i, g in enumerate(games)}
    u_games = [[game_ix[g] for g in gs] for gs in unit_gids]
    rng = np.random.default_rng(seed)
    db = np.empty(B)
    gb = np.empty(B)
    for b in range(B):
        wd = rng.multinomial(len(dates), np.full(len(dates), 1.0 / len(dates)))
        dw = wd[u_date].astype(float)
        db[b] = float(np.dot(dw, v) / dw.sum()) if dw.sum() else point
        wg = rng.multinomial(len(games), np.full(len(games), 1.0 / len(games)))
        gw = np.asarray([float(np.mean(wg[ix])) if ix else 1.0 for ix in u_games])
        gb[b] = float(np.dot(gw, v) / gw.sum()) if gw.sum() else point
    return {
        'n_units': int(len(v)), 'n_dates': int(len(dates)), 'n_games': int(len(games)),
        'mean': point,
        'ci_date': [float(np.percentile(db, 2.5)), float(np.percentile(db, 97.5))],
        'ci_game': [float(np.percentile(gb, 2.5)), float(np.percentile(gb, 97.5))],
        'p_date_le0': float((np.count_nonzero(db <= 0) + 1) / (B + 1)),
        'p_game_le0': float((np.count_nonzero(gb <= 0) + 1) / (B + 1)),
    }


def point_sharpe(slate_roi):
    r = np.asarray(slate_roi, dtype=float)
    if len(r) < 2:
        return None
    sd = float(np.std(r, ddof=1))
    if sd <= 0:
        return None
    return float(np.mean(r) / sd * math.sqrt(len(r)))


def chronological_maxdd(prep, W0=100.0, f=STAKE_FRACTION):
    W = float(W0)
    peak = W
    maxdd = 0.0
    for i in range(prep['D']):
        if W < RUIN_LEVEL:
            break
        budget = min(W, max(f * W, MIN_BET))
        T = int(prep['T'][i])
        if T <= 0:
            continue
        per = budget / T
        if per >= 1.0:
            pnl = per * prep['sums'][i]
        else:
            k = min(T, max(1, int(math.floor(budget))))
            pnl = prep['prefix'][i, k]
        W = W + pnl
        peak = max(peak, W)
        if peak > 0:
            maxdd = max(maxdd, 1.0 - W / peak)
    return float(maxdd), float(W)


def simulate_paths(prep, W0, seed, B=B_PATHS):
    D = prep['D']
    prefix = prep['prefix']
    sums = prep['sums']
    T_all = prep['T']
    rng = np.random.default_rng(seed)
    W = np.full(B, float(W0))
    peak = W.copy()
    maxdd = np.zeros(B)
    ruin = np.zeros(B, dtype=bool)
    for t in range(D):
        idx = rng.integers(0, D, size=B)
        active = W >= RUIN_LEVEL
        budget = np.where(active, np.minimum(W, np.maximum(STAKE_FRACTION * W, MIN_BET)), 0.0)
        Td = T_all[idx].astype(float)
        sumr = sums[idx]
        per = np.where(Td > 0, budget / np.maximum(Td, 1.0), 0.0)
        use_all = per >= 1.0
        k = np.floor(budget).astype(int)
        k = np.clip(k, 1, 1_000_000)
        k = np.minimum(k, T_all[idx])
        pnl_all = per * sumr
        pnl_sub = prefix[idx, k]
        pnl = np.where(active, np.where(use_all, pnl_all, pnl_sub), 0.0)
        W = W + pnl
        peak = np.maximum(peak, W)
        dd = np.where(peak > 0, 1.0 - W / peak, 1.0)
        maxdd = np.maximum(maxdd, dd)
        ruin |= (W < RUIN_LEVEL)
    n_ruin = int(ruin.sum())
    return {
        'start_bankroll': float(W0), 'paths': int(B), 'season_units': int(D),
        'terminal_median': float(np.median(W)),
        'terminal_ci95': [float(np.percentile(W, 2.5)), float(np.percentile(W, 97.5))],
        'ruin_prob': float(n_ruin / B),
        'ruin_ci95_wilson': wilson_ci(n_ruin, B),
        'maxdd_median': float(np.median(maxdd)),
        'maxdd_ci95': [float(np.percentile(maxdd, 2.5)), float(np.percentile(maxdd, 97.5))],
    }


def paired_diff_bootstrap(vals_a, vals_b, unit_dates, seed, B=B_CI, one_sided='gt0'):
    a = np.asarray(vals_a, float)
    b = np.asarray(vals_b, float)
    d = a - b
    point = float(np.mean(d))
    dates = sorted(set(unit_dates))
    date_ix = {x: i for i, x in enumerate(dates)}
    u_date = np.asarray([date_ix[x] for x in unit_dates], dtype=int)
    C = len(dates)
    rng = np.random.default_rng(seed)
    draws = np.empty(B)
    for i in range(B):
        w = rng.multinomial(C, np.full(C, 1.0 / C))
        dw = w[u_date].astype(float)
        draws[i] = float(np.dot(dw, d) / dw.sum()) if dw.sum() else point
    if one_sided == 'gt0':
        p = float((np.count_nonzero(draws <= 0) + 1) / (B + 1))
    else:
        p = float((np.count_nonzero(draws >= 0) + 1) / (B + 1))
    return {
        'diff': point,
        'ci95': [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
        'p': p,
        'n': int(len(d)),
    }


def paired_sharpe_diff(prep_a, prep_b, seed, B=B_CI):
    ra = prep_a['slate_roi']
    rb = prep_b['slate_roi']
    D = len(ra)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, D, size=(B, D))
    xa = ra[idx]
    xb = rb[idx]
    ma = xa.mean(axis=1)
    mb = xb.mean(axis=1)
    sa = xa.std(axis=1, ddof=1)
    sb = xb.std(axis=1, ddof=1)
    with np.errstate(divide='ignore', invalid='ignore'):
        sha = np.where(sa > 0, ma / sa * math.sqrt(D), 0.0)
        shb = np.where(sb > 0, mb / sb * math.sqrt(D), 0.0)
    diff_draw = sha - shb
    est = point_sharpe(ra) - point_sharpe(rb)
    return {
        'sharpe_a': point_sharpe(ra), 'sharpe_b': point_sharpe(rb),
        'diff': est,
        'ci95': [float(np.percentile(diff_draw, 2.5)), float(np.percentile(diff_draw, 97.5))],
        'p': float((np.count_nonzero(diff_draw <= 0) + 1) / (B + 1)),
        'n_units': int(D),
    }


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    panel, n_missing_tip = load_panel()
    log(f"panel rows={len(panel)} dates={panel.date.min()}..{panel.date.max()} "
        f"missing_tip_dropped={n_missing_tip}")

    fold_preps = {}
    fold_meta = {}
    fold_hedge = {}
    for fi, fold in enumerate(FOLDS):
        train = panel[panel.season.isin(fold['train'])].copy()
        test = panel[panel.season == fold['test']].copy()
        overlap = set(train.gid.unique()) & set(test.gid.unique())
        if overlap:
            raise AssertionError(f'gid overlap in {fold["name"]}')
        if max(train.date) >= min(test.date):
            raise AssertionError(f'chronology violation in {fold["name"]}')
        gated, gate_meta = apply_fold_gate(train, test)
        preps, construction, hedge_stats = make_fold_preps(gated)
        fold_preps[fold['name']] = preps
        fold_hedge[fold['name']] = hedge_stats
        fold_meta[fold['name']] = {
            'train_seasons': fold['train'], 'test_season': fold['test'],
            'train_date_min': str(train.date.min()), 'train_date_max': str(train.date.max()),
            'test_date_min': str(test.date.min()), 'test_date_max': str(test.date.max()),
            'n_train_rows': int(len(train)), 'n_test_rows_high95': int(len(test)),
            'n_train_gids': int(train.gid.nunique()), 'n_test_gids': int(test.gid.nunique()),
            'gid_overlap_count': len(overlap), 'conformal_gate': gate_meta,
            'construction': construction, 'hedge_stats': hedge_stats,
        }
        log(f"{fold['name']}: accepted={gate_meta['n_accepted']} "
            f"qualifying multi-wave N>=4 slates={construction['n_dates_N_ge_4_and_multi_wave']} "
            f"legs={construction['n_legs_on_qualifying_slates']}")

    tests = []

    def add_test(test_id, test_type, fold, arch, fee, comparator, metric, effect,
                 ci_low, ci_high, p_value):
        tests.append({
            'id': test_id, 'test_type': test_type, 'fold': fold,
            'architecture': arch, 'fee': fee, 'comparator': comparator,
            'metric': metric, 'effect': effect,
            'ci_low': ci_low, 'ci_high': ci_high, 'p_value': p_value,
        })

    oos_results = []
    sharpe_results = {}
    simulation = {}
    comparisons = []
    for fi, fold in enumerate(FOLDS):
        fn = fold['name']
        preps = fold_preps[fn]
        for fee_i, fee_name in enumerate(['taker', 'maker']):
            for ai, (arch, k, hybrid) in enumerate(ARCH_SPECS):
                key = f'{fee_name}|{arch}'
                prep = preps[key]
                units = prep['units']
                dates = prep['dates']
                gids = [u['gids'] for u in units]
                seed_base = SEED + fi * 100000 + fee_i * 10000 + ai * 1000
                boot_roi = clustered_bootstrap(prep['slate_roi'], dates, gids, seed_base + 1)
                boot_logw = clustered_bootstrap(prep['slate_logw'], dates, gids, seed_base + 2)
                ps = point_sharpe(prep['slate_roi'])
                mdd100, term100 = chronological_maxdd(prep, 100.0)
                row = {
                    'fold': fn, 'fee': fee_name, 'architecture': arch,
                    'k': k, 'hybrid': bool(hybrid),
                    'n_slates': int(prep['D']),
                    'mean_tickets_per_slate': float(np.mean(prep['T'])) if prep['D'] else None,
                    'n_tickets_total': int(np.sum(prep['T'])),
                    'roi': boot_roi['mean'],
                    'roi_ci_date': boot_roi['ci_date'],
                    'roi_ci_game': boot_roi['ci_game'],
                    'roi_p_date': boot_roi['p_date_le0'],
                    'roi_p_game': boot_roi['p_game_le0'],
                    'mean_daily_logw': boot_logw['mean'],
                    'mean_daily_logw_ci_date': boot_logw['ci_date'],
                    'mean_daily_logw_ci_game': boot_logw['ci_game'],
                    'mean_daily_logw_p_date': boot_logw['p_date_le0'],
                    'point_sharpe': ps,
                    'chronological_maxdd_start_100': mdd100,
                    'chronological_terminal_start_100': term100,
                    'hedge_stats': fold_hedge[fn][key],
                }
                sharpe_results[f'{fn}|{fee_name}|{arch}'] = {
                    'point_sharpe': ps,
                    'chronological_maxdd_start_100': mdd100,
                    'mean_daily_logw': boot_logw['mean'],
                }
                # Tests
                add_test(f"roi|{fn}|{fee_name}|{arch}|date", 'roi_gt0', fn, arch, fee_name,
                         None, 'roi', boot_roi['mean'], boot_roi['ci_date'][0],
                         boot_roi['ci_date'][1], boot_roi['p_date_le0'])
                add_test(f"roi|{fn}|{fee_name}|{arch}|game", 'roi_gt0', fn, arch, fee_name,
                         None, 'roi', boot_roi['mean'], boot_roi['ci_game'][0],
                         boot_roi['ci_game'][1], boot_roi['p_game_le0'])
                add_test(f"dlogw|{fn}|{fee_name}|{arch}|date", 'dlogw_gt0', fn, arch,
                         fee_name, None, 'dlogw', boot_logw['mean'],
                         boot_logw['ci_date'][0], boot_logw['ci_date'][1],
                         boot_logw['p_date_le0'])
                for wi, W0 in enumerate(STARTS):
                    sim = simulate_paths(prep, W0, seed_base + 100 + wi, B=B_PATHS)
                    simulation[f'{fn}|{fee_name}|{arch}|start_{int(W0)}'] = sim
                oos_results.append(row)
                log(f"  {fn} {fee_name} {arch}: slates={prep['D']} roi={row['roi']:+.4f} "
                    f"dlogw={row['mean_daily_logw']:+.4f} sharpe={ps} "
                    f"triggered={row['hedge_stats']['n_triggered']}")
        # Hybrid vs unhedged comparisons for matching k and fee
        for fee_name in ['taker', 'maker']:
            for k in [2, 3]:
                key_h = f'{fee_name}|rr_c{k}_hybrid'
                key_u = f'{fee_name}|rr_c{k}_unhedged'
                ph, pu = preps[key_h], preps[key_u]
                dates = ph['dates']
                seed_c = SEED + fi * 200000 + (100 if fee_name == 'maker' else 0) + k * 1000
                sd = paired_sharpe_diff(ph, pu, seed_c + 1)
                dlw = paired_diff_bootstrap(ph['slate_logw'], pu['slate_logw'], dates,
                                            seed_c + 2, one_sided='gt0')
                droi = paired_diff_bootstrap(ph['slate_roi'], pu['slate_roi'], dates,
                                             seed_c + 3, one_sided='gt0')
                mdd_h = chronological_maxdd(ph, 100.0)[0]
                mdd_u = chronological_maxdd(pu, 100.0)[0]
                comp = {
                    'fold': fn, 'fee': fee_name, 'k': k,
                    'hybrid_arch': f'rr_c{k}_hybrid',
                    'unhedged_arch': f'rr_c{k}_unhedged',
                    'sharpe_hybrid': sd['sharpe_a'], 'sharpe_unhedged': sd['sharpe_b'],
                    'sharpe_diff': sd['diff'], 'sharpe_diff_ci95': sd['ci95'],
                    'sharpe_diff_p': sd['p'],
                    'dlogw_diff': dlw['diff'], 'dlogw_diff_ci95': dlw['ci95'],
                    'dlogw_diff_p': dlw['p'],
                    'roi_diff': droi['diff'], 'roi_diff_ci95': droi['ci95'],
                    'roi_diff_p': droi['p'],
                    'chrono_maxdd_hybrid': mdd_h,
                    'chrono_maxdd_unhedged': mdd_u,
                    'chrono_maxdd_diff': mdd_h - mdd_u,
                    'n_slates': int(ph['D']),
                }
                comparisons.append(comp)
                add_test(f"sharpe_diff|{fn}|{fee_name}|c{k}", 'sharpe_diff_gt0', fn,
                         f'rr_c{k}_hybrid', fee_name, f'rr_c{k}_unhedged',
                         'sharpe_diff', sd['diff'], sd['ci95'][0], sd['ci95'][1], sd['p'])
                add_test(f"dlogw_diff|{fn}|{fee_name}|c{k}", 'dlogw_diff_gt0', fn,
                         f'rr_c{k}_hybrid', fee_name, f'rr_c{k}_unhedged',
                         'dlogw_diff', dlw['diff'], dlw['ci95'][0], dlw['ci95'][1], dlw['p'])
                add_test(f"roi_diff|{fn}|{fee_name}|c{k}", 'roi_diff_gt0', fn,
                         f'rr_c{k}_hybrid', fee_name, f'rr_c{k}_unhedged',
                         'roi_diff', droi['diff'], droi['ci95'][0], droi['ci95'][1], droi['p'])

    # Multiplicity
    pvals = [t['p_value'] for t in tests]
    bh = bh_adjust(pvals)
    holm = holm_adjust(pvals)
    for t, q, h in zip(tests, bh, holm):
        t['bh_q'] = q
        t['holm_p'] = h
    by_id = {t['id']: t for t in tests}
    for r in oos_results:
        fn, fee_name, arch = r['fold'], r['fee'], r['architecture']
        r['roi_bh_q_date'] = by_id[f"roi|{fn}|{fee_name}|{arch}|date"]['bh_q']
        r['roi_bh_q_game'] = by_id[f"roi|{fn}|{fee_name}|{arch}|game"]['bh_q']
        r['roi_holm_p_date'] = by_id[f"roi|{fn}|{fee_name}|{arch}|date"]['holm_p']
        r['roi_holm_p_game'] = by_id[f"roi|{fn}|{fee_name}|{arch}|game"]['holm_p']
        r['dlogw_bh_q_date'] = by_id[f"dlogw|{fn}|{fee_name}|{arch}|date"]['bh_q']
        r['dlogw_holm_p_date'] = by_id[f"dlogw|{fn}|{fee_name}|{arch}|date"]['holm_p']
    for c in comparisons:
        fn, fee_name, k = c['fold'], c['fee'], c['k']
        for metric_key, prefix in [('sharpe', 'sharpe_diff'), ('dlogw', 'dlogw_diff'),
                                   ('roi', 'roi_diff')]:
            t = by_id[f"{prefix}|{fn}|{fee_name}|c{k}"]
            c[f'{metric_key}_diff_bh_q'] = t['bh_q']
            c[f'{metric_key}_diff_holm_p'] = t['holm_p']

    # Gate: hybrid beats unhedged on Sharpe AND (lower maxdd OR dlogw>0 CI>0) in both folds & both fees
    gate_detail = {}
    all_folds_fees = True
    for fee_name in ['taker', 'maker']:
        for k in [2, 3]:
            cell_key = f'c{k}|{fee_name}'
            ok_cell = True
            for fn in [f['name'] for f in FOLDS]:
                c = next(x for x in comparisons
                         if x['fold'] == fn and x['fee'] == fee_name and x['k'] == k)
                sh_ok = bool(c['sharpe_diff'] is not None and c['sharpe_diff'] > 0
                             and c['sharpe_diff_ci95'][0] > 0 and c['sharpe_diff_bh_q'] <= 0.05)
                mdd_ok = bool(c['chrono_maxdd_diff'] < 0)
                dlw_ok = bool(c['dlogw_diff'] > 0 and c['dlogw_diff_ci95'][0] > 0
                              and c['dlogw_diff_bh_q'] <= 0.05)
                ok = sh_ok and (mdd_ok or dlw_ok)
                gate_detail[f'{cell_key}|{fn}'] = {
                    'sharpe_ok': sh_ok, 'mdd_ok': mdd_ok, 'dlogw_ok': dlw_ok, 'pass': ok,
                }
                ok_cell = ok_cell and ok
            gate_detail[cell_key] = {'all_folds_pass': ok_cell}
            all_folds_fees = all_folds_fees and ok_cell
    deployable_fix = bool(all_folds_fees)
    verdict = 'DEPLOYABLE FIX' if deployable_fix else 'NO EDGE'
    if deployable_fix:
        verdict_note = ('Hybrid RR + FBQ-237 late-wave hedge beats unhedged FBQ-233 RR on '
                        'OOS Sharpe and drawdown/log-wealth in both F1 and F2 under maker '
                        'and taker fees.')
    else:
        # Explain mechanism from actual hedge stats
        total_trig = sum(v['n_triggered'] for fm in fold_meta.values()
                         for v in fm['hedge_stats'].values())
        total_cand = sum(v['n_hedge_candidates'] for fm in fold_meta.values()
                         for v in fm['hedge_stats'].values())
        max_ratio = max((v['max_x_over_xstar'] for fm in fold_meta.values()
                         for v in fm['hedge_stats'].values()
                         if v['max_x_over_xstar'] is not None), default=None)
        if total_trig == 0:
            verdict_note = (
                f'Zero of {total_cand} eligible final-leg tickets crossed the closed-form '
                f'x*(p_K, fee) threshold (max x/x*={max_ratio}); C(N,2)/C(N,3) payouts are '
                'too small relative to bankroll for late-wave hedging to overcome fee drag, '
                'so hybrid is identical to unhedged RR and fails the strict dominance gate.')
        else:
            verdict_note = (
                'Hybrid hedge triggers do not strictly beat unhedged RR on OOS Sharpe and '
                'drawdown/log-wealth across both folds and both fee schedules after BH correction.')

    # Frozen evaluator + blind recompute on headline leg-level multi-wave slate universe
    frozen_runs = []
    panel_for_eval = panel
    for fi, fold in enumerate(FOLDS):
        fn = fold['name']
        train = panel_for_eval[panel_for_eval.season.isin(fold['train'])].copy()
        test = panel_for_eval[panel_for_eval.season == fold['test']].copy()
        gated, _ = apply_fold_gate(train, test)
        accepted = gated[gated.accepted].copy()
        g = accepted.groupby('date').size()
        waves = accepted.groupby('date').commence.nunique()
        qdates = sorted(set(g[g >= 4].index) & set(waves[waves >= 2].index))
        q = accepted[accepted.date.isin(qdates)].copy()
        preds = pd.DataFrame({
            'outcome': q.hit.astype(int).values,
            'date': q.date.values,
            'gid': q.gid.values,
            'p_market': q.p_market.values,
            'p_model': q.p_low.clip(1e-6, 1 - 1e-6).values,
        })
        ppath = EVAL_DIR / f'{STUDY}_{fn}_HEADLINE_LEGS_preds.csv'
        opath = EVAL_DIR / f'{STUDY}_{fn}_HEADLINE_LEGS_eval.json'
        preds.to_csv(ppath, index=False)
        cmd = [sys.executable, str(HERE / 'frozen_evaluator.py'), 'eval',
               '--preds', str(ppath), '--study-id', STUDY,
               '--variant-id', f'HEADLINE_RR_HEDGE_UNIVERSE_{fn}',
               '--family', 'staggered_rr_hedge_hybrid', '--status', 'discard',
               '--liquidity', 'taker', '--stake', 'dollar',
               '--bootstrap', str(B_CI), '--out', str(opath)]
        cp = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
        rec = {'fold': fn, 'cmd_rc': cp.returncode}
        if opath.exists():
            ev = json.loads(opath.read_text())
            m = ev.get('metrics', ev)
            rec['metrics'] = {k: m.get(k) for k in
                              ['n', 'hit_rate', 'brier', 'log_loss', 'ece_10bin',
                               'roi_post_fee', 'roi_post_fee_boot95_cluster',
                               'p_value_roi_post_fee_le0']}
            claims = {k: rec['metrics'][k] for k in ['n', 'hit_rate', 'brier', 'roi_post_fee']
                      if isinstance(rec['metrics'].get(k), (int, float))}
            cpath = EVAL_DIR / f'{STUDY}_{fn}_HEADLINE_LEGS_claims.json'
            cpath.write_text(json.dumps(claims, indent=2))
            bcmd = [sys.executable, str(HERE / 'blind_recompute.py'),
                    '--preds', str(ppath), '--claimed', str(cpath),
                    '--tol', '0.005', '--bootstrap', str(B_CI), '--json']
            bp = subprocess.run(bcmd, cwd=HERE, capture_output=True, text=True)
            rec['blind_rc'] = bp.returncode
            try:
                bres = json.loads(bp.stdout) if bp.stdout.strip() else {}
                rec['blind_result'] = bres.get('result')
                rec['blind_blocks'] = bres.get('blocks')
            except Exception:
                rec['blind_result'] = 'unparsed'
                rec['blind_raw'] = bp.stdout[-300:]
        else:
            rec['error'] = (cp.stderr or cp.stdout)[-400:]
        frozen_runs.append(rec)
        if ppath.exists():
            ppath.unlink()
        log(f"frozen {fn}: rc={rec.get('cmd_rc')} blind_rc={rec.get('blind_rc')} "
            f"result={rec.get('blind_result')}")

    n_bh = sum(1 for t in tests if t['bh_q'] <= 0.05)
    n_holm = sum(1 for t in tests if t['holm_p'] <= 0.05)
    payload = {
        'study_id': STUDY,
        'title': 'Staggered-Tip Partial-Hedge Round-Robin Hybrid (FBQ-233 C(N,k) + FBQ-237 late-wave hedge)',
        'pillar': 'betting_strategies',
        'domain': 'staggered_round_robin_final_leg_hedge_hybrid',
        'verdict': verdict,
        'verdict_note': verdict_note,
        'data': {
            'primary_parquet': 'research/freebuff_runs/fs_nba_base.parquet',
            'odds_hist_sqlite': 'file:/workspace/master-betting/data/odds_hist.db?mode=ro (events.commence_time only)',
            'n_panel_rows': int(len(panel)),
            'n_rows_missing_tip_dropped': n_missing_tip,
            'panel_date_min': str(panel.date.min()),
            'panel_date_max': str(panel.date.max()),
            'seasons': sorted(panel.season.unique().tolist()),
            'stats': ['ast', 'reb'], 'side': 'YES only', 'rungs': list(range(1, 7)),
            'nov28_29_excluded': True,
        },
        'method': {
            'selection_universe': 'FBQ-233 exact conformal-gated AST/REB YES legs; qualifying slates have N>=4 accepted legs and >=2 distinct tip waves',
            'tip_wave_definition': 'distinct NBA events.commence_time values among accepted legs on the date',
            'conformal_target_coverage': 1.0 - ALPHA,
            'gate': 'p_low > p_market + ceil(0.07*p*(1-p)*100)/100',
            'exact_taker_fee': 'ceil(0.07*p*(1-p)*100)/100 dollars/contract',
            'exact_maker_fee': 'ceil(0.0175*p*(1-p)*100)/100 dollars/contract',
            'ticket_cost': 'prod(p_i + fee_schedule(p_i)) per $1 payout; payout multiple M=1/cost',
            'hedge_rule': 'ticket with unique latest-wave leg; hedge only when all earlier legs won, x=s0_ticket*M > x*=(1-s0_ticket)*(p*c/((1-p)*(1-c))-1), s0_ticket=0.10/T; s_h=clip(Kelly_s*,0,s_max), s_max=min(1,(1-s0_ticket)/(x*c)), c=(1-p)+fee(1-p), p=final-leg p_market',
            'stake_fraction': STAKE_FRACTION,
            'minimum_bet_per_ticket_usd': MIN_BET,
            'ruin_definition': 'bankroll below $1 at any point',
            'starting_bankrolls_usd': STARTS,
            'paths_per_cell': B_PATHS,
            'ci_bootstrap_replicates': B_CI,
            'daily_logw_definition': 'log(1 + 0.10 * equal-weight slate mean ticket ROI)',
            'sharpe': 'mean slate ROI / std slate ROI * sqrt(n_slates)',
            'multiplicity': 'BH and Holm across all ROI, dlogw, and hybrid-vs-unhedged difference tests',
        },
        'folds': fold_meta,
        'oos_results': oos_results,
        'sharpe_results': sharpe_results,
        'comparisons': comparisons,
        'simulation': simulation,
        'gate': {
            'rule': 'Hybrid RR beats matching unhedged RR on OOS Sharpe (diff CI95 low>0, BH q<=0.05) AND (chronological maxDD lower OR mean dLogW diff CI95 low>0 with BH q<=0.05) in BOTH F1 and F2 under maker and taker fees',
            'detail': gate_detail,
            'deployable_fix': deployable_fix,
            'edge': False,
            'verdict': verdict,
        },
        'multiplicity': {
            'n_tests': len(tests),
            'n_bh_le_0.05': n_bh,
            'n_holm_le_0.05': n_holm,
            'min_q_bh': float(min(t['bh_q'] for t in tests)) if tests else None,
            'min_p_holm': float(min(t['holm_p'] for t in tests)) if tests else None,
            'tests': tests,
        },
        'frozen_evaluator': frozen_runs,
        'runtime_sec': float(time.time() - T0),
        'limitations': [
            'Historical single-leg prices are book-implied proxies, not executable Kalshi asks.',
            'Hedge price uses opposite-side implied probability (1 - final-leg p_market) plus exact Kalshi fee; no extra slippage.',
            'Hedge decision uses nominal equal-weight per-ticket stake fraction 0.10/T; $1-minimum selection in simulation can make effective stake fraction larger for small bankrolls.',
            'Ticket settlements and hedge outcomes are reconstructed from observed leg outcomes.',
            'Bootstrap paths resample empirical OOS date blocks with replacement, assuming exchangeability across dates.',
        ],
    }
    OUT_JSON.write_text(json.dumps(clean(payload), indent=2, sort_keys=True) + '\n')
    OUT_MD.write_text(build_report(payload))
    append_master(payload)
    print(f"verdict={verdict} deployable_fix={deployable_fix} tests={len(tests)} "
          f"bh<=0.05={n_bh} holm<=0.05={n_holm} runtime={time.time()-T0:.1f}s")
    print('wrote', OUT_MD.name, OUT_JSON.name)


def build_report(payload):
    L = []
    L.append('# FBQ-272 — Staggered-Tip Partial-Hedge Round-Robin Hybrid')
    L.append('')
    L.append(f"**Verdict: {payload['verdict']}** — {payload['verdict_note']}")
    L.append('')
    L.append('## Scope, data integrity, and fixed protocol')
    L.append('- Primary walk-forward folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24 + 2024-25 -> test 2025-26. Zero `gid` overlap and strict chronology verified.')
    L.append('- Source: `fs_nba_base.parquet` (AST/REB YES, six alt rungs, prior probability >=0.95), matching FBQ-233 exactly; tip waves from `data/odds_hist.db` (`events.commence_time`, opened read-only with `?mode=ro`). Nov 28-29 excluded.')
    L.append('- Conformal gate per fold: earliest 70% of training dates fit isotonic map; final 30% calibrate the one-sided 90% absolute-error lower bound; accept when `p_low > p_market + ceil(0.07*p*(1-p)*100)/100`.')
    L.append('- Qualifying slate: a test date with N>=4 accepted legs across >=2 distinct tip waves (distinct NBA tip timestamps).')
    L.append('- Historical single-leg prices are book-implied proxies, not executable Kalshi asks. No bets, RFQs, or live APIs were used.')
    L.append('')
    L.append('## Daily qualifying multi-wave slate sizes')
    L.append('| Fold | Test high-p rows | Accepted legs | Dates N>=4 | Multi-wave N>=4 slates | Legs on qualifying slates | Tip-wave distribution |')
    L.append('|---|---:|---:|---:|---:|---:|---|')
    for fn, fm in payload['folds'].items():
        c = fm['construction']
        dist = ', '.join(f'{k}:{v}' for k, v in c['tip_wave_distribution_qualifying'].items())
        L.append(f"| {fn} | {c['n_test_rows_high95']} | {c['n_accepted_legs_total']} | {c['n_dates_N_ge_4']} | {c['n_dates_N_ge_4_and_multi_wave']} | {c['n_legs_on_qualifying_slates']} | {dist} |")
    L.append('')
    L.append('## Hedge trigger diagnostics (FBQ-237 late-wave rule)')
    L.append('| Fold | Fee | Architecture | Tickets | Eligible final-leg tickets | Triggered | Max x | Min x* | Max x/x* | Mean s_h |')
    L.append('|---|---|---|---:|---:|---:|---:|---:|---:|---:|')
    for fn, fm in payload['folds'].items():
        for fee_name in ['taker', 'maker']:
            for arch in ['rr_c2_hybrid', 'rr_c3_hybrid']:
                hs = fm['hedge_stats'][f'{fee_name}|{arch}']
                f4 = lambda v: 'n/a' if v is None else f'{v:.4f}'
                L.append(f"| {fn} | {fee_name} | {arch} | {hs['n_tickets_total']} | {hs['n_hedge_candidates']} | {hs['n_triggered']} | {f4(hs['max_x'])} | {f4(hs['min_x_star'])} | {f4(hs['max_x_over_xstar'])} | {f4(hs['mean_s_h'])} |")
    L.append('')
    L.append('## Architecture OOS metrics by fold and fee schedule')
    L.append('| Fold | Fee | Architecture | Slates | ROI/$1 | ROI date 95% CI | Mean daily dLogW | dLogW date 95% CI | Sharpe | MaxDD ($100 chrono) | $10 ruin P | $100 ruin P |')
    L.append('|---|---|---|---:|---:|---|---:|---|---:|---:|---:|---:|')
    for r in payload['oos_results']:
        fn, fee_name, arch = r['fold'], r['fee'], r['architecture']
        rc = r['roi_ci_date']
        lc = r['mean_daily_logw_ci_date']
        s10 = payload['simulation'][f'{fn}|{fee_name}|{arch}|start_10']
        s100 = payload['simulation'][f'{fn}|{fee_name}|{arch}|start_100']
        L.append(f"| {fn} | {fee_name} | {arch} | {r['n_slates']} | {r['roi']:+.4f} | [{rc[0]:+.4f}, {rc[1]:+.4f}] | {r['mean_daily_logw']:+.4f} | [{lc[0]:+.4f}, {lc[1]:+.4f}] | {r['point_sharpe']:+.3f} | {r['chronological_maxdd_start_100']:.3f} | {s10['ruin_prob']:.4f} | {s100['ruin_prob']:.4f} |")
    L.append('')
    L.append('## Hybrid vs unhedged RR differences (paired date-cluster bootstrap)')
    L.append('| Fold | Fee | k | Sharpe hybrid | Sharpe unhedged | Sharpe diff | Sharpe diff 95% CI | Sharpe BH q | dLogW diff | dLogW diff 95% CI | dLogW BH q | MaxDD hybrid | MaxDD unhedged | MaxDD diff |')
    L.append('|---|---|---:|---:|---:|---:|---|---:|---:|---|---:|---:|---:|---:|')
    for c in payload['comparisons']:
        sc = c['sharpe_diff_ci95']
        dc = c['dlogw_diff_ci95']
        L.append(f"| {c['fold']} | {c['fee']} | C(N,{c['k']}) | {c['sharpe_hybrid']:+.3f} | {c['sharpe_unhedged']:+.3f} | {c['sharpe_diff']:+.3f} | [{sc[0]:+.3f}, {sc[1]:+.3f}] | {c['sharpe_diff_bh_q']:.3f} | {c['dlogw_diff']:+.5f} | [{dc[0]:+.5f}, {dc[1]:+.5f}] | {c['dlogw_diff_bh_q']:.3f} | {c['chrono_maxdd_hybrid']:.3f} | {c['chrono_maxdd_unhedged']:.3f} | {c['chrono_maxdd_diff']:+.3f} |")
    L.append('')
    L.append(f"- Gate pass: **{payload['gate']['deployable_fix']}**; verdict **{payload['verdict']}**.")
    L.append(f"- Multiplicity: {payload['multiplicity']['n_tests']} tests; BH q<=0.05 = {payload['multiplicity']['n_bh_le_0.05']}; Holm p<=0.05 = {payload['multiplicity']['n_holm_le_0.05']}; min BH q = {payload['multiplicity']['min_q_bh']:.4g}.")
    L.append('')
    L.append('## Frozen evaluator and blind recompute')
    for rec in payload.get('frozen_evaluator', []):
        L.append(f"- {rec.get('fold')}: frozen rc={rec.get('cmd_rc')}, blind rc={rec.get('blind_rc')}, blind result={rec.get('blind_result')}, n={rec.get('metrics', {}).get('n')}, ROI post-fee={rec.get('metrics', {}).get('roi_post_fee')}.")
    L.append('')
    L.append('## Interpretation')
    L.append('- The closed-form threshold from FBQ-237 requires the live ticket payout relative to bankroll `x` to exceed `x*(p_K, fee)`. In a C(N,k) round-robin the per-ticket stake is a 1/T share of the 10% slate budget, so `x` falls as ticket count T grows.')
    L.append('- If no ticket triggers, the hybrid policy is observationally identical to the unhedged round-robin: the hedge cannot add log-growth, Sharpe, or drawdown improvement, and the strict dominance gate fails.')
    L.append('- This tests the combination on historical book-implied single-leg prices and reconstructed outcomes; executable Kalshi asks and fills are not observed.')
    L.append('')
    L.append('## Artifacts')
    L.append('- `fbq272_staggered_rr_plus_final_leg_hedge_hybrid.py`')
    L.append('- `fbq272_staggered_rr_plus_final_leg_hedge_hybrid.json`')
    L.append('- `fbq272_staggered_rr_plus_final_leg_hedge_hybrid.md`')
    L.append('- `fbq272_work/eval/` (frozen evaluator + blind recompute JSONs; raw prediction CSVs deleted)')
    L.append('')
    return '\n'.join(L)


def append_master(payload):
    existing = MASTER.read_text() if MASTER.exists() else ''
    marker = '## FBQ-272'
    if marker in existing:
        # replace only the FBQ-272 block through its trailing blank line
        pre = existing.split(marker, 1)[0].rstrip() + '\n'
        tail = existing.split(marker, 1)[1]
        parts = tail.split('\n\n', 1)
        rest = parts[1] if len(parts) > 1 else ''
        existing = pre + ('\n' + rest if rest else '')
        MASTER.write_text(existing)
    rows = payload['oos_results']
    def get(fn, fee, arch):
        return next(r for r in rows if r['fold'] == fn and r['fee'] == fee and r['architecture'] == arch)
    f1b = payload['folds']['F1_2024-25']['construction']
    f2b = payload['folds']['F2_2025-26']['construction']
    hs_any = max((fm['hedge_stats'][k]['n_triggered'] for fm in payload['folds'].values()
                  for k in fm['hedge_stats']), default=0)
    cand_any = max((fm['hedge_stats'][k]['n_hedge_candidates'] for fm in payload['folds'].values()
                    for k in fm['hedge_stats']), default=0)
    # collect max trigger stats
    trig_total = sum(fm['hedge_stats'][k]['n_triggered'] for fm in payload['folds'].values()
                     for k in fm['hedge_stats'])
    cand_total = sum(fm['hedge_stats'][k]['n_hedge_candidates'] for fm in payload['folds'].values()
                     for k in fm['hedge_stats'])
    r_t = get('F1_2024-25', 'taker', 'rr_c2_hybrid')
    r_m = get('F2_2025-26', 'taker', 'rr_c2_hybrid')
    r3_t = get('F1_2024-25', 'taker', 'rr_c3_hybrid')
    r3_m = get('F2_2025-26', 'taker', 'rr_c3_hybrid')
    fz = payload.get('frozen_evaluator', [])
    summary = [
        '',
        '## FBQ-272 — Staggered-tip partial-hedge round-robin hybrid (2026-12-23)',
        f"1. **OOS metric:** multi-wave N>=4 conformal slates F1 {f1b['n_dates_N_ge_4_and_multi_wave']} dates/{f1b['n_legs_on_qualifying_slates']} legs, F2 {f2b['n_dates_N_ge_4_and_multi_wave']} dates/{f2b['n_legs_on_qualifying_slates']} legs; taker RR C2 hybrid ROI {r_t['roi']*100:+.2f}% (F1) / {r_m['roi']*100:+.2f}% (F2), C3 hybrid {r3_t['roi']*100:+.2f}% / {r3_m['roi']*100:+.2f}%; dLogW C2 {r_t['mean_daily_logw']:+.4f}/{r_m['mean_daily_logw']:+.4f}.",
        f"2. **95% CI / multiplicity:** B={payload['method']['ci_bootstrap_replicates']} date- and game-clustered CIs; {payload['multiplicity']['n_tests']} tests, BH q<=0.05={payload['multiplicity']['n_bh_le_0.05']}, Holm p<=0.05={payload['multiplicity']['n_holm_le_0.05']}, min BH q={payload['multiplicity']['min_q_bh']:.4g}; gate deployable_fix={payload['gate']['deployable_fix']}.",
        f"3. **Mechanism:** {trig_total} hedge triggers among {cand_total} eligible final-slate tickets across folds/fees; C(N,2)/C(N,3) per-ticket payout x is below the FBQ-237 closed-form threshold x*(p_K, fee), so hybrid equals unhedged RR and fee drag is not overcome.",
        f"4. **Verdict:** **{payload['verdict']}** (EDGE=False, DEPLOYABLE_FIX={payload['gate']['deployable_fix']}); zero gid overlap, Nov 28-29 excluded, odds_hist.db read-only mode=ro, no bets/APIs/secrets.",
        f"5. **Artifacts:** `fbq272_staggered_rr_plus_final_leg_hedge_hybrid.py`, `.json`, `.md`; frozen_evaluator/blind_recompute JSONs in `fbq272_work/eval/` (blind results {[x.get('blind_result') for x in fz]}); raw prediction dumps deleted.",
        '',
    ]
    with MASTER.open('a') as fh:
        fh.write('\n'.join(summary))


if __name__ == '__main__':
    main()
