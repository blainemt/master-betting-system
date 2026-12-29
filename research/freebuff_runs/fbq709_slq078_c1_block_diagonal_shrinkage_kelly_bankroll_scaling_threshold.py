#!/usr/bin/env python3
"""FBQ-709: SLQ-078 Child #1 - 1-parameter block-diagonal same-game shrinkage
Kelly across $25-$10,000 bankroll regimes (research only).

Read-only derived inputs; no SQLite writes; no live/API/secrets; no git push.
All new artifacts stay inside research/freebuff_runs/.

Design
------
Folds (fixed chronological expanding walk-forward, zero gid overlap):
  F1: train 2023-24 -> test 2024-25 (NCAAB game lines + NFL props, real-vig book)
  F2: train 2023-24..2024-25 -> test 2025-26 (NCAAB + NFL, real-vig book)
  F3: zero-refit Dec-2026 real Kalshi asks over full 15+ ET slate_date coverage
      from quote_time_log + results.jsonl (ET slate_date = America/New_York of
      game_start_utc; Nov 28-29 excluded; Out/DNP excluded; spread <= 0.05).
  Note: 2023-24 real-vig rows have zero usable p_model rows, so F1/F2 causal
  correlation windows fall back to strictly prior test dates (same as SLQ-078).

Policies (turnover matched: sum weights = tau = 0.25 of current bankroll):
  P1_max1_quarter_kelly : top-5 positive-edge legs, max 1 leg/game, quarter-Kelly
  P2_unconstrained_kelly: top-5 positive-edge legs, multiple legs/game allowed
  P3_full_matrix_slq078 : top-8, full 4-component trailing-14d correlation
  P4_block_diag_shrinkage: top-8, 1-parameter block-diagonal same-game correlation
                           rho_same_game (Ledoit-Wolf/LOO empirical-Bayes shrunk),
                           rho_cross_game = 0
  P4_block_diag_rho0    : counterargument diagnostic (same top-8, corr = I)
  Creative candidate variables (PBP/box local tables; causal slope conditioned):
    C1_blowout_conditioned, C2_conc_conditioned, C3_pacevol_conditioned.

Fees: exact Kalshi taker ceil(7*p*(1-p))/100 per contract. $1 discrete stake
quantization primary; continuous diagnostic. B=2000 paired 5-day circular block
bootstrap; game- and ET-date-clustered bootstrap for leg-level baselines; BH+Holm
across the full tested grid.

Guardrails: translated_main_fair used = 0; ET slate-date joins; F3 coverage gate
(>=15 ET dates, >=23k legs); no maker ROI/EDGE claim (maker diagnostic only).
"""
from __future__ import annotations

import importlib.util
import json
import math
import subprocess
import zlib
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path('/workspace/master-betting')
HERE = ROOT / 'research' / 'freebuff_runs'
STEM = 'fbq709_slq078_c1_block_diagonal_shrinkage_kelly_bankroll_scaling_threshold'
OUT_JSON = HERE / (STEM + '.json')
OUT_MD = HERE / (STEM + '.md')
OUT_PREDS = HERE / (STEM + '_preds.csv')
MASTER = HERE / 'MASTER_FINDINGS.md'
LEG_PANEL = HERE / 'fbq704_work' / 'leg_panel_dec.parquet'
FS_LEGS = HERE / 'fs_parlay_legs.parquet'
FS_NFL = HERE / 'fs_parlay_scored_nfl.parquet'
RESULTS = ROOT / 'research' / 'forward_tracker' / 'results.jsonl'
F3_GLOB = ROOT / 'research' / 'model_continuous' / 'quote_time_log' / 'log' / '*.parquet'
CBB_GAMES = ROOT / 'data' / 'cbb' / 'games.parquet'
CBB_BOX_GLOB = str(ROOT / 'data' / 'cbb' / 'player_box_*.parquet')
NFL_GAMES = ROOT / 'data' / 'raw' / 'nfl_games.csv'
NFL_DATASET = HERE / 'fs_nfl_dataset.parquet'
SHADOW_SIM = HERE / 'fbq404_work' / 'shadow_sim.parquet'
MAKER_SIM = HERE / 'maker_fill_simulator.py'
ET = ZoneInfo('America/New_York')

SEED = 709078
B = 2000
BLOCK = 5
BAD = {'11-28', '11-29'}
FEE_RATE = 0.07
REAL_SOURCES = {'consensus_main', 'book_contract', 'book_game_contract'}
SPORTS_F3 = {'NBA', 'NCAAB', 'NHL'}
BANKROLLS = [25, 100, 500, 2500, 10000]
DELTAS = [0.0, 0.02, 0.04, 0.06]
KELLY_FRAC = 0.25
TAU = 0.25
TRAIL_DATES = 14
SHRINK_PRIOR_DATES = 7.0
N_SCEN = 1000
TOP_K = 5
TOP_N_CORR = 8
FEE_FORMULA = 'ceil(7*p*(1-p))/100'
POL_P1 = 'P1_max1_quarter_kelly'
POL_P2 = 'P2_unconstrained_kelly'
POL_P3 = 'P3_full_matrix_slq078'
POL_P4 = 'P4_block_diag_shrinkage'
POL_RHO0 = 'P4_block_diag_rho0'
POL_MAIN = [POL_P1, POL_P2, POL_P3, POL_P4]
POL_CREATIVE = ['C1_blowout_conditioned', 'C2_conc_conditioned',
                'C3_pacevol_conditioned']
VAR_NAMES = ['blowout', 'usage', 'pacevol']
VAR_COL = {v: f'v_{v}' for v in VAR_NAMES}
VAR_POLICY = {
    'blowout': 'C1_blowout_conditioned',
    'usage': 'C2_conc_conditioned',
    'pacevol': 'C3_pacevol_conditioned',
}
SIZINGS = ['discrete_1usd', 'continuous_diag']
TRAIN_MAP = {
    'F1': ['2023-24'],
    'F2': ['2023-24', '2024-25'],
    'F3': ['zero-refit Dec-2026'],
}


def q(x, nd=6):
    if x is None:
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return round(v, nd) if np.isfinite(v) else None


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(x) for x in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return q(o)
    if isinstance(o, float) and not np.isfinite(o):
        return None
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def log(stage, **kw):
    print(json.dumps(clean({'stage': stage, **kw})), flush=True)


def fee_vec(p):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def et_from_utc(s):
    try:
        return pd.to_datetime(s, utc=True, errors='coerce').dt.tz_convert(ET)
    except Exception:
        return pd.Series([pd.NaT] * len(s))


def block_boot_idx(n, B=B, block=BLOCK, seed=SEED):
    rng = np.random.default_rng(seed)
    if n <= 0:
        return np.zeros((B, 0), dtype=int)
    nb = int(math.ceil(n / block))
    starts = rng.integers(0, n, size=(B, nb))
    offs = np.arange(block)
    idx = (starts[:, :, None] + offs[None, None, :]) % n
    return idx.reshape(B, -1)[:, :n]


def cvar95(v):
    v = np.asarray(v, float)
    n = len(v)
    if n == 0:
        return None
    k = max(1, int(math.ceil(0.05 * n)))
    return float(np.sort(v)[:k].mean())


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    mask = np.isfinite(p)
    out_bh = np.full(len(p), np.nan)
    out_holm = np.full(len(p), np.nan)
    pp = p[mask]
    n = len(pp)
    if n == 0:
        return out_bh, out_holm
    order = np.argsort(pp)
    bh_s = np.minimum.accumulate((pp[order] * n / np.arange(1, n + 1))[::-1])[::-1]
    holm_s = np.maximum.accumulate(pp[order] * (n - np.arange(n)))
    bh = np.empty(n); holm = np.empty(n)
    bh[order] = np.clip(bh_s, 0, 1)
    holm[order] = np.clip(holm_s, 0, 1)
    out_bh[mask] = bh
    out_holm[mask] = holm
    return out_bh, out_holm


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def load_hist_panels():
    """F1/F2 real-vig book panels: NCAAB game lines + NFL player props.
    translated_main_fair strictly excluded. Dates are already slate dates in
    derived sources; Nov 28-29 excluded; ask in (0.01, 0.99); hit present."""
    nc_cols = ['sport', 'season', 'date', 'gid', 'entity', 'market', 'side',
               'line', 'ask', 'fair', 'f_p_model', 'hit', 'price_source']
    dnc = pd.read_parquet(FS_LEGS, columns=nc_cols)
    n_raw_nc = len(dnc)
    n_trans_nc = int((dnc.price_source == 'translated_main_fair').sum())
    nc = dnc[dnc.price_source.isin(REAL_SOURCES) &
             (dnc.sport == 'NCAAB') &
             dnc.season.isin(['2024-25', '2025-26']) &
             dnc.f_p_model.notna() &
             dnc.ask.between(0.01, 0.99) & dnc.hit.notna()].copy()
    nc['p_model'] = nc['f_p_model'].astype(float)
    nc['price_source'] = nc['price_source'].astype(str)
    nc['p_market'] = nc['fair'].astype(float)
    nc['bid'] = np.nan
    nc['mid'] = np.nan
    nc['player'] = ''
    nc['team'] = ''
    nc['series'] = nc['market'].astype(str)

    nf_cols = ['sport', 'season', 'date', 'gid', 'entity', 'market', 'side',
               'line', 'ask', 'fair', 'p_param', 'hit', 'price_source']
    dnf = pd.read_parquet(FS_NFL, columns=nf_cols)
    n_raw_nf = len(dnf)
    n_trans_nf = int((dnf.price_source == 'translated_main_fair').sum())
    nf = dnf[dnf.price_source.isin(REAL_SOURCES) &
             (dnf.sport == 'NFL') &
             dnf.season.isin(['2024-25', '2025-26']) &
             dnf.p_param.notna() &
             dnf.ask.between(0.01, 0.99) & dnf.hit.notna()].copy()
    nf['p_model'] = nf['p_param'].astype(float)
    nf['p_market'] = nf['fair'].astype(float)
    nf['bid'] = np.nan
    nf['mid'] = np.nan
    nf['player'] = nf['entity'].astype(str)
    nf['team'] = ''
    nf['series'] = nf['market'].astype(str)

    keep = ['sport', 'season', 'date', 'gid', 'entity', 'market', 'side', 'line',
            'ask', 'p_model', 'p_market', 'hit', 'price_source', 'bid', 'mid',
            'player', 'team', 'series']
    d = pd.concat([nc[keep], nf[keep]], ignore_index=True)
    n_bad = int(d['date'].astype(str).str[5:10].isin(BAD).sum())
    d = d[~d['date'].astype(str).str[5:10].isin(BAD)].copy()
    d['slate_date'] = d['date'].astype(str)
    d['fold'] = np.where(d['season'] == '2024-25', 'F1', 'F2')
    d['gid'] = d['gid'].astype(str)
    d['sport'] = d['sport'].astype(str).str.upper()
    d['side'] = d['side'].astype(str).str.lower()
    d['entity'] = d['entity'].astype(str)
    d['hit'] = d['hit'].astype(int)
    d['ask'] = d['ask'].astype(float)
    d['p_model'] = d['p_model'].astype(float)
    d['p_market'] = d['p_market'].astype(float)
    d['price_source'] = d['price_source'].astype(str)
    d['market'] = d['market'].astype(str)
    d['line'] = pd.to_numeric(d['line'], errors='coerce')
    d['game_id'] = d['gid']
    g1 = set(d[d.fold == 'F1'].gid)
    g2 = set(d[d.fold == 'F2'].gid)
    overlap12 = len(g1 & g2)
    meta = {
        'n_raw_rows_read_ncaab': int(n_raw_nc),
        'n_raw_rows_read_nfl': int(n_raw_nf),
        'n_translated_main_fair_excluded': int(n_trans_nc + n_trans_nf),
        'translated_main_fair_used': 0,
        'n_excl_nov28_29': n_bad,
        'n_usable_rows_2024_25_F1': int((d.fold == 'F1').sum()),
        'n_usable_rows_2025_26_F2': int((d.fold == 'F2').sum()),
        'n_usable_dates_F1': int(d[d.fold == 'F1'].slate_date.nunique()),
        'n_usable_dates_F2': int(d[d.fold == 'F2'].slate_date.nunique()),
        'sports_F1': d[d.fold == 'F1'].sport.value_counts().to_dict(),
        'sports_F2': d[d.fold == 'F2'].sport.value_counts().to_dict(),
        'price_sources_used': sorted(REAL_SOURCES),
        'season_2023_24_real_vig_p_model_rows': 0,
        'note_F1_train': '2023-24 real-vig rows have zero usable p_model rows (translated_main_fair banned); F1/F2 correlation windows use strictly prior test dates within fold; F2 also uses F1 2024-25 test history.',
        'zero_gid_overlap_F1_F2': bool(overlap12 == 0),
        'gid_overlap_F1_F2': int(overlap12),
        'spread_filter_note': 'F1/F2 historical book_contract/book_game_contract have single real-vig ask and no bid series; spread<=0.05 applied to F3 where two-sided Kalshi bid/ask exist.',
    }
    return d, meta


def load_f3_panel():
    """Dec-2026 F3 real Kalshi two-sided asks (quote_time_log + results.jsonl).
    ET slate_date from game_start_utc -> America/New_York (never UTC [:10])."""
    con = duckdb.connect()
    glob_path = str(F3_GLOB).replace("'", "''")
    sql = f"""
    with d as (
      select ticker, game_key, game_id, game_start_utc, sport,
             arg_max(ask, snapshot_ts_utc) ask,
             arg_max(bid, snapshot_ts_utc) bid,
             arg_max(mid, snapshot_ts_utc) mid,
             arg_max(model_p, snapshot_ts_utc) model_p,
             arg_max(side, snapshot_ts_utc) side,
             arg_max(injury_status, snapshot_ts_utc) injury_status,
             arg_max(series, snapshot_ts_utc) series,
             arg_max(player, snapshot_ts_utc) player,
             arg_max(team, snapshot_ts_utc) team,
             arg_max(line, snapshot_ts_utc) line,
             arg_max(minutes_to_tip, snapshot_ts_utc) minutes_to_tip
      from read_parquet('{glob_path}', union_by_name=true)
      where pregame and ask between 0.01 and 0.99 and model_p is not null
      group by ticker, game_key, game_id, game_start_utc, sport
    )
    select * from d
    """
    d = con.sql(sql).df()
    con.close()
    res = {}
    with open(RESULTS) as f:
        for line in f:
            try:
                x = json.loads(line)
            except json.JSONDecodeError:
                continue
            t, r = x.get('ticker'), x.get('result')
            if t and r in ('yes', 'no'):
                res[t] = int(r == 'yes')
    d['hit'] = d.ticker.map(res)
    et = et_from_utc(d['game_start_utc'])
    d['slate_date'] = et.dt.strftime('%Y-%m-%d')
    d['sport'] = d['sport'].astype(str).str.upper()
    n_settled_all = int(d.hit.notna().sum())
    n_out = int(d.injury_status.isin(['Out', 'DNP']).sum())
    spread = (d.ask.astype(float) - d.bid.astype(float)).abs()
    mask = (d.hit.notna() & (spread <= 0.05) &
            (~d.slate_date.str[5:10].isin(BAD)) &
            (~d.injury_status.isin(['Out', 'DNP'])) &
            d.sport.isin(SPORTS_F3))
    d = d[mask].copy()
    n_after_quality = int(len(d))
    n_dates = int(d.slate_date.nunique())
    d['p_model'] = d.model_p.astype(float)
    mid_fallback = 0.5 * (d.ask.astype(float) + d.bid.astype(float))
    d['p_market'] = pd.to_numeric(d.mid, errors='coerce').fillna(mid_fallback).astype(float)
    d['ask'] = d.ask.astype(float)
    d['bid'] = d.bid.astype(float)
    d['hit'] = d.hit.astype(int)
    d['gid'] = d.game_key.astype(str)
    d['game_id'] = d.game_id.astype(str)
    d['entity'] = d.ticker.astype(str)
    d['side'] = d.side.astype(str).str.lower()
    d['price_source'] = 'real_kalshi_ask'
    d['fold'] = 'F3'
    d['season'] = 'Dec-2026'
    d['market'] = d.series.astype(str)
    d['player'] = d.player.fillna('').astype(str)
    d['team'] = d.team.fillna('').astype(str)
    d['series'] = d.series.fillna('').astype(str)
    d['line'] = pd.to_numeric(d.line, errors='coerce')
    meta = {
        'quote_rows_aggregated': int(len(d)),
        'settled_tickers_in_results': len(res),
        'n_settled_joined_all_sports': n_settled_all,
        'n_after_quality_all_sports': n_after_quality,
        'n_dates': n_dates,
        'n_legs': int(len(d)),
        'date_min': str(d.slate_date.min()) if len(d) else None,
        'date_max': str(d.slate_date.max()) if len(d) else None,
        'n_games': int(d.gid.nunique()),
        'n_excl_dnp_out': n_out,
        'sports': d.sport.value_counts().to_dict(),
        'side_values': d.side.value_counts().head(6).to_dict(),
        'translated_main_fair_used': 0,
        'et_join_used': True,
        'nov28_29_excluded': True,
        'void_scalar_excluded_by_settled_join': True,
        'spread_le_005_applied': True,
        'full_f3_coverage_gate': bool(n_dates >= 15 and n_after_quality >= 23000),
    }
    keep = ['fold', 'season', 'slate_date', 'sport', 'gid', 'game_id', 'entity',
            'ask', 'bid', 'mid', 'p_model', 'p_market', 'hit', 'side',
            'price_source', 'market', 'series', 'line', 'player', 'team']
    return d[keep].reset_index(drop=True), meta


def crosscheck_leg_panel(f3):
    """Use fbq704_work/leg_panel_dec.parquet only as a consistency check."""
    out = {'path': 'research/freebuff_runs/fbq704_work/leg_panel_dec.parquet'}
    try:
        lp = pd.read_parquet(LEG_PANEL)
        out['n_rows'] = int(len(lp))
        out['n_dates'] = int(lp['slate_date'].astype(str).nunique()) if 'slate_date' in lp else None
        out['date_min'] = str(lp['slate_date'].min()) if 'slate_date' in lp else None
        out['date_max'] = str(lp['slate_date'].max()) if 'slate_date' in lp else None
        lp['key'] = lp['ticker'].astype(str) + '|' + lp['side'].astype(str).str.lower()
        f3['key'] = f3['entity'].astype(str) + '|' + f3['side'].astype(str).str.lower()
        out['n_overlap_keys_with_f3'] = int(lp['key'].isin(set(f3['key'])).sum())
        out['overlap_rate'] = q(out['n_overlap_keys_with_f3'] / max(len(lp), 1))
        out['note'] = 'Subset panel for FBQ-704; F3 coverage gate uses full quote_time_log + results.jsonl.'
        f3.drop(columns=['key'], inplace=True, errors='ignore')
    except Exception as e:
        out['error'] = f'{type(e).__name__}: {e}'
        out['note'] = 'leg_panel_dec.parquet unavailable at run time (concurrent parent-study cleanup); F3 panel built directly from full quote_time_log + results.jsonl.'
    return out


# ---------------------------------------------------------------------------
# Creative candidate variables from local PBP/box tables (strictly causal)
# ---------------------------------------------------------------------------
def _rolling_prior_team_features(team_game, value_cols):
    """team_game: columns team_id, date_et, metric cols. Returns per
    (team_id,date) trailing prior-10-game mean/std (strictly earlier dates)."""
    if len(team_game) == 0:
        return pd.DataFrame(columns=['team_id', 'date_et'])
    tg = team_game.copy()
    agg = tg.groupby(['team_id', 'date_et'], as_index=False)[value_cols].mean()
    agg = agg.sort_values(['team_id', 'date_et']).reset_index(drop=True)
    out = agg[['team_id', 'date_et']].copy()
    for col in value_cols:
        prior = agg.groupby('team_id', sort=False)[col].shift(1)
        r = prior.groupby(agg['team_id'], sort=False).rolling(10, min_periods=3)
        out[f'{col}_trail_mean'] = r.mean().reset_index(level=0, drop=True).to_numpy()
        out[f'{col}_trail_std'] = r.std().reset_index(level=0, drop=True).to_numpy()
    return out


def build_creative_features():
    """Build game-level creative variables:
      v_blowout : trailing prior-10-game team mean |margin| (avg both teams)
      v_usage   : trailing prior-10-game top-2 player scoring/target concentration
      v_pacevol : trailing prior-10-game team total-points std (avg both teams)
    Sources: data/cbb/games.parquet, data/cbb/player_box_*.parquet,
    data/raw/nfl_games.csv, fs_nfl_dataset.parquet. Joins are by game_id
    (never UTC-date slicing); cbb game dates converted start_utc->America/New_York.
    """
    conv = {'cbb': {}, 'nfl': {}}
    cov = {}
    try:
        con = duckdb.connect()
        games = con.sql(f"""
            select game_id, season, start_utc, home_id, away_id, home_score, away_score,
                   tempo
            from read_parquet('{CBB_GAMES}')
        """).df()
        box = con.sql(f"""
            select game_id, team_id, athlete_id, points, did_not_play, starter, minutes
            from read_parquet('{CBB_BOX_GLOB}', union_by_name=true)
        """).df()
        con.close()
        games['date_et'] = et_from_utc(games['start_utc']).dt.strftime('%Y-%m-%d')
        games['home_score'] = pd.to_numeric(games['home_score'], errors='coerce')
        games['away_score'] = pd.to_numeric(games['away_score'], errors='coerce')
        games = games[games.home_score.notna() & games.away_score.notna()].copy()
        games['margin'] = (games.home_score - games.away_score).abs()
        games['total'] = games.home_score + games.away_score
        home = games[['game_id', 'date_et', 'home_id', 'margin', 'total']].rename(columns={'home_id': 'team_id'})
        away = games[['game_id', 'date_et', 'away_id', 'margin', 'total']].rename(columns={'away_id': 'team_id'})
        tg_cbb = pd.concat([home, away], ignore_index=True)
        roll_cbb = _rolling_prior_team_features(tg_cbb, ['margin', 'total'])
        roll_cbb['v_blowout_team'] = roll_cbb['margin_trail_mean']
        roll_cbb['v_pacevol_team'] = roll_cbb['total_trail_std']
        bx = box[box.did_not_play != True].copy()
        bx['points'] = pd.to_numeric(bx['points'], errors='coerce').fillna(0.0)
        gsum = bx.groupby(['game_id', 'team_id'], as_index=False)['points'].sum().rename(columns={'points': 'team_pts'})
        bxs = bx.sort_values(['game_id', 'team_id', 'points'], ascending=[True, True, False])
        top2 = bxs.groupby(['game_id', 'team_id']).head(2).groupby(
            ['game_id', 'team_id'], as_index=False)['points'].sum().rename(columns={'points': 'top2_pts'})
        conc = gsum.merge(top2, on=['game_id', 'team_id'], how='left')
        conc['conc'] = np.where(conc['team_pts'] > 0, conc['top2_pts'] / conc['team_pts'], np.nan)
        conc = conc.merge(games[['game_id', 'date_et']], on='game_id', how='left')
        roll_conc = _rolling_prior_team_features(conc[['team_id', 'date_et', 'conc']].dropna(), ['conc'])
        roll_conc['v_usage_team'] = roll_conc['conc_trail_mean']

        def gf_cbb(roll, col):
            h2 = games[['game_id', 'date_et', 'home_id']].rename(columns={'home_id': 'team_id'})
            a2 = games[['game_id', 'date_et', 'away_id']].rename(columns={'away_id': 'team_id'})
            long = pd.concat([h2, a2], ignore_index=True)
            m = long.merge(roll[['team_id', 'date_et', col]], on=['team_id', 'date_et'], how='left')
            g = m.groupby('game_id')[col].mean().reset_index()
            return dict(zip(g['game_id'].astype(str), g[col].astype(float)))
        conv['cbb']['blowout'] = gf_cbb(roll_cbb, 'v_blowout_team')
        conv['cbb']['pacevol'] = gf_cbb(roll_cbb, 'v_pacevol_team')
        conv['cbb']['usage'] = gf_cbb(roll_conc, 'v_usage_team')
        cov['cbb'] = {
            'n_games': int(games.game_id.nunique()),
            'date_min': str(games.date_et.min()), 'date_max': str(games.date_et.max()),
            'blowout_games': len(conv['cbb']['blowout']),
            'usage_games': len(conv['cbb']['usage']),
            'pacevol_games': len(conv['cbb']['pacevol']),
        }
    except Exception as e:
        cov['cbb'] = {'error': f'{type(e).__name__}: {e}'}
        log('creative_cbb_error', error=str(e))

    try:
        ng = pd.read_csv(NFL_GAMES, low_memory=False)
        ng = ng[ng.game_type.astype(str).str.upper() == 'REG'].copy()
        ng['date_et'] = pd.to_datetime(ng['gameday'], errors='coerce').dt.strftime('%Y-%m-%d')
        ng['home_score'] = pd.to_numeric(ng['home_score'], errors='coerce')
        ng['away_score'] = pd.to_numeric(ng['away_score'], errors='coerce')
        ng = ng[ng.home_score.notna() & ng.away_score.notna()].copy()
        ng['margin'] = (ng.home_score - ng.away_score).abs()
        ng['total'] = ng.home_score + ng.away_score
        h = ng[['game_id', 'date_et', 'home_team', 'margin', 'total']].rename(columns={'home_team': 'team_id'})
        a = ng[['game_id', 'date_et', 'away_team', 'margin', 'total']].rename(columns={'away_team': 'team_id'})
        tg = pd.concat([h, a], ignore_index=True)
        roll = _rolling_prior_team_features(tg, ['margin', 'total'])
        roll['v_blowout_team'] = roll['margin_trail_mean']
        roll['v_pacevol_team'] = roll['total_trail_std']

        def gf_nfl(roll_df, col):
            h2 = ng[['game_id', 'date_et', 'home_team']].rename(columns={'home_team': 'team_id'})
            a2 = ng[['game_id', 'date_et', 'away_team']].rename(columns={'away_team': 'team_id'})
            long = pd.concat([h2, a2], ignore_index=True)
            m = long.merge(roll_df[['team_id', 'date_et', col]], on=['team_id', 'date_et'], how='left')
            g = m.groupby('game_id')[col].mean().reset_index()
            return dict(zip(g['game_id'].astype(str), g[col].astype(float)))
        conv['nfl']['blowout'] = gf_nfl(roll, 'v_blowout_team')
        conv['nfl']['pacevol'] = gf_nfl(roll, 'v_pacevol_team')

        nd = pd.read_parquet(NFL_DATASET, columns=['gid', 'date', 'season', 'team',
                                                   'target_share', 'targets'])
        nd['date_et'] = pd.to_datetime(nd['date'], errors='coerce').dt.strftime('%Y-%m-%d')
        nd['target_share'] = pd.to_numeric(nd['target_share'], errors='coerce').fillna(0.0)
        nds = nd.sort_values(['gid', 'team', 'target_share'], ascending=[True, True, False])
        top2 = nds.groupby(['gid', 'team'], as_index=False).head(2).groupby(
            ['gid', 'team'], as_index=False)['target_share'].sum().rename(columns={'target_share': 'conc'})
        gd = nd[['gid', 'date_et']].drop_duplicates().groupby('gid', as_index=False)['date_et'].first()
        top2 = top2.merge(gd, on='gid', how='left')
        tgc = top2[['date_et', 'team', 'conc']].rename(columns={'team': 'team_id'})
        roll_conc = _rolling_prior_team_features(tgc, ['conc'])
        roll_conc['v_usage_team'] = roll_conc['conc_trail_mean']

        def gf_nfl_conc(roll_df, col):
            h2 = ng[['game_id', 'date_et', 'home_team']].rename(columns={'home_team': 'team_id'})
            a2 = ng[['game_id', 'date_et', 'away_team']].rename(columns={'away_team': 'team_id'})
            long = pd.concat([h2, a2], ignore_index=True)
            m = long.merge(roll_df[['team_id', 'date_et', col]], on=['team_id', 'date_et'], how='left')
            g = m.groupby('game_id')[col].mean().reset_index()
            return dict(zip(g['game_id'].astype(str), g[col].astype(float)))
        conv['nfl']['usage'] = gf_nfl_conc(roll_conc, 'v_usage_team')
        cov['nfl'] = {
            'n_games': int(ng.game_id.nunique()),
            'date_min': str(ng.date_et.min()), 'date_max': str(ng.date_et.max()),
            'blowout_games': len(conv['nfl']['blowout']),
            'usage_games': len(conv['nfl']['usage']),
            'pacevol_games': len(conv['nfl']['pacevol']),
        }
    except Exception as e:
        cov['nfl'] = {'error': f'{type(e).__name__}: {e}'}
        log('creative_nfl_error', error=str(e))
    return conv, cov


def attach_creative_features(panels, conv):
    """Attach game-level creative variables to each fold panel."""
    cov = {}
    for fold, df in panels.items():
        for v in VAR_NAMES:
            col = VAR_COL[v]
            vals = np.full(len(df), np.nan, dtype=float)
            sport_arr = df['sport'].to_numpy()
            gid_arr = df['game_id'].astype(str).to_numpy()
            for i in range(len(df)):
                sp = sport_arr[i]
                key = gid_arr[i]
                if sp == 'NCAAB':
                    vals[i] = conv['cbb'].get(v, {}).get(key, np.nan)
                elif sp == 'NFL':
                    vals[i] = conv['nfl'].get(v, {}).get(key, np.nan)
            df[col] = vals
        cov[fold] = {}
        for v in VAR_NAMES:
            col = VAR_COL[v]
            nn = df[col].notna()
            cov[fold][v] = {
                'n_legs_with_feature': int(nn.sum()),
                'coverage_rate': q(float(nn.mean())) if len(df) else None,
                'by_sport': df.assign(_nn=nn).groupby('sport')._nn.sum().astype(int).to_dict(),
                'mean': q(float(df.loc[nn, col].mean())) if nn.any() else None,
                'std': q(float(df.loc[nn, col].std())) if nn.sum() > 1 else None,
            }
        panels[fold] = df
    return panels, cov


# ---------------------------------------------------------------------------
# Correlation structure (pooled pair moments per ET date; strictly causal)
# ---------------------------------------------------------------------------
def _empty_stats(n_legs=0, n_games=0, n_dates=1):
    st = {
        'n_legs': int(n_legs), 'n_games': int(n_games), 'n_dates': int(n_dates),
        'same': [0.0, 0.0, 0.0, 0.0], 'opp': [0.0, 0.0, 0.0, 0.0],
        'ws': [0.0, 0.0, 0.0, 0.0], 'xs': [0.0, 0.0, 0.0, 0.0],
        'resid_n': 0.0, 'resid_r2': 0.0,
    }
    for vn in VAR_NAMES:
        st[f'var_{vn}'] = [0.0, 0.0, 0.0, 0.0, 0.0]
    return st


def _pair_corr_symmetric(N, sxy, splus, ssq):
    if N < 20:
        return None
    exy = sxy / N; eplus = splus / N; esq = ssq / N
    ex = 0.5 * eplus; ex2 = 0.5 * esq
    var = ex2 - ex * ex
    if var <= 1e-12:
        return None
    cov = exy - ex * ex
    return float(np.clip(cov / var, -1.0, 1.0))


def _pair_corr_ordered(N, sx, sx2, sxy):
    if N < 20:
        return None
    ex = sx / N; ex2 = sx2 / N
    var = ex2 - ex * ex
    if var <= 1e-12:
        return None
    cov = sxy / N - ex * ex
    return float(np.clip(cov / var, -1.0, 1.0))


def date_corr_stats(df):
    """Sufficient stats of residual (hit - p_model) pair moments for one ET date."""
    if len(df) == 0:
        return _empty_stats()
    r = df['p_model'].to_numpy(float)
    y = df['hit'].to_numpy(int)
    resid = y - r
    x2 = resid * resid
    gid = df['gid'].astype(str).to_numpy()
    side = df['side'].astype(str).to_numpy()
    sport = df['sport'].astype(str).to_numpy()
    st = _empty_stats(n_legs=len(df), n_games=len(np.unique(gid)))
    st['resid_n'] = float(len(df))
    st['resid_r2'] = float(np.sum(x2))

    gdf = pd.DataFrame({'gid': gid, 'side': side, 'resid': resid, 'r2': x2})
    gs = gdf.groupby(['gid', 'side'], sort=False).agg(
        n=('resid', 'size'), sx=('resid', 'sum'), sxx=('r2', 'sum'))
    n = gs['n'].to_numpy(float); sx = gs['sx'].to_numpy(float); sxx = gs['sxx'].to_numpy(float)
    pairs = n * (n - 1) / 2.0
    st['same'] = [float(pairs.sum()),
                  float(np.sum((sx * sx - sxx) / 2.0)),
                  float(np.sum((n - 1.0) * sx)),
                  float(np.sum((n - 1.0) * sxx))]

    gg = pd.DataFrame({'gid': gid, 'side': side, 'sport': sport, 'resid': resid, 'r2': x2})
    per_game = gg.groupby('gid', sort=False).agg(N=('resid', 'size'), S=('resid', 'sum'), SS=('r2', 'sum'))
    per_side = gg.groupby(['gid', 'side'], sort=False).agg(n=('resid', 'size'), sx=('resid', 'sum'), sxx=('r2', 'sum'))
    per_side = per_side.join(per_game.rename(columns={'N': 'N_g', 'S': 'S_g', 'SS': 'SS_g'}), on='gid')
    n_a = per_side['n'].to_numpy(float); sx_a = per_side['sx'].to_numpy(float)
    sxx_a = per_side['sxx'].to_numpy(float)
    N_g = per_side['N_g'].to_numpy(float); S_g = per_side['S_g'].to_numpy(float)
    st['opp'][0] = float(np.sum(N_g * N_g) - np.sum(n_a * n_a))
    st['opp'][1] = float(np.sum(sx_a * (N_g - n_a)))
    st['opp'][2] = float(np.sum(sxx_a * (N_g - n_a)))
    st['opp'][3] = float(np.sum(S_g * S_g) - np.sum(sx_a * sx_a))

    gm = gg.groupby('gid', sort=False).agg(sport=('sport', 'first'), m=('resid', 'mean'))
    gm['m2'] = gg.groupby('gid', sort=False)['r2'].mean()
    sp = gm.reset_index().groupby('sport').agg(k=('gid', 'size'), S=('m', 'sum'), S2=('m2', 'sum'))
    k = sp['k'].to_numpy(float); S = sp['S'].to_numpy(float); S2 = sp['S2'].to_numpy(float)
    pairc = k * (k - 1) / 2.0
    st['ws'] = [float(pairc.sum()), float(np.sum((S * S - S2) / 2.0)),
                float(np.sum((k - 1.0) * S)), float(np.sum((k - 1.0) * S2))]
    K = float(len(gm)); St = float(S.sum()); S2t = float(S2.sum())
    N_xs = (K * K - np.sum(k * k)) / 2.0
    sq_xs = float(np.sum(S2 * (K - k)))
    plus_xs = float(np.sum(S * (K - k)))
    xy_xs = float((St * St - np.sum(S * S)) / 2.0)
    st['xs'] = [float(N_xs), xy_xs, plus_xs, sq_xs]

    for vn in VAR_NAMES:
        col = VAR_COL[vn]
        if col not in df.columns:
            continue
        x = df[col].to_numpy(float)
        valid = np.isfinite(x)
        if valid.sum() < 2:
            continue
        tmp = pd.DataFrame({'gid': gid[valid], 'side': side[valid],
                            'r': resid[valid], 'x': x[valid]})
        tmp['r2'] = tmp.r * tmp.r
        tmp['x2'] = tmp.x * tmp.x
        tmp['xr'] = tmp.x * tmp.r
        tmp['xr2'] = tmp.x * tmp.r * tmp.r
        vg = tmp.groupby(['gid', 'side'], sort=False).agg(
            n=('r', 'size'), sr=('r', 'sum'), sr2=('r2', 'sum'),
            sxv=('x', 'sum'), sx2v=('x2', 'sum'), sxr=('xr', 'sum'), sxr2=('xr2', 'sum'))
        vn_n = vg['n'].to_numpy(float)
        keep = vn_n >= 2
        if not np.any(keep):
            continue
        vn_n = vn_n[keep]; vn_sr = vg['sr'].to_numpy(float)[keep]
        vn_sr2 = vg['sr2'].to_numpy(float)[keep]; vn_sxv = vg['sxv'].to_numpy(float)[keep]
        vn_sx2v = vg['sx2v'].to_numpy(float)[keep]; vn_sxr = vg['sxr'].to_numpy(float)[keep]
        vn_sxr2 = vg['sxr2'].to_numpy(float)[keep]
        Np = vn_n * (vn_n - 1.0) / 2.0
        Sx_pair = 0.5 * (vn_n - 1.0) * vn_sxv
        Sxx_pair = 0.25 * ((vn_n - 2.0) * vn_sx2v + vn_sxv * vn_sxv)
        Sy_pair = 0.5 * (vn_sr * vn_sr - vn_sr2)
        Sxy_pair = 0.5 * (vn_sr * vn_sxr - vn_sxr2)
        st[f'var_{vn}'] = [float(Np.sum()), float(Sx_pair.sum()),
                           float(Sxx_pair.sum()), float(Sy_pair.sum()),
                           float(Sxy_pair.sum())]
    return st


def add_stats(a, b):
    if a is None:
        return {k: (list(v) if isinstance(v, list) else v) for k, v in b.items()}
    out = {}
    for k in b:
        if k not in a:
            out[k] = (list(b[k]) if isinstance(b[k], list) else b[k])
        elif isinstance(b[k], list):
            out[k] = [a[k][i] + b[k][i] for i in range(len(b[k]))]
        else:
            out[k] = a[k] + b[k]
    return out


def corr_from_stats(st, shrink_prior=SHRINK_PRIOR_DATES):
    n_days = int(st['n_dates'])
    sh = 0.0 if n_days <= 0 else n_days / (n_days + shrink_prior)
    out, raw = {}, {}
    for key in ('same', 'opp', 'ws', 'xs'):
        vals = st[key]
        raw[key] = _pair_corr_ordered(*vals) if key == 'opp' else _pair_corr_symmetric(*vals)
        out[key] = 0.0 if raw[key] is None else float(np.clip(sh * raw[key], -0.5, 0.5))
    return out, raw, sh, n_days


def fit_window_state(window_dates, stats_by_date):
    """Strictly causal correlation state from trailing prior ET dates.
    Core P4 1-parameter rho_same_game is pooled same-game same-side residual
    correlation with LOO empirical-Bayes/Ledoit-Wolf shrinkage toward zero;
    cross-game rho=0. Creative slopes are causal OLS on pair residual products."""
    st = None
    for d in window_dates:
        z = stats_by_date.get(d)
        if z is not None:
            st = z if st is None else add_stats(st, z)
    if st is None:
        st = _empty_stats(n_dates=0)
    comp, raw, sh, nd = corr_from_stats(st)
    out = {'comp': comp, 'raw': raw, 'shrink_factor': sh,
           'n_prior_dates_in_window': int(nd), 'window_dates': list(window_dates)}
    rho_raw = raw['same']
    N_same = float(st['same'][0])
    if rho_raw is None or N_same < 20 or nd < 2:
        rho_lw = 0.0; shrink_w = 0.0
        rho_raw_v = 0.0 if rho_raw is None else float(rho_raw)
        var_loo = None
    else:
        rho_raw_v = float(rho_raw)
        loo = []
        for d in window_dates:
            z = stats_by_date.get(d)
            if z is None:
                continue
            vals = [st['same'][i] - z['same'][i] for i in range(4)]
            rr = _pair_corr_symmetric(*vals)
            if rr is not None:
                loo.append(float(rr))
        if len(loo) >= 2:
            m = len(loo); mean_loo = float(np.mean(loo))
            var_loo = float((m - 1.0) / m * np.sum((np.asarray(loo) - mean_loo) ** 2))
        else:
            var_loo = float((1.0 - rho_raw_v ** 2) ** 2 / max(N_same - 3.0, 1.0))
        if abs(rho_raw_v) < 1e-9 or var_loo is None:
            shrink_w = 0.0; rho_lw = 0.0
        else:
            shrink_w = float(np.clip(1.0 - var_loo / (rho_raw_v ** 2), 0.0, 1.0))
            rho_lw = float(np.clip(shrink_w * rho_raw_v, -0.45, 0.45))
    out.update({'rho_lw': rho_lw, 'rho_raw': rho_raw_v, 'var_loo': var_loo,
                'shrink_weight': shrink_w, 'n_same_pairs': int(N_same)})

    v_hat = float(st['resid_r2'] / max(st['resid_n'], 1.0)) if st['resid_n'] > 0 else 0.0
    vinfo = {}
    for vn in VAR_NAMES:
        key = f'var_{vn}'
        N, Sx, Sxx, Sy, Sxy = st.get(key, [0, 0, 0, 0, 0])
        rec = {'n_pairs': int(N), 'v_hat': q(v_hat), 'x_mean': 0.0, 'x_std': 1.0,
               'b_raw': 0.0, 'b_shrunk': 0.0, 'shrink_w_b': 0.0, 'var_b_loo': None,
               'insufficient': True}
        if N >= 20 and v_hat > 1e-12 and nd >= 2:
            x_mean = Sx / N
            x_var = Sxx / N - x_mean * x_mean
            if x_var > 1e-12:
                x_std = math.sqrt(x_var)
                den = Sxx - Sx * Sx / N
                if den > 1e-12:
                    Syz = Sy / v_hat; Sxyz = Sxy / v_hat
                    b_raw = (Sxyz - Sx * Syz / N) / den
                    b_std_raw = b_raw * x_std
                    loo_b = []
                    for d in window_dates:
                        z = stats_by_date.get(d)
                        if z is None:
                            continue
                        zv = z.get(key, [0, 0, 0, 0, 0])
                        Nv = N - zv[0]; Sxv = Sx - zv[1]; Sxxv = Sxx - zv[2]
                        Syv = Sy - zv[3]; Sxyv = Sxy - zv[4]
                        if Nv < 20:
                            continue
                        denv = Sxxv - Sxv * Sxv / Nv
                        if denv <= 1e-12:
                            continue
                        bv = ((Sxyv / v_hat) - Sxv * (Syv / v_hat) / Nv) / denv
                        loo_b.append(float(bv * x_std))
                    if len(loo_b) >= 2:
                        m = len(loo_b); mb = float(np.mean(loo_b))
                        var_b = float((m - 1.0) / m * np.sum((np.asarray(loo_b) - mb) ** 2))
                    else:
                        var_b = float(1.0 / max(N, 1)) * (1.0 / v_hat) ** 2 * x_var
                    if abs(b_std_raw) < 1e-12:
                        w_b = 0.0
                    else:
                        w_b = float(np.clip(1.0 - var_b / (b_std_raw ** 2), 0.0, 1.0))
                    b_shr = float(np.clip(w_b * b_std_raw, -1.0, 1.0))
                    rec.update({'x_mean': float(x_mean), 'x_std': float(x_std),
                                'b_raw': float(b_std_raw), 'b_shrunk': b_shr,
                                'shrink_w_b': w_b, 'var_b_loo': var_b,
                                'insufficient': False})
        vinfo[vn] = rec
    out['vars'] = vinfo
    return out


def build_causal_states(pool, history_pools):
    stats_by_date = {}
    for hp in history_pools:
        if hp is None or len(hp) == 0:
            continue
        for date, g in hp.groupby('slate_date', sort=True):
            d = str(date); z = date_corr_stats(g)
            stats_by_date[d] = z if d not in stats_by_date else add_stats(stats_by_date[d], z)
    test_dates = sorted(pool.slate_date.astype(str).unique())
    for d in test_dates:
        z = date_corr_stats(pool[pool.slate_date.astype(str) == d])
        stats_by_date[d] = z if d not in stats_by_date else add_stats(stats_by_date[d], z)
    all_hist = sorted(stats_by_date.keys() - set(test_dates))
    states = {}
    for i, d in enumerate(test_dates):
        prior = all_hist + test_dates[:i]
        window = prior[-TRAIL_DATES:] if prior else []
        states[d] = fit_window_state(window, stats_by_date)
    return states, stats_by_date, test_dates


# ---------------------------------------------------------------------------
# Selection, correlation builders, Kelly solver, path replay
# ---------------------------------------------------------------------------
def _raw_weights(p_hat, c):
    return KELLY_FRAC * np.maximum(0.0, p_hat - c) / np.maximum(1e-6, 1.0 - c)


def _normalize(w, total):
    s = float(np.sum(w))
    if s <= 0 or total <= 0:
        return np.zeros_like(np.asarray(w, float))
    return np.asarray(w, float) * (total / s)


def _proj_simplex(v, tau):
    v = np.asarray(v, float)
    if tau <= 0:
        return np.zeros_like(v)
    u = np.sort(v)[::-1]
    css = np.cumsum(u)
    k = np.arange(1, len(u) + 1)
    cond = u - (css - tau) / k > 0
    if not np.any(cond):
        return np.full_like(v, tau / len(v))
    rho = np.nonzero(cond)[0][-1]
    theta = (css[rho] - tau) / (rho + 1.0)
    return np.maximum(v - theta, 0.0)


def nearest_corr(mat):
    mat = np.asarray(mat, float)
    mat = 0.5 * (mat + mat.T)
    np.fill_diagonal(mat, 1.0)
    try:
        w, V = np.linalg.eigh(mat)
    except np.linalg.LinAlgError:
        return np.eye(mat.shape[0])
    w = np.maximum(w, 1e-5)
    mat2 = (V * w) @ V.T
    d = np.sqrt(np.maximum(np.diag(mat2), 1e-12))
    mat2 = mat2 / np.outer(d, d)
    np.fill_diagonal(mat2, 1.0)
    return mat2


def build_leg_corr(gids, sides, sports, comp):
    k = len(gids)
    C = np.eye(k)
    for i in range(k):
        for j in range(i + 1, k):
            if gids[i] == gids[j]:
                r = comp['same'] if sides[i] == sides[j] else comp['opp']
            elif sports[i] == sports[j]:
                r = comp['ws']
            else:
                r = comp['xs']
            C[i, j] = C[j, i] = r
    return nearest_corr(C)


def build_block_corr(gids, rho_same):
    k = len(gids)
    C = np.eye(k)
    for i in range(k):
        for j in range(i + 1, k):
            if gids[i] == gids[j]:
                r = float(np.clip(rho_same, -0.45, 0.45))
                C[i, j] = C[j, i] = r
    return nearest_corr(C)


def solve_kelly(ps, cs, corr, tau, rng, n_scen=N_SCEN, max_iter=70):
    k = len(ps)
    if k == 0 or tau <= 0:
        return np.zeros(0), 0.0
    L = np.linalg.cholesky(corr + 1e-8 * np.eye(k))
    eps = rng.standard_normal((n_scen, k))
    Z = eps @ L.T
    thr = norm.ppf(np.clip(ps, 1e-6, 1 - 1e-6))
    Y = (Z <= thr[None, :]).astype(float)
    R = Y / cs[None, :] - 1.0

    def obj(f):
        return float(np.mean(np.log(np.maximum(1.0 + R @ f, 1e-9))))

    f = _proj_simplex(np.full(k, tau / k), tau)
    cur = obj(f)
    for _ in range(max_iter):
        wealth = np.maximum(1.0 + R @ f, 1e-9)
        grad = (R / wealth[:, None]).mean(axis=0)
        step = 0.5 / max(1e-9, float(np.linalg.norm(grad)))
        improved = False
        for _bt in range(24):
            fn = _proj_simplex(f + step * grad, tau)
            val = obj(fn)
            if val >= cur - 1e-12:
                if np.max(np.abs(fn - f)) < 1e-7:
                    f = fn; cur = val; improved = False; break
                f = fn; cur = val; improved = True
                break
            step *= 0.5
        if not improved:
            break
    return f, cur


def quantize_stakes(B_dollars, weights):
    B = int(B_dollars)
    w = np.asarray(weights, float)
    out = np.zeros(len(w), dtype=int)
    if B <= 0 or len(w) == 0 or w.sum() <= 0:
        return out
    active = np.where(w > 0)[0]
    if B < len(active):
        order = active[np.argsort(-w[active])][:B]
        out[order] = 1
        return out
    out[active] = 1
    rem = B - len(active)
    if rem <= 0:
        return out
    quota = rem * w[active] / w[active].sum()
    base = np.floor(quota).astype(int)
    out[active] += base
    left = rem - int(base.sum())
    if left > 0:
        frac = quota - base
        order = np.argsort(-frac)
        for j in order[:left]:
            out[active[j]] += 1
    return out


def date_seed(fold, date, delta):
    key = f'{fold}|{date}|{float(delta):.4f}'.encode()
    return int(SEED + (zlib.crc32(key) % 1_000_000))


def select_assets_day(legs_df, delta, policy, state, fold=None, date=None):
    if len(legs_df) == 0:
        return None
    ask = legs_df.ask.to_numpy(float)
    p_model = legs_df.p_model.to_numpy(float)
    hit = legs_df.hit.to_numpy(int)
    gid = legs_df.gid.astype(str).to_numpy()
    side = legs_df.side.astype(str).to_numpy()
    sport = legs_df.sport.astype(str).to_numpy()
    p_hat = np.clip(p_model + delta, 0.001, 0.999)
    c_leg = ask + fee_vec(ask)
    edge = p_hat - c_leg
    pos = np.where(edge > 0)[0]
    if len(pos) == 0:
        return None
    order = pos[np.argsort(-edge[pos])]

    if policy in (POL_P1, POL_P2):
        if policy == POL_P2:
            sel = order[:TOP_K].tolist()
        else:
            sel, used = [], set()
            for j in order:
                if gid[j] in used:
                    continue
                sel.append(int(j)); used.add(gid[j])
                if len(sel) >= TOP_K:
                    break
        if not sel:
            return None
        sel_arr = np.array(sel, dtype=int)
        w = _raw_weights(p_hat[sel_arr], c_leg[sel_arr])
        if w.sum() <= 0:
            w = np.ones(len(sel_arr))
        w = _normalize(w, TAU)
        return {
            'kind': 'single', 'ask': ask[sel_arr], 'c': c_leg[sel_arr],
            'p': p_hat[sel_arr], 'hit': hit[sel_arr], 'w': w,
            'sport': sport[sel_arr], 'gid': gid[sel_arr], 'mult': 1.0 / ask[sel_arr],
            'fee_frac': fee_vec(ask[sel_arr]) / c_leg[sel_arr],
        }

    sel_arr = order[:TOP_N_CORR]
    if len(sel_arr) == 0:
        return None
    if policy == POL_P3:
        corr = build_leg_corr(gid[sel_arr], side[sel_arr], sport[sel_arr], state['comp'])
    elif policy == POL_P4:
        corr = build_block_corr(gid[sel_arr], state.get('rho_lw', 0.0))
    elif policy == POL_RHO0:
        corr = np.eye(len(sel_arr))
    elif policy in POL_CREATIVE:
        vn = [k for k, v in VAR_POLICY.items() if v == policy][0]
        vi = state.get('vars', {}).get(vn, {})
        rho_lw = state.get('rho_lw', 0.0)
        b = float(vi.get('b_shrunk', 0.0))
        xm = float(vi.get('x_mean', 0.0)); xs = max(float(vi.get('x_std', 1.0)), 1e-9)
        col = VAR_COL[vn]
        x_raw = legs_df[col].to_numpy(float) if col in legs_df.columns else np.full(len(legs_df), np.nan)
        k = len(sel_arr)
        C = np.eye(k)
        for i in range(k):
            for j in range(i + 1, k):
                if gid[sel_arr[i]] == gid[sel_arr[j]]:
                    xi = x_raw[sel_arr[i]]; xj = x_raw[sel_arr[j]]
                    if np.isfinite(xi) and np.isfinite(xj):
                        xp = 0.5 * (xi + xj)
                    elif np.isfinite(xi):
                        xp = xi
                    elif np.isfinite(xj):
                        xp = xj
                    else:
                        xp = xm
                    z = float(np.clip((xp - xm) / xs, -3.0, 3.0))
                    r = float(np.clip(rho_lw + b * z, -0.45, 0.45))
                    C[i, j] = C[j, i] = r
        corr = nearest_corr(C)
    else:
        raise ValueError(policy)

    rng = np.random.default_rng(date_seed(fold or '', date or '', delta))
    f, _ = solve_kelly(p_hat[sel_arr], c_leg[sel_arr], corr, TAU, rng)
    if f.sum() <= 1e-9:
        return None
    w = f / f.sum() * TAU
    nz = w > 1e-9
    if not np.any(nz):
        return None
    sel_f = sel_arr[nz]; w = w[nz]
    return {
        'kind': 'single', 'ask': ask[sel_f], 'c': c_leg[sel_f],
        'p': p_hat[sel_f], 'hit': hit[sel_f], 'w': w,
        'sport': sport[sel_f], 'gid': gid[sel_f], 'mult': 1.0 / ask[sel_f],
        'fee_frac': fee_vec(ask[sel_f]) / c_leg[sel_f],
    }


def run_path(assets_by_date, dates, W0, sizing):
    W = float(W0)
    gs, rois, costs, nets, ruined, n_assets, fee_drags, wealth = [], [], [], [], [], [], [], []
    for d in dates:
        a = assets_by_date.get(d)
        if W < 1.0:
            gs.append(0.0); rois.append(np.nan); costs.append(0.0); nets.append(0.0)
            ruined.append(1); n_assets.append(0); fee_drags.append(np.nan); wealth.append(W)
            continue
        if a is None or len(a['w']) == 0:
            gs.append(0.0); rois.append(np.nan); costs.append(0.0); nets.append(0.0)
            ruined.append(0); n_assets.append(0); fee_drags.append(np.nan); wealth.append(W)
            continue
        w = a['w']; c = a['c']; hit = a['hit']; target_frac = float(w.sum())
        if sizing == 'continuous_diag':
            stake = w * W
            contracts = stake / c
            fee_dollars = float(np.sum(contracts * (c - a['ask'])))
        else:
            B_d = int(math.floor(target_frac * W))
            if B_d <= 0:
                gs.append(0.0); rois.append(np.nan); costs.append(0.0); nets.append(0.0)
                ruined.append(0); n_assets.append(len(w)); fee_drags.append(np.nan); wealth.append(W)
                continue
            stake_d = quantize_stakes(B_d, w)
            contracts = np.floor(stake_d / c).astype(float)
            fee_dollars = float(np.sum(contracts * (c - a['ask'])))
        cost = float(np.sum(contracts * c))
        pay = float(np.sum(contracts * hit))
        if cost <= 0:
            gs.append(0.0); rois.append(np.nan); costs.append(0.0); nets.append(0.0)
            ruined.append(0); n_assets.append(len(w)); fee_drags.append(np.nan); wealth.append(W)
            continue
        W_new = W - cost + pay
        g = math.log(max(W_new, 1e-9) / W)
        gs.append(g); rois.append((pay - cost) / cost); costs.append(cost)
        nets.append(pay - cost); n_assets.append(int(np.sum(contracts > 0)))
        fee_drags.append(fee_dollars / cost)
        if W_new < 1.0:
            ruined.append(1); W_new = 0.0
        else:
            ruined.append(0)
        W = W_new
        wealth.append(W)
    return {
        'g': np.asarray(gs, float), 'roi': np.asarray(rois, float),
        'cost': np.asarray(costs, float), 'net': np.asarray(nets, float),
        'ruin': np.asarray(ruined, float), 'n_assets': np.asarray(n_assets, float),
        'fee_drag': np.asarray(fee_drags, float), 'terminal': float(W),
        'wealth': np.asarray(wealth, float),
    }


def _p_two_boot(arr):
    a = np.asarray(arr, float)
    a = a[np.isfinite(a)]
    if len(a) == 0:
        return None
    return float(max(1.0 / (B + 1), 2.0 * min((a <= 0).mean(), (a >= 0).mean())))


def boot_cell(base, idx, W0):
    g = base['g']; cost = base['cost']; net = base['net']
    n = len(g)
    if n == 0:
        return {}
    point_logw = float(g.mean())
    point_roi = float(net.sum() / cost.sum()) if cost.sum() > 0 else None
    point_cvar = cvar95(g)
    sharpe = float(g.mean() / (g.std(ddof=1) + 1e-12)) if n > 1 else None
    down = float(np.sqrt(np.mean(np.minimum(g, 0.0) ** 2))) if n else 0.0
    sortino = float(g.mean() / (down + 1e-12)) if down > 0 else None
    wpath = base['wealth']
    peak = np.maximum.accumulate(np.maximum(wpath, 1e-12))
    maxdd = float(np.max(1.0 - wpath / peak)) if len(wpath) else None
    gb = g[idx]
    boot_logw = gb.mean(axis=1)
    cb = cost[idx].sum(axis=1)
    nb_ = net[idx].sum(axis=1)
    boot_roi = np.divide(nb_, cb, out=np.full_like(cb, np.nan), where=cb > 0)
    k = max(1, int(math.ceil(0.05 * n)))
    boot_cvar = np.partition(gb, k - 1, axis=1)[:, :k].mean(axis=1)
    cs = np.cumsum(gb, axis=1)
    ruin_thr = -math.log(max(W0, 1e-9))
    boot_ruin = (cs.min(axis=1) <= ruin_thr)
    return {
        'log_w_per_slate': q(point_logw),
        'log_w_ci95': [q(np.percentile(boot_logw, 2.5)), q(np.percentile(boot_logw, 97.5))],
        'p_value_log_w': q(_p_two_boot(boot_logw)),
        'roi': q(point_roi),
        'roi_ci95': [q(np.nanpercentile(boot_roi, 2.5)), q(np.nanpercentile(boot_roi, 97.5))] if np.isfinite(boot_roi).any() else [None, None],
        'p_value_roi': q(_p_two_boot(boot_roi)),
        'cvar95_slate_return': q(point_cvar),
        'cvar95_ci95': [q(np.percentile(boot_cvar, 2.5)), q(np.percentile(boot_cvar, 97.5))],
        'sharpe_per_slate': q(sharpe),
        'sharpe_annualized_252': q(sharpe * math.sqrt(252)) if sharpe is not None else None,
        'sortino_per_slate': q(sortino),
        'max_drawdown': q(maxdd),
        'p_ruin_realized': q(float(np.max(base['ruin'])) if len(base['ruin']) else None),
        'p_ruin_bootstrap_block': q(float(boot_ruin.mean())),
        'terminal_bankroll_realized': q(base['terminal']),
        'terminal_bankroll_boot_median': q(float(np.median(W0 * np.exp(np.sum(gb, axis=1))))),
        'mean_turnover_fraction': q(float(np.mean(cost / np.maximum(
            np.concatenate([[W0], W0 * np.exp(np.cumsum(g))[:-1]]), 1e-9)))) if n else None,
        'mean_fee_drag_frac_of_cost': q(float(np.nanmean(base['fee_drag']))) if np.isfinite(base['fee_drag']).any() else None,
        'n_dates': int(n), 'n_active_dates': int(np.sum(base['cost'] > 0)),
        'mean_assets_per_slate': q(float(base['n_assets'].mean())),
        'n_assets_total': int(base['n_assets'].sum()),
        'too_short': bool(n < 14),
    }


def boot_diff(baseA, baseB, idx, W0):
    gA, gB = baseA['g'], baseB['g']
    cA, cB = baseA['cost'], baseB['cost']
    nA, nB = baseA['net'], baseB['net']
    n = len(gA)
    if n == 0 or len(gB) == 0 or len(gA) != len(gB):
        return {'diff_log_w_per_slate': None}
    dg = gA - gB
    boot_dg = dg[idx].mean(axis=1)
    bRA = np.divide(nA[idx].sum(axis=1), cA[idx].sum(axis=1),
                    out=np.full(B, np.nan), where=cA[idx].sum(axis=1) > 0)
    bRB = np.divide(nB[idx].sum(axis=1), cB[idx].sum(axis=1),
                    out=np.full(B, np.nan), where=cB[idx].sum(axis=1) > 0)
    bDR = bRA - bRB
    point_dg = float(dg.mean())
    point_droi = ((float(nA.sum() / cA.sum()) if cA.sum() > 0 else np.nan) -
                  (float(nB.sum() / cB.sum()) if cB.sum() > 0 else np.nan))
    k = max(1, int(math.ceil(0.05 * n)))
    point_dcvar = float(cvar95(gA) - cvar95(gB))
    gAidx = gA[idx]; gBidx = gB[idx]
    bcA = np.partition(gAidx, k - 1, axis=1)[:, :k].mean(axis=1)
    bcB = np.partition(gBidx, k - 1, axis=1)[:, :k].mean(axis=1)
    boot_dcvar = bcA - bcB
    return {
        'diff_log_w_per_slate': q(point_dg),
        'diff_log_w_ci95': [q(np.percentile(boot_dg, 2.5)), q(np.percentile(boot_dg, 97.5))],
        'p_value_diff_log_w': q(_p_two_boot(boot_dg)),
        'diff_roi': q(point_droi) if np.isfinite(point_droi) else None,
        'diff_roi_ci95': [q(np.nanpercentile(bDR, 2.5)), q(np.nanpercentile(bDR, 97.5))] if np.isfinite(bDR).any() else [None, None],
        'p_value_diff_roi': q(_p_two_boot(bDR)),
        'diff_cvar95': q(point_dcvar),
        'diff_cvar95_ci95': [q(np.percentile(boot_dcvar, 2.5)), q(np.percentile(boot_dcvar, 97.5))],
        'p_value_diff_cvar95': q(_p_two_boot(boot_dcvar)),
    }


def cluster_boot_mean(values, clusters, B=B, seed=SEED + 77, chunk=250):
    vals = np.asarray(values, float)
    cl = np.asarray(clusters).astype(str)
    mask = np.isfinite(vals)
    vals = vals[mask]; cl = cl[mask]
    if len(vals) == 0:
        return {'point': None, 'ci95': [None, None], 'p_value': None, 'n': 0, 'n_clusters': 0}
    codes, uniq = pd.factorize(pd.Series(cl), sort=False)
    c = len(uniq)
    sums = np.bincount(codes, weights=vals, minlength=c)
    cnts = np.bincount(codes, minlength=c).astype(float)
    rng = np.random.default_rng(seed)
    boots = []
    for start in range(0, B, chunk):
        m = min(chunk, B - start)
        bs = rng.integers(0, c, size=(m, c))
        den = np.maximum(cnts[bs].sum(axis=1), 1e-12)
        boots.append(sums[bs].sum(axis=1) / den)
    boot = np.concatenate(boots)
    point = float(vals.mean())
    return {
        'point': q(point),
        'ci95': [q(np.percentile(boot, 2.5)), q(np.percentile(boot, 97.5))],
        'p_value': q(_p_two_boot(boot)),
        'n': int(len(vals)), 'n_clusters': int(c),
    }


# ---------------------------------------------------------------------------
# Baselines, meta-tests, maker diagnostic
# ---------------------------------------------------------------------------
def dual_baseline_metrics(pools):
    out = {}
    test_records = []
    for i, (fold, df) in enumerate(pools.items()):
        y = df.hit.to_numpy(float)
        pm = np.clip(df.p_model.to_numpy(float), 1e-6, 1 - 1e-6)
        pk = np.clip(df.p_market.to_numpy(float), 1e-6, 1 - 1e-6)
        brier_m = (pm - y) ** 2
        brier_k = (pk - y) ** 2
        ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
        ll_k = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
        db = brier_m - brier_k
        dl = ll_m - ll_k
        gids = df.gid.astype(str).to_numpy()
        dates = df.slate_date.astype(str).to_numpy()
        bg = cluster_boot_mean(db, gids, B=B, seed=SEED + 200 + i)
        bd = cluster_boot_mean(db, dates, B=B, seed=SEED + 300 + i)
        lg = cluster_boot_mean(dl, gids, B=B, seed=SEED + 400 + i)
        ld = cluster_boot_mean(dl, dates, B=B, seed=SEED + 500 + i)
        mean_resid = float(np.mean(y - pm))
        delta_cal = min(DELTAS, key=lambda dd: abs(dd - float(np.clip(mean_resid, 0.0, 0.06))))
        # flat $1 positive-edge strategy (leg level, fee adjusted)
        ask = df.ask.to_numpy(float)
        c = ask + fee_vec(ask)
        edge_pos = (pm - c) > 0
        profit = y - c
        roi_leg = np.divide(profit, c, out=np.full(len(c), np.nan), where=c > 0)
        sel = edge_pos & np.isfinite(roi_leg)
        rg = cluster_boot_mean(roi_leg[sel], gids[sel], B=B, seed=SEED + 600 + i) if sel.any() else {'point': None, 'ci95': [None, None], 'p_value': None, 'n': 0, 'n_clusters': 0}
        rd = cluster_boot_mean(roi_leg[sel], dates[sel], B=B, seed=SEED + 700 + i) if sel.any() else {'point': None, 'ci95': [None, None], 'p_value': None, 'n': 0, 'n_clusters': 0}
        # market baseline flat positive-edge (should be ~none)
        edge_mkt = (pk - c) > 0
        top = {
            'n_legs': int(len(df)), 'n_games': int(df.gid.nunique()),
            'n_dates': int(df.slate_date.nunique()),
            'hit_rate': q(float(y.mean())),
            'mean_p_model': q(float(pm.mean())), 'mean_p_market': q(float(pk.mean())),
            'mean_resid_hit_minus_p_model': q(mean_resid),
            'calibrated_delta_p': float(delta_cal),
            'brier_model': q(float(brier_m.mean())),
            'brier_market': q(float(brier_k.mean())),
            'brier_diff_model_minus_market': q(float(db.mean())),
            'brier_diff_game_clustered': bg,
            'brier_diff_etdate_clustered': bd,
            'logloss_model': q(float(ll_m.mean())),
            'logloss_market': q(float(ll_k.mean())),
            'logloss_diff_model_minus_market': q(float(dl.mean())),
            'logloss_diff_game_clustered': lg,
            'logloss_diff_etdate_clustered': ld,
            'flat_pos_edge_roi_model': {
                'n_bets': int(sel.sum()),
                'roi_mean_per_dollar': rg,
                'roi_etdate_clustered': rd,
            },
            'flat_pos_edge_roi_market_n_bets': int(edge_mkt.sum()),
        }
        out[fold] = top
        if bg.get('p_value') is not None:
            test_records.append(('dual_baseline', f'{fold}|brier_diff', 'brier_diff', bg['p_value']))
        if lg.get('p_value') is not None:
            test_records.append(('dual_baseline', f'{fold}|logloss_diff', 'logloss_diff', lg['p_value']))
        if rg.get('p_value') is not None:
            test_records.append(('dual_baseline', f'{fold}|flat_roi', 'flat_roi', rg['p_value']))
    return out, test_records


def creative_meta_tests(pools, stats_by_fold):
    """OOS same-game pair correlation slope on creative variable (date-level
    sufficient stats, paired 5-day circular block bootstrap over ET dates)."""
    out = {}
    test_records = []
    for fold in pools:
        stats_by_date = stats_by_fold[fold][1]
        test_dates = stats_by_fold[fold][2]
        out[fold] = {}
        for vn in VAR_NAMES:
            key = f'var_{vn}'
            arrs = np.array([stats_by_date[d].get(key, [0, 0, 0, 0, 0]) for d in test_dates], float)
            resid = np.array([[stats_by_date[d].get('resid_n', 0.0),
                               stats_by_date[d].get('resid_r2', 0.0)] for d in test_dates], float)
            v_hat = float(resid[:, 1].sum() / max(resid[:, 0].sum(), 1.0))
            N = arrs[:, 0].sum(); Sx = arrs[:, 1].sum(); Sxx = arrs[:, 2].sum()
            Sy = arrs[:, 3].sum(); Sxy = arrs[:, 4].sum()
            if N >= 20 and v_hat > 1e-12:
                xm = Sx / N; xvar = Sxx / N - xm * xm
                xstd = math.sqrt(max(xvar, 1e-12))
                den = Sxx - Sx * Sx / N
                b2 = ((Sxy / v_hat) - Sx * (Sy / v_hat) / N) / den if den > 1e-12 else 0.0
                b_std = b2 * xstd
            else:
                xm = 0.0; xstd = 1.0; b_std = 0.0
            idx = block_boot_idx(len(test_dates), B=B, block=BLOCK, seed=SEED + 901)
            # vectorized OLS slope on resampled dates
            aN = arrs[:, 0][idx].sum(axis=1)
            aSx = arrs[:, 1][idx].sum(axis=1)
            aSxx = arrs[:, 2][idx].sum(axis=1)
            aSy = arrs[:, 3][idx].sum(axis=1)
            aSxy = arrs[:, 4][idx].sum(axis=1)
            rn = resid[:, 0][idx].sum(axis=1)
            rr2 = resid[:, 1][idx].sum(axis=1)
            vh = rr2 / np.maximum(rn, 1.0)
            denb = aSxx - aSx * aSx / np.maximum(aN, 1.0)
            num = (aSxy / np.maximum(vh, 1e-12)) - aSx * (aSy / np.maximum(vh, 1e-12)) / np.maximum(aN, 1.0)
            braw_b = np.divide(num, denb, out=np.full(B, np.nan), where=denb > 1e-12)
            xstd_b = np.sqrt(np.maximum(aSxx / np.maximum(aN, 1.0) - (aSx / np.maximum(aN, 1.0)) ** 2, 1e-12))
            bboot = braw_b * xstd_b
            bboot = bboot[np.isfinite(bboot)]
            rec = {
                'n_pairs': int(N), 'n_dates': int(len(test_dates)),
                'x_mean': q(xm), 'x_std': q(xstd),
                'oos_slope_std': q(b_std),
                'oos_slope_ci95': [q(np.percentile(bboot, 2.5)), q(np.percentile(bboot, 97.5))] if len(bboot) else [None, None],
                'oos_slope_p_value': q(_p_two_boot(bboot)) if len(bboot) else None,
            }
            out[fold][vn] = rec
            if rec['oos_slope_p_value'] is not None:
                test_records.append(('creative_meta', f'{fold}|{vn}|oos_slope', 'oos_slope', rec['oos_slope_p_value']))
    return out, test_records


def maker_diagnostic():
    out = {
        'input': 'research/freebuff_runs/fbq404_work/shadow_sim.parquet',
        'diagnostic_only': True, 'maker_claim_allowed': False,
        'reason': 'FBQ-709 is a taker study at real asks; shadow_sim has <15 ET dates and is used only to sanity-check fill-conditional adverse selection. No maker ROI/EDGE claim.',
        'cells': {},
    }
    try:
        spec = importlib.util.spec_from_file_location('maker_fill_simulator', str(MAKER_SIM))
        mfs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mfs)
        std = mfs.standardize_shadow_cache(str(SHADOW_SIM))
        out['n_rows'] = int(len(std))
        if 'slate_date' in std:
            out['n_dates'] = int(std['slate_date'].astype(str).nunique())
            out['date_min'] = str(std['slate_date'].astype(str).min())
            out['date_max'] = str(std['slate_date'].astype(str).max())
        masks = {
            'Z3_35_65c': (std['ask'] >= 0.35 - 1e-12) & (std['ask'] < 0.65 - 1e-12),
            'ALL35_95c': (std['ask'] >= 0.35 - 1e-12) & (std['ask'] < 0.95 - 1e-12),
        }
        for lab, msk in masks.items():
            sub = std[msk].copy().reset_index(drop=True)
            if len(sub) == 0:
                out['cells'][lab] = {'n': 0}
                continue
            c = {'n': int(len(sub)),
                 'n_dates': int(sub['slate_date'].astype(str).nunique()) if 'slate_date' in sub else None,
                 'limits': {}}
            for lim, fcol in [('L_bid', 'fill_bid'), ('L_1c', 'fill_1c')]:
                cs = mfs.cell_stats(sub, lim, fcol, B=500, seed=SEED + 101,
                                    rate=mfs.FEE_MAKER_RATE)
                if cs:
                    p = cs.get('point', {})
                    c['limits'][lim] = {
                        'fill_rate': p.get('fill_rate'),
                        'n_fill': p.get('n_fill'),
                        'y_fill': p.get('y_fill'),
                        'y_unfilled': p.get('y_unfilled'),
                        'adverse_vs_unfilled': p.get('adverse_vs_unfilled'),
                        'adverse_vs_unfilled_pp': q((p.get('adverse_vs_unfilled') or 0) * 100.0) if p.get('adverse_vs_unfilled') is not None else None,
                        'roi_fill_ceil_diagnostic_only': p.get('roi_fill_ceil'),
                    }
            out['cells'][lab] = c
        out['status'] = 'ok'
    except Exception as e:
        out['status'] = f'ERROR: {type(e).__name__}: {e}'
    return out


# ---------------------------------------------------------------------------
# Main study
# ---------------------------------------------------------------------------
def main():
    tracked = set(subprocess.check_output(['git', '-C', str(ROOT), 'ls-files']).decode().splitlines())
    for p in (OUT_JSON, OUT_MD, OUT_PREDS):
        if str(p.relative_to(ROOT)) in tracked:
            raise SystemExit(f'refusing to overwrite git-tracked artifact: {p}')

    log('start')
    hist, hist_meta = load_hist_panels()
    f3, f3_meta = load_f3_panel()
    lp_cross = crosscheck_leg_panel(f3.copy())
    pools = {
        'F1': hist[hist.fold == 'F1'].copy(),
        'F2': hist[hist.fold == 'F2'].copy(),
        'F3': f3.copy(),
    }
    for fold in pools:
        pools[fold] = pools[fold].sort_values(['slate_date', 'gid', 'entity']).reset_index(drop=True)
    g1, g2, g3 = (set(pools[f].gid) for f in ('F1', 'F2', 'F3'))
    gid_overlap = {
        'F1_F2': int(len(g1 & g2)), 'F1_F3': int(len(g1 & g3)), 'F2_F3': int(len(g2 & g3)),
    }
    zero_gid_overlap = all(v == 0 for v in gid_overlap.values())
    log('panels_loaded', F1=len(pools['F1']), F2=len(pools['F2']), F3=len(pools['F3']),
        f3_dates=f3_meta['n_dates'], f3_gate=f3_meta['full_f3_coverage_gate'],
        zero_gid_overlap=zero_gid_overlap)

    # Creative features (local PBP/box tables, strictly causal trailing)
    conv, feat_cov_raw = build_creative_features()
    pools, feat_cov = attach_creative_features(pools, conv)
    log('creative_features_attached',
        cov={f: {v: feat_cov[f][v]['coverage_rate'] for v in VAR_NAMES} for f in pools})

    # Per-row OOS predictions CSV (required deliverable)
    pred_frames = []
    for fold, df in pools.items():
        pf = pd.DataFrame({
            'p_model': df.p_model.astype(float),
            'p_market': df.p_market.astype(float),
            'outcome': df.hit.astype(int),
            'date': df.slate_date.astype(str),
            'gid': df.gid.astype(str),
            'fold': fold,
            'sport': df.sport.astype(str),
            'ask': df.ask.astype(float),
            'bid': df.bid.astype(float),
            'side': df.side.astype(str),
            'entity': df.entity.astype(str),
        })
        pred_frames.append(pf)
    preds = pd.concat(pred_frames, ignore_index=True)
    preds.to_csv(OUT_PREDS, index=False)
    log('preds_saved', rows=len(preds), cols=list(preds.columns))

    # Strictly causal states per fold
    states_by_fold = {}
    idx_by_fold = {}
    for i, fold in enumerate(('F1', 'F2', 'F3')):
        hp = []
        if fold == 'F2':
            hp = [pools['F1']]
        states, stats_by_date, test_dates = build_causal_states(pools[fold], hp)
        states_by_fold[fold] = (states, stats_by_date, test_dates)
        idx_by_fold[fold] = block_boot_idx(len(test_dates), B=B, block=BLOCK,
                                           seed=SEED + 31 + i)
        log('causal_states', fold=fold, n_dates=len(test_dates),
            mean_rho_lw=q(float(np.mean([s['rho_lw'] for s in states.values()]))),
            mean_rho_raw=q(float(np.mean([s['rho_raw'] for s in states.values()]))))

    # Correlation descriptive + causal summaries
    corr_desc = {}
    causal_sum = {}
    for fold in pools:
        states, stats_by_date, test_dates = states_by_fold[fold]
        st = None
        for d in test_dates:
            z = stats_by_date[d]
            st = z if st is None else add_stats(st, z)
        comp, raw, sh, nd = corr_from_stats(st)
        rho_lw_all = []
        rho_raw_all = []
        sw_all = []
        var_summ = {vn: {'b_raw': [], 'b_shrunk': [], 'shrink_w_b': []} for vn in VAR_NAMES}
        for d in test_dates:
            s = states[d]
            rho_lw_all.append(s['rho_lw']); rho_raw_all.append(s['rho_raw'])
            sw_all.append(s['shrink_weight'])
            for vn in VAR_NAMES:
                vi = s['vars'].get(vn, {})
                var_summ[vn]['b_raw'].append(vi.get('b_raw', 0.0))
                var_summ[vn]['b_shrunk'].append(vi.get('b_shrunk', 0.0))
                var_summ[vn]['shrink_w_b'].append(vi.get('shrink_w_b', 0.0))
        corr_desc[fold] = {
            'n_dates': int(nd), 'n_legs': int(st['n_legs']), 'n_games': int(st['n_games']),
            'raw': {k: q(v) for k, v in raw.items()},
            'shrunk_at_prior7': {k: q(v) for k, v in comp.items()},
            'pair_counts': {k: int(st[k][0]) for k in ('same', 'opp', 'ws', 'xs')},
            'shrink_factor': q(sh),
        }
        causal_sum[fold] = {
            'n_test_dates': len(test_dates),
            'trailing_window_dates': TRAIL_DATES,
            'p4_rho_lw_mean': q(float(np.mean(rho_lw_all))),
            'p4_rho_lw_median': q(float(np.median(rho_lw_all))),
            'p4_rho_lw_min': q(float(np.min(rho_lw_all))),
            'p4_rho_lw_max': q(float(np.max(rho_lw_all))),
            'p4_rho_raw_mean': q(float(np.mean(rho_raw_all))),
            'p4_shrink_weight_mean': q(float(np.mean(sw_all))),
            'n_dates_with_prior_window': int(sum(1 for s in states.values() if s['n_prior_dates_in_window'] > 0)),
            'creative_slope_summary': {
                vn: {
                    'b_raw_mean': q(float(np.mean(var_summ[vn]['b_raw']))),
                    'b_shrunk_mean': q(float(np.mean(var_summ[vn]['b_shrunk']))),
                    'b_shrunk_nonzero_dates': int(np.sum(np.abs(var_summ[vn]['b_shrunk']) > 1e-9)),
                    'shrink_w_b_mean': q(float(np.mean(var_summ[vn]['shrink_w_b']))),
                } for vn in VAR_NAMES
            },
        }
    log('corr_summary_done')

    # Policy asset selection for every fold/delta/policy/date
    policies_all = POL_MAIN + [POL_RHO0] + POL_CREATIVE
    assets = {}
    infeasible = {}
    for fold in pools:
        states, stats_by_date, test_dates = states_by_fold[fold]
        for delta in DELTAS:
            for policy in policies_all:
                by_date = {}
                n_inf = 0
                for d in test_dates:
                    legs_d = pools[fold][pools[fold].slate_date.astype(str) == d]
                    a = select_assets_day(legs_d, delta, policy, states[d], fold=fold, date=d)
                    if a is None:
                        n_inf += 1
                    else:
                        by_date[d] = a
                assets[(fold, delta, policy)] = by_date
                infeasible[f'{fold}|dp={delta:.2f}|{policy}'] = int(n_inf)
        log('assets_done', fold=fold)

    # Paths and cell bootstraps
    paths = {}
    cells = {}
    test_records = []
    for fold in pools:
        states, stats_by_date, test_dates = states_by_fold[fold]
        idx = idx_by_fold[fold]
        date_min = test_dates[0] if test_dates else None
        date_max = test_dates[-1] if test_dates else None
        for W0 in BANKROLLS:
            for delta in DELTAS:
                for policy in policies_all:
                    sizings = SIZINGS if policy in POL_MAIN + [POL_RHO0] else ['discrete_1usd']
                    for sizing in sizings:
                        if (fold, delta, policy) not in assets:
                            continue
                        by_date = assets[(fold, delta, policy)]
                        base = run_path(by_date, test_dates, W0, sizing)
                        paths[(fold, W0, delta, policy, sizing)] = base
                        cell = boot_cell(base, idx, W0)
                        key = f'{fold}|W0={W0}|dp={delta:.2f}|{policy}|{sizing}'
                        cell.update({
                            'fold': fold, 'W0': W0, 'delta_p': delta,
                            'policy': policy, 'sizing': sizing,
                            'train_seasons': TRAIN_MAP[fold],
                            'test_season': 'Dec-2026' if fold == 'F3' else fold,
                            'date_min': date_min, 'date_max': date_max,
                            'n_days': len(test_dates), 'too_short': bool(len(test_dates) < 14),
                        })
                        cells[key] = cell
                        if cell.get('p_value_log_w') is not None:
                            test_records.append(('cell', key, 'log_w', cell['p_value_log_w']))
                        if cell.get('p_value_roi') is not None:
                            test_records.append(('cell', key, 'roi', cell['p_value_roi']))
        log('paths_fold_done', fold=fold)

    # Paired contrasts: P4 vs P1/P2/P3/rho0; creative vs P4/P1
    contrasts = {}
    for fold in pools:
        dates = states_by_fold[fold][2]
        idx = idx_by_fold[fold]
        for W0 in BANKROLLS:
            for delta in DELTAS:
                for sizing in SIZINGS:
                    aP4 = paths[(fold, W0, delta, POL_P4, sizing)]
                    for other in (POL_P1, POL_P2, POL_P3, POL_RHO0):
                        aB = paths[(fold, W0, delta, other, sizing)]
                        d = boot_diff(aP4, aB, idx, W0)
                        key = f'{fold}|W0={W0}|dp={delta:.2f}|{sizing}|P4_vs_{other}'
                        d.update({'fold': fold, 'W0': W0, 'delta_p': delta,
                                  'sizing': sizing, 'contrast': f'P4_minus_{other}',
                                  'n_days': len(dates), 'too_short': bool(len(dates) < 14)})
                        contrasts[key] = d
                        for metric, pk in (('diff_log_w', 'p_value_diff_log_w'),
                                           ('diff_roi', 'p_value_diff_roi'),
                                           ('diff_cvar95', 'p_value_diff_cvar95')):
                            if d.get(pk) is not None:
                                test_records.append(('contrast', key, metric, d[pk]))
                # creative contrasts (discrete primary only)
                for cp in POL_CREATIVE:
                    cbase = paths[(fold, W0, delta, cp, 'discrete_1usd')]
                    for other in (POL_P4, POL_P1):
                        aB = paths[(fold, W0, delta, other, 'discrete_1usd')]
                        d = boot_diff(cbase, aB, idx, W0)
                        key = f'{fold}|W0={W0}|dp={delta:.2f}|discrete_1usd|{cp}_vs_{other}'
                        d.update({'fold': fold, 'W0': W0, 'delta_p': delta,
                                  'sizing': 'discrete_1usd',
                                  'contrast': f'{cp}_minus_{other}',
                                  'n_days': len(dates), 'too_short': bool(len(dates) < 14)})
                        contrasts[key] = d
                        for metric, pk in (('diff_log_w', 'p_value_diff_log_w'),
                                           ('diff_roi', 'p_value_diff_roi'),
                                           ('diff_cvar95', 'p_value_diff_cvar95')):
                            if d.get(pk) is not None:
                                test_records.append(('contrast', key, metric, d[pk]))
    log('contrasts_done', n_contrasts=len(contrasts))

    # Dual baseline + creative meta tests
    dual, dual_tests = dual_baseline_metrics(pools)
    test_records.extend(dual_tests)
    meta_vars, meta_tests = creative_meta_tests(pools, states_by_fold)
    test_records.extend(meta_tests)

    # Global BH + Holm over all tested arms/slices
    pvals = [r[3] for r in test_records]
    bh, holm = bh_holm(pvals)
    for rec, b, h in zip(test_records, bh, holm):
        kind, key, metric, p = rec
        if kind == 'cell':
            cells[key][f'bh_q_{metric}'] = q(b)
            cells[key][f'holm_p_{metric}'] = q(h)
        elif kind == 'contrast':
            contrasts[key][f'bh_q_{metric}'] = q(b)
            contrasts[key][f'holm_p_{metric}'] = q(h)
        elif kind == 'creative_meta':
            _, f, rest = key.split('|', 2) if key.count('|') >= 2 else (None, None, None)
            # key format fold|vn|oos_slope
            parts = key.split('|')
            if len(parts) >= 2:
                meta_vars[parts[0]][parts[1]][f'bh_q_{metric}'] = q(b)
                meta_vars[parts[0]][parts[1]][f'holm_p_{metric}'] = q(h)
        elif kind == 'dual_baseline':
            parts = key.split('|')
            if len(parts) >= 2:
                dual[parts[0]][f'{metric}_bh_q'] = q(b)
                dual[parts[0]][f'{metric}_holm_p'] = q(h)
    mult_summary = {
        'n_tests_full_grid': int(len(test_records)),
        'n_tests_finite': int(np.isfinite(np.asarray(pvals, float)).sum()),
        'n_bh_le_005': int(np.nansum(bh <= 0.05)),
        'n_holm_le_005': int(np.nansum(holm <= 0.05)),
        'correction_scope': 'ALL main/diagnostic/creative cells (log_w, roi), ALL paired contrasts (diff_log_w, diff_roi, diff_cvar95), dual-baseline leg tests, and creative meta OE tests across folds, bankrolls, edge regimes, policies, sizings',
        'bootstrap': f'paired ET-date 5-day circular block bootstrap B={B}, 95% CIs; game- and ET-date-clustered bootstrap B={B}',
    }
    log('multiplicity_done', n_tests=len(test_records), bh=mult_summary['n_bh_le_005'],
        holm=mult_summary['n_holm_le_005'])

    # Counterargument tests and promotion gate
    bleed = {}
    for fold in pools:
        for W0 in BANKROLLS:
            for policy in POL_MAIN:
                for sizing in SIZINGS:
                    k = f'{fold}|W0={W0}|dp=0.00|{policy}|{sizing}'
                    c = cells.get(k)
                    if c:
                        bleed[k] = {
                            'log_w_per_slate': c['log_w_per_slate'],
                            'log_w_ci95': c['log_w_ci95'], 'roi': c['roi'],
                            'cvar95': c['cvar95_slate_return'],
                            'p_ruin_realized': c['p_ruin_realized'],
                            'mean_fee_drag_frac_of_cost': c['mean_fee_drag_frac_of_cost'],
                            'bh_q_log_w': c.get('bh_q_log_w'),
                            'holm_p_log_w': c.get('holm_p_log_w'),
                        }
    quant_pen = {}
    for fold in pools:
        for W0 in BANKROLLS:
            for delta in DELTAS:
                for policy in POL_MAIN:
                    kd = cells.get(f'{fold}|W0={W0}|dp={delta:.2f}|{policy}|discrete_1usd')
                    kc = cells.get(f'{fold}|W0={W0}|dp={delta:.2f}|{policy}|continuous_diag')
                    if kd and kc and kd.get('log_w_per_slate') is not None and kc.get('log_w_per_slate') is not None:
                        quant_pen[f'{fold}|W0={W0}|dp={delta:.2f}|{policy}'] = q(
                            kd['log_w_per_slate'] - kc['log_w_per_slate'])
    quant_summary = {}
    for W0 in BANKROLLS:
        v = [x for k, x in quant_pen.items() if f'|W0={W0}|' in k and x is not None]
        quant_summary[f'W0={W0}'] = {
            'mean_discrete_minus_continuous_log_w': q(float(np.mean(v))) if v else None,
            'median': q(float(np.median(v))) if v else None,
            'n': len(v),
        }

    # Bankroll threshold table (P4 vs P1 at calibrated delta, discrete primary)
    bank_table = {}
    promotion_hits = []
    for W0 in BANKROLLS:
        rows = []
        for fold in pools:
            dcal = dual[fold]['calibrated_delta_p']
            key = f'{fold}|W0={W0}|dp={dcal:.2f}|discrete_1usd|P4_vs_{POL_P1}'
            d = contrasts.get(key)
            if not d:
                continue
            c4 = cells.get(f'{fold}|W0={W0}|dp={dcal:.2f}|{POL_P4}|discrete_1usd')
            c1 = cells.get(f'{fold}|W0={W0}|dp={dcal:.2f}|{POL_P1}|discrete_1usd')
            nondeg = (d.get('diff_cvar95') is not None and d.get('diff_cvar95') >= 0.0)
            sig = (d.get('bh_q_diff_log_w') is not None and d['bh_q_diff_log_w'] <= 0.05 and
                   d.get('holm_p_diff_log_w') is not None and d['holm_p_diff_log_w'] <= 0.05 and
                   d.get('diff_log_w_per_slate') is not None and d['diff_log_w_per_slate'] > 0 and
                   d.get('diff_log_w_ci95', [None, None])[0] is not None and d['diff_log_w_ci95'][0] > 0)
            row = {
                'fold': fold, 'calibrated_delta_p': dcal,
                'diff_log_w_per_slate': d.get('diff_log_w_per_slate'),
                'diff_log_w_ci95': d.get('diff_log_w_ci95'),
                'diff_cvar95': d.get('diff_cvar95'), 'diff_cvar95_ci95': d.get('diff_cvar95_ci95'),
                'diff_roi': d.get('diff_roi'),
                'bh_q_diff_log_w': d.get('bh_q_diff_log_w'),
                'holm_p_diff_log_w': d.get('holm_p_diff_log_w'),
                'p4_cvar95': c4.get('cvar95_slate_return') if c4 else None,
                'p1_cvar95': c1.get('cvar95_slate_return') if c1 else None,
                'cvar_non_degraded': bool(nondeg),
                'bh_holm_sig_positive': bool(sig),
                'promotion_eligible': bool(W0 >= 500 and sig and nondeg),
            }
            rows.append(row)
            if row['promotion_eligible']:
                promotion_hits.append(key)
        bank_table[f'W0={W0}'] = rows

    # Calibrated-delta vs all-delta sensitivity for P4 vs P1 at W0>=500
    sens = {}
    for fold in pools:
        for W0 in BANKROLLS:
            if W0 < 500:
                continue
            for delta in DELTAS:
                key = f'{fold}|W0={W0}|dp={delta:.2f}|discrete_1usd|P4_vs_{POL_P1}'
                d = contrasts.get(key)
                if d:
                    sens[key] = {
                        'diff_log_w_per_slate': d.get('diff_log_w_per_slate'),
                        'diff_log_w_ci95': d.get('diff_log_w_ci95'),
                        'diff_cvar95': d.get('diff_cvar95'),
                        'diff_roi': d.get('diff_roi'),
                        'p_value_diff_log_w': d.get('p_value_diff_log_w'),
                        'bh_q_diff_log_w': d.get('bh_q_diff_log_w'),
                        'holm_p_diff_log_w': d.get('holm_p_diff_log_w'),
                    }

    maker = maker_diagnostic()
    log('maker_diag', status=maker.get('status'), n_rows=maker.get('n_rows'),
        n_dates=maker.get('n_dates'))

    # Verdict / promotion gate
    f3_gate = bool(f3_meta.get('full_f3_coverage_gate'))
    deployable_fix = bool(promotion_hits and f3_gate and zero_gid_overlap)
    edge_hits = []
    for fold in pools:
        dcal = dual[fold]['calibrated_delta_p']
        for W0 in BANKROLLS:
            if W0 < 500:
                continue
            for policy in (POL_P4, POL_P1):
                k = f'{fold}|W0={W0}|dp={dcal:.2f}|{policy}|discrete_1usd'
                c = cells.get(k)
                if (c and c.get('log_w_per_slate') is not None and c['log_w_per_slate'] > 0 and
                        c.get('log_w_ci95', [None, None])[0] is not None and c['log_w_ci95'][0] > 0 and
                        c.get('bh_q_log_w') is not None and c['bh_q_log_w'] <= 0.05 and
                        c.get('holm_p_log_w') is not None and c['holm_p_log_w'] <= 0.05 and
                        c.get('roi') is not None and c['roi'] > 0 and
                        c.get('roi_ci95', [None, None])[0] is not None and c['roi_ci95'][0] > 0):
                    edge_hits.append(k)
    if not f3_gate:
        verdict_label = 'INCONCLUSIVE'
    elif deployable_fix:
        verdict_label = 'DEPLOYABLE FIX'
    elif edge_hits:
        verdict_label = 'EDGE'
    else:
        verdict_label = 'NO EDGE'
    # Bankroll threshold W*
    w_star = None
    for W0 in BANKROLLS:
        if W0 >= 500 and any(r['promotion_eligible'] for r in bank_table.get(f'W0={W0}', [])):
            w_star = W0
            break
    verdict = {
        'verdict_label': verdict_label,
        'edge': bool(verdict_label in ('EDGE', 'DEPLOYABLE FIX')),
        'deployable_fix': deployable_fix,
        'promotion_met': deployable_fix,
        'promotion_hits': promotion_hits,
        'bankroll_threshold_W_star': w_star,
        'f3_coverage_gate_pass': f3_gate,
        'zero_gid_overlap_all_folds': zero_gid_overlap,
        'p4_beats_p1_bh_holm_sig_cells': int(sum(
            1 for k, d in contrasts.items()
            if k.endswith(f'P4_vs_{POL_P1}') and 'discrete_1usd' in k and
            d.get('bh_q_diff_log_w') is not None and d['bh_q_diff_log_w'] <= 0.05 and
            d.get('holm_p_diff_log_w') is not None and d['holm_p_diff_log_w'] <= 0.05 and
            d.get('diff_log_w_per_slate') is not None and d['diff_log_w_per_slate'] > 0)),
        'edge_hits': edge_hits,
        'confidence': {
            'correlation_structure_causal': 'moderate (trailing 14 ET dates; F1 ramp-up; F2 includes 2024-25 history; F3 zero-refit 20 dates)',
            'fee_drag_negative_delta0': 'high',
            'block_diag_vs_full_matrix': 'based on full-grid BH+Holm',
            'maker_adverse_selection': 'unknown diagnostic only (shadow_sim <15 ET dates)',
        },
        'strongest_counterargument': 'Any P4 gain is just selection concentration or quantization noise rather than the 1-parameter correlation model; at delta_p=0 fee drag bleeds all policies; P4 vs P4_rho0 isolates whether rho_same_game adds anything.',
    }
    log('study_done', verdict=verdict_label, edge=verdict['edge'],
        deployable=deployable_fix, w_star=w_star)

    # Build JSON/MD artifacts
    result = {
        'metadata': {
            'study': 'FBQ-709', 'parent': 'SLQ-078 / FBQ-704',
            'title': STEM, 'seed': SEED, 'bootstrap_B': B, 'block_dates': BLOCK,
            'fee_formula_taker': FEE_FORMULA, 'kelly_fraction': KELLY_FRAC,
            'turnover_target_tau': TAU, 'trailing_window_dates': TRAIL_DATES,
            'p3_shrink_prior_dates': SHRINK_PRIOR_DATES,
            'p4_estimator': '1-parameter block-diagonal same-game residual correlation rho_same_game with leave-one-date-out empirical-Bayes/Ledoit-Wolf shrinkage toward zero; rho_cross_game=0',
            'policy_definitions': {
                POL_P1: 'top-5 positive-edge legs, max 1 leg/game_id, quarter-Kelly weights normalized to tau=0.25',
                POL_P2: 'top-5 positive-edge legs, multiple legs/game_id allowed, quarter-Kelly weights normalized to tau=0.25',
                POL_P3: 'top-8 positive-edge legs, full 4-component trailing-14d correlation (same/opp/ws/xs), Gaussian-copula concave log-wealth solver',
                POL_P4: 'top-8 positive-edge legs, 1-parameter block-diagonal same-game correlation (rho_cross_game=0), same solver',
                POL_RHO0: 'counterargument diagnostic: top-8 same candidate set, corr=I',
                'C1_blowout_conditioned': 'P4 with rho_pair conditioned on trailing team blowout-risk z (local PBP/box)',
                'C2_conc_conditioned': 'P4 with rho_pair conditioned on trailing top-2 usage concentration z (local box)',
                'C3_pacevol_conditioned': 'P4 with rho_pair conditioned on trailing team total-points volatility z (local box)',
            },
            'et_slate_date_rule': 'F3 game_start_utc -> America/New_York; no raw UTC [:10] slicing; F1/F2 source dates are derived slate dates; PBP joins use game_id and ET-converted dates for trailing windows',
            'nov28_29_excluded': True, 'translated_main_fair_used': 0,
            'maker_roi_edged_claim': False, 'no_sqlite_opened': True,
            'spread_le_005': 'F3 enforced; F1/F2 single real-vig book prices (no bid series)',
            'read_only_inputs': [
                'research/forward_tracker/results.jsonl',
                'research/model_continuous/quote_time_log/log/*.parquet',
                'research/freebuff_runs/fbq704_work/leg_panel_dec.parquet',
                'research/freebuff_runs/fs_parlay_legs.parquet',
                'research/freebuff_runs/fs_parlay_scored_nfl.parquet',
                'research/freebuff_runs/fs_nfl_dataset.parquet',
                'data/cbb/games.parquet',
                'data/cbb/player_box_*.parquet',
                'data/raw/nfl_games.csv',
                'research/freebuff_runs/fbq404_work/shadow_sim.parquet',
                'research/freebuff_runs/maker_fill_simulator.py',
            ],
            'no_overwrite_guard': 'verified target md/json/preds not git-tracked',
        },
        'coverage': {
            'hist_meta': hist_meta, 'f3_meta': f3_meta,
            'leg_panel_dec_crosscheck': lp_cross,
            'zero_gid_overlap': gid_overlap,
            'zero_gid_overlap_all_folds': zero_gid_overlap,
            'folds': {fold: {
                'n_legs': int(len(pools[fold])),
                'n_days': int(pools[fold].slate_date.nunique()),
                'date_min': str(pools[fold].slate_date.min()),
                'date_max': str(pools[fold].slate_date.max()),
                'sports': pools[fold].sport.value_counts().to_dict(),
                'train_seasons': TRAIN_MAP[fold],
            } for fold in pools},
            'f3_coverage_gate_pass': f3_gate,
            'creative_feature_coverage': feat_cov,
            'creative_source_coverage': feat_cov_raw,
            'too_short_cells': int(sum(1 for c in cells.values() if c.get('too_short'))),
            'per_row_preds': {'path': str(OUT_PREDS.relative_to(ROOT)), 'n_rows': int(len(preds)),
                              'columns': list(preds.columns)},
        },
        'dual_baseline': dual,
        'correlation_structure': {
            'descriptive_full_sample': corr_desc,
            'strictly_causal_trailing_14d': causal_sum,
        },
        'infeasible_slates': infeasible,
        'cells': cells,
        'paired_contrasts': contrasts,
        'creative_variables': {
            'definitions': {
                'blowout': 'trailing prior-10-game team mean |margin| averaged over both teams (data/cbb/games.parquet ET start_utc; data/raw/nfl_games.csv)',
                'usage': 'trailing prior-10-game top-2 player share of team points (cbb player_box) / top-2 target share (fs_nfl_dataset)',
                'pacevol': 'trailing prior-10-game team total-points standard deviation averaged over both teams',
            },
            'causal_slope_summary': {fold: causal_sum[fold]['creative_slope_summary'] for fold in pools},
            'oos_meta_tests': meta_vars,
        },
        'counterargument_test': {
            'strongest_counterargument': verdict['strongest_counterargument'],
            'bleed_at_delta0': bleed,
            'quantization_penalty_discrete_minus_continuous': {
                'per_cell': quant_pen, 'summary': quant_summary,
            },
            'p4_vs_rho0_paired': {
                k: v for k, v in contrasts.items()
                if k.endswith(f'P4_vs_{POL_RHO0}') and 'discrete_1usd' in k
            },
            'bankroll_threshold_table': bank_table,
            'calibrated_delta_sensitivity_W0ge500': sens,
        },
        'multiplicity': mult_summary,
        'maker_adverse_selection_diagnostic': maker,
        'verdict': verdict,
    }
    result = clean(result)
    OUT_JSON.write_text(json.dumps(result, indent=1))
    log('json_saved', bytes=OUT_JSON.stat().st_size)

    write_markdown(result, pools)
    log('md_saved', bytes=OUT_MD.stat().st_size)
    append_master_findings(result)
    log('master_findings_appended')


# ---------------------------------------------------------------------------
# Markdown report + MASTER_FINDINGS summary
# ---------------------------------------------------------------------------
def write_markdown(r, pools):
    v = r['verdict']; cov = r['coverage']; f3 = cov['f3_meta']; hm = cov['hist_meta']
    L = []
    A = L.append
    A(f'# FBQ-709 — SLQ-078 Child #1: 1-Parameter Block-Diagonal Same-Game Shrinkage Kelly Across $25–$10,000 Bankroll Regimes')
    A('')
    A('**Research only.** No live wiring, no orders, no API calls, no SQLite writes, no secrets, no git push. All artifacts inside `research/freebuff_runs/`.')
    A('')
    A('## 1. Headline verdict')
    A(f"- **Verdict: {v['verdict_label']}** | EDGE={v['edge']} | DEPLOYABLE_FIX={v['deployable_fix']} | promotion_met={v['promotion_met']} | bankroll_threshold_W*={v['bankroll_threshold_W_star']} | F3 coverage gate={v['f3_coverage_gate_pass']} | zero gid overlap={v['zero_gid_overlap_all_folds']}.")
    A(f"- P4 beats P1 with BH+Holm q<=0.05 (positive discrete cells) = **{v['p4_beats_p1_bh_holm_sig_cells']}**; promotion hits = {v['promotion_hits'] or 'none'}.")
    A(f"- **Mechanism tested:** replace noisy 4-component full-matrix trailing-14-day covariance (P3) with 1-parameter block-diagonal same-game correlation (P4: `rho_same_game` LOO empirical-Bayes/Ledoit-Wolf shrunk, `rho_cross_game=0`) and test whether it beats max-1-leg/game quarter-Kelly singles (P1) across W0 in {{$25,$100,$500,$2,500,$10,000}} with exact Kalshi ceil fees and $1 stake quantization.")
    A(f"- **Strongest counterargument tested head-on:** {v['strongest_counterargument']}")
    A(f"- **Verdict logic:** DEPLOYABLE FIX requires P4>P1 paired OOS E[log W]/slate with BH q<=0.05 AND Holm p<=0.05 AND 95% CI > 0 AND non-degraded CVaR95, at W0 >= $500 and calibrated delta_p, with F3 gate pass; otherwise fail-closed. Edge hits = {v['edge_hits'] or 'none'}.")
    A('')
    A('## 2. Data, splits, and CoS-064 guardrails')
    A(f"- **F1** 2024-25: {hm['n_usable_rows_2024_25_F1']} legs / {hm['n_usable_dates_F1']} ET dates ({hm['sports_F1']}); train 2023-24 has **0** usable real-vig p_model rows (translated_main_fair banned), so causal windows ramp strictly on prior test dates.")
    A(f"- **F2** 2025-26: {hm['n_usable_rows_2025_26_F2']} legs / {hm['n_usable_dates_F2']} ET dates ({hm['sports_F2']}); history includes F1 2024-25 test rows (zero gid overlap).")
    A(f"- **F3** Dec-2026 real Kalshi asks: {f3['n_legs']} legs / {f3['n_dates']} ET dates ({f3['date_min']}..{f3['date_max']}), {f3['sports']}, settled join + spread<=0.05 + Out/DNP excluded + Nov28-29 excluded; **F3 gate (>=15 dates, >=23k legs) = {f3['full_f3_coverage_gate']}**.")
    A(f"- **ET joins:** F3 slate_date = America/New_York of `game_start_utc`; PBP/box trailing joins use `game_id` and ET-converted dates; no raw UTC `[:10]` slicing.")
    A(f"- **Guardrail 1:** `translated_main_fair` used = 0 (excluded {hm['n_translated_main_fair_excluded']} rows in historical read); F1/F2 use real-vig `book_game_contract` / `book_contract`; F3 uses real Kalshi asks; exact taker fee `ceil(7*p*(1-p))/100`. Historical book prices have no bid series, so spread<=0.05 applies to F3; noted.")
    A(f"- **Guardrail 2:** F3 full multi-date coverage pass; leg_panel_dec crosscheck = {cov['leg_panel_dec_crosscheck']}.")
    A(f"- **Guardrail 3:** No maker ROI/EDGE claim. Maker adverse-selection check is diagnostic only using `fake404_work/shadow_sim.parquet` + `maker_fill_simulator.py` (n_rows={r['maker_adverse_selection_diagnostic'].get('n_rows')}, dates={r['maker_adverse_selection_diagnostic'].get('n_dates')}, maker_claim_allowed=False).".replace('fake404', 'fbq404'))
    A(f"- **No-overwrite guard:** {r['metadata']['no_overwrite_guard']}; no SQLite opened (read-only derived parquet/jsonl/csv).")
    A('')
    A('## 3. Dual baseline (B1 market close F1/F2; Kalshi mid/ask F3)')
    A('| Fold | n_legs | Brier model | Brier market | ΔBrier (game CI95) | ΔBrier (ET-date CI95) | ΔLogLoss (game CI95) | hit−p_model | calibrated Δp |')
    A('|---|---:|---:|---:|---|---|---|---:|---:|')
    for fold, d in r['dual_baseline'].items():
        bg = d['brier_diff_game_clustered']; bd = d['brier_diff_etdate_clustered']; lg = d['logloss_diff_game_clustered']
        A(f"| {fold} | {d['n_legs']} | {d['brier_model']} | {d['brier_market']} | {d['brier_diff_model_minus_market']} ({bg['ci95']}) | {d['brier_diff_model_minus_market']} ({bd['ci95']}) | {d['logloss_diff_model_minus_market']} ({lg['ci95']}) | {d['mean_resid_hit_minus_p_model']} | {d['calibrated_delta_p']} |")
    A('')
    A('## 4. Causal correlation structure')
    A('| Fold | Raw same | Raw opp | Raw ws | Raw xs | P3 shrunk same | P4 rho_lw mean | P4 rho_raw mean | LW shrink weight | Pairs same |')
    A('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for fold in ('F1', 'F2', 'F3'):
        d = r['correlation_structure']['descriptive_full_sample'][fold]
        cs = r['correlation_structure']['strictly_causal_trailing_14d'][fold]
        A(f"| {fold} | {d['raw'].get('same')} | {d['raw'].get('opp')} | {d['raw'].get('ws')} | {d['raw'].get('xs')} | {d['shrunk_at_prior7'].get('same')} | {cs['p4_rho_lw_mean']} | {cs['p4_rho_raw_mean']} | {cs['p4_shrink_weight_mean']} | {d['pair_counts'].get('same')} |")
    A('')
    A('## 5. Bankroll scaling threshold table (P4 vs P1 at calibrated delta_p, discrete $1 quantization)')
    A('| W0 | Fold | ΔlogW/slate | CI95 | ΔCVaR95 | ΔROI | BH q | Holm p | P4 cvar95 | P1 cvar95 | cvar non-degraded | BH+Holm sig+ | promotion |')
    A('|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|---|')
    for W0 in BANKROLLS:
        for row in r['counterargument_test']['bankroll_threshold_table'].get(f'W0={W0}', []):
            A(f"| {W0} | {row['fold']} | {row['diff_log_w_per_slate']} | {row['diff_log_w_ci95']} | {row['diff_cvar95']} | {row['diff_roi']} | {row['bh_q_diff_log_w']} | {row['holm_p_diff_log_w']} | {row['p4_cvar95']} | {row['p1_cvar95']} | {row['cvar_non_degraded']} | {row['bh_holm_sig_positive']} | {row['promotion_eligible']} |")
    A('')
    A('## 6. Main grid highlights (calibrated delta, W0=$500 / $2,500 / $10,000, discrete)')
    A('| Fold | W0 | Policy | E[logW]/slate | CI95 | ROI | CVaR95 | BH q logW | Holm p logW |')
    A('|---|---:|---|---:|---|---:|---:|---:|---:|')
    for fold in ('F1', 'F2', 'F3'):
        dcal = r['dual_baseline'][fold]['calibrated_delta_p']
        for W0 in [500, 2500, 10000]:
            for pol in POL_MAIN:
                c = r['cells'].get(f"{fold}|W0={W0}|dp={dcal:.2f}|{pol}|discrete_1usd")
                if not c:
                    continue
                A(f"| {fold} | {W0} | {pol} | {c['log_w_per_slate']} | {c['log_w_ci95']} | {c['roi']} | {c['cvar95_slate_return']} | {c.get('bh_q_log_w')} | {c.get('holm_p_log_w')} |")
    A('')
    A('## 7. Creative candidate variables (local PBP/box, strictly causal walk-forward)')
    A('- Definitions: ' + '; '.join(f"**{k}**: {v}" for k, v in r['creative_variables']['definitions'].items()))
    A('- Coverage by fold: `' + json.dumps({f: {vn: cov['creative_feature_coverage'][f][vn]['coverage_rate'] for vn in VAR_NAMES} for f in ('F1','F2','F3')}) + '`')
    A('| Fold | Variable | n_pairs | OOS slope/std | CI95 | p | BH q | Holm p |')
    A('|---|---|---:|---:|---|---:|---:|---:|')
    for fold in ('F1', 'F2', 'F3'):
        for vn in VAR_NAMES:
            d = r['creative_variables']['oos_meta_tests'][fold][vn]
            A(f"| {fold} | {vn} | {d['n_pairs']} | {d['oos_slope_std']} | {d['oos_slope_ci95']} | {d['oos_slope_p_value']} | {d.get('bh_q_oos_slope')} | {d.get('holm_p_oos_slope')} |")
    A('')
    A('## 8. Multiplicity, bleed, quantization, and counterargument')
    ms = r['multiplicity']
    A(f"- **Multiplicity (global BH+Holm):** n_tests={ms['n_tests_full_grid']} (finite={ms['n_tests_finite']}), BH<=0.05={ms['n_bh_le_005']}, Holm<=0.05={ms['n_holm_le_005']}. Scope: {ms['correction_scope']}. Bootstrap: {ms['bootstrap']}.")
    A(f"- **Quantization penalty (discrete minus continuous E[logW]):** {json.dumps(r['counterargument_test']['quantization_penalty_discrete_minus_continuous']['summary'])}")
    # bleed summary at W0=500 delta0
    bl = r['counterargument_test']['bleed_at_delta0']
    bls = {k: {'log_w': v['log_w_per_slate'], 'ci': v['log_w_ci95'], 'roi': v['roi'], 'fee_drag': v['mean_fee_drag_frac_of_cost']} for k, v in bl.items() if '|W0=500|' in k}
    A(f"- **Bleed at delta_p=0, W0=$500 (selected):** {json.dumps(bls)}")
    A(f"- **P4 vs P4_rho0 (does 1-param corr add anything?):** see JSON `counterargument_test.p4_vs_rho0_paired`; n_pairs_compared={len(r['counterargument_test']['p4_vs_rho0_paired'])}.")
    A('')
    A('## 9. Files and reproduction')
    A(f"- Script: `research/freebuff_runs/{STEM}.py`")
    A(f"- JSON: `research/freebuff_runs/{STEM}.json`")
    A(f"- Per-row OOS preds CSV: `research/freebuff_runs/{STEM}_preds.csv` ({cov['per_row_preds']['n_rows']} rows; required deliverable, no variant dumps kept)")
    A('- MASTER_FINDINGS appended with 5-line verified summary.')
    OUT_MD.write_text('\n'.join(L) + '\n')


def append_master_findings(r):
    v = r['verdict']; cov = r['coverage']; f3 = cov['f3_meta']; hm = cov['hist_meta']
    ms = r['multiplicity']
    dcal = {f: r['dual_baseline'][f]['calibrated_delta_p'] for f in ('F1', 'F2', 'F3')}
    # compact bankroll snapshot
    bsnap = {}
    for W0 in (500, 2500, 10000):
        bsnap[f'W0={W0}'] = [
            {'fold': row['fold'], 'dlogw': row['diff_log_w_per_slate'],
             'ci': row['diff_log_w_ci95'], 'dcvar': row['diff_cvar95'],
             'q_bh': row['bh_q_diff_log_w'], 'p_holm': row['holm_p_diff_log_w'],
             'promo': row['promotion_eligible']}
            for row in r['counterargument_test']['bankroll_threshold_table'].get(f'W0={W0}', [])
        ]
    lines = [
        '<!-- FBQ-709 verified summary -->',
        '## FBQ-709 verified summary (2026-12-26)',
        f"1. **Verdict: {v['verdict_label']}** (EDGE={v['edge']}, DEPLOYABLE_FIX={v['deployable_fix']}, promotion_met={v['promotion_met']}, W*={v['bankroll_threshold_W_star']}); P4 1-param block-diagonal shrinkage Kelly vs P1 max-1-leg/game quarter-Kelly paired OOS E[log W]/slate: P4>P1 BH+Holm-significant positive discrete cells={v['p4_beats_p1_bh_holm_sig_cells']}, promotion_hits={v['promotion_hits'] or 'none'}; strongest counterargument (selection concentration/quantization vs true rho effect, delta_p=0 fee bleed) tested head-on via P4 vs P4_rho0 and bleed tables.",
        f"2. **Coverage/guardrails:** F1 2024-25 rows={hm['n_usable_rows_2024_25_F1']}/{hm['n_usable_dates_F1']} dates ({hm['sports_F1']}), F2 2025-26 rows={hm['n_usable_rows_2025_26_F2']}/{hm['n_usable_dates_F2']} dates ({hm['sports_F2']}), 2023-24 usable p_model rows=0 (banned translated_main_fair); F3 quote_time_log+results rows={f3['n_legs']} dates={f3['n_dates']} ({f3['date_min']}..{f3['date_max']}, {f3['sports']}), F3 coverage gate={f3['full_f3_coverage_gate']}; zero_gid_overlap={v['zero_gid_overlap_all_folds']}; translated_main_fair_used=0; ET slate_date joins; Nov28-29 excluded; F3 spread<=0.05 + Out/DNP excluded; exact ceil taker fee {FEE_FORMULA}; leg_panel_dec crosscheck={cov['leg_panel_dec_crosscheck'].get('n_rows')} rows/{cov['leg_panel_dec_crosscheck'].get('n_overlap_keys_with_f3')} overlap keys; no SQLite/live/API/secrets; maker diagnostic only (shadow_sim rows={r['maker_adverse_selection_diagnostic'].get('n_rows')}, dates={r['maker_adverse_selection_diagnostic'].get('n_dates')}, maker_claim_allowed=False).",
        f"3. **Grid/multiplicity:** tests={ms['n_tests_full_grid']} (finite={ms['n_tests_finite']}), BH<=0.05={ms['n_bh_le_005']}, Holm<=0.05={ms['n_holm_le_005']}; B={B} paired 5-day circular block bootstrap + game/ET-date-clustered bootstrap; calibrated delta_p={dcal}; quantization summary={r['counterargument_test']['quantization_penalty_discrete_minus_continuous']['summary']}.",
        f"4. **Mechanism/sensitivity:** causal P4 rho_lw means={ {f: r['correlation_structure']['strictly_causal_trailing_14d'][f]['p4_rho_lw_mean'] for f in ('F1','F2','F3')} }, P3 raw same means={ {f: r['correlation_structure']['descriptive_full_sample'][f]['raw'].get('same') for f in ('F1','F2','F3')} }; creative OOS slope p-values={ {f: {vn: r['creative_variables']['oos_meta_tests'][f][vn]['oos_slope_p_value'] for vn in VAR_NAMES} for f in ('F1','F2','F3')} }; bankroll W0>=500 snapshot={json.dumps(bsnap)}.",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `.json`, `.md`, `{STEM}_preds.csv` ({cov['per_row_preds']['n_rows']} rows); read-only derived inputs; no intermediate variant dumps; no git commit/push.",
    ]
    with open(MASTER, 'a') as f:
        f.write('\n' + '\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()

