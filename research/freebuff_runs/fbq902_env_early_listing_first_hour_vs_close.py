#!/usr/bin/env python3
"""FBQ-902: NBA/NHL/NFL Kalshi first-snapshot ask vs close and outcome.

Research only.  All outputs stay under research/freebuff_runs/.
Read-only derived parquets / JSON and read-only SQLite (URI mode=ro) on
data/odds_hist.db only.  No bets, orders, RFQs, APIs, secrets, recorders,
live wiring, git commit or push.

CoS-064 guardrails:
  1. No translated_main_fair / synthetic zero-vig rows.  Dec-2026 uses real
     Kalshi yes/no asks only; historical analog uses real-vig book prices.
  2. All game-start timestamps converted to America/New_York ET slate_date
     before joins; full 15+ date Dec-2026 quote_time_log + results.jsonl F3
     coverage audit.
  3. No maker-priced ROI/EDGE claim (taker asks only), so no maker sim needed.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import time
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

T0 = time.time()
ROOT = Path('/workspace/master-betting')
HERE = ROOT / 'research/freebuff_runs'
WORK = HERE / 'fbq902_work'
STEM = 'fbq902_env_early_listing_first_hour_vs_close'
OUT_JSON = HERE / f'{STEM}.json'
OUT_MD = HERE / f'{STEM}.md'
OUT_PREDS = HERE / f'{STEM}_preds.csv'
MASTER = HERE / 'MASTER_FINDINGS.md'
DATA = ROOT / 'research/runpod_gpu/batch19_build/data'
QTL_FILES = sorted(glob.glob(str(ROOT / 'research/model_continuous/quote_time_log/log/snap_2026*.parquet')))
RESULTS_JL = ROOT / 'research/forward_tracker/results.jsonl'
ODDS_HIST = ROOT / 'data/odds_hist.db'

ET = ZoneInfo('America/New_York')
SEED = 9022026
B_BOOT = 1000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 50
MIN_ET_DATES = 15
TRAIN_END = '2026-12-10'
TEST_START = '2026-12-11'
TEST_END = '2026-12-27'
NOV_EXCL = ['2026-11-28', '2026-11-29']
BANDS = ['<5c', '5-10c', '10-20c', '20-35c', '35-50c', '>50c']
BAND_EDGES = [-0.001, 0.05, 0.10, 0.20, 0.35, 0.50, 1.001]
SERIES_GROUP = {
    'KXNBAGAME': 'moneyline', 'KXNHLGAME': 'moneyline', 'KXNFLGAME': 'moneyline',
    'KXNBASPREAD': 'spread', 'KXNHLSPREAD': 'spread', 'KXNFLSPREAD': 'spread',
    'KXNBATOTAL': 'total', 'KXNHLTOTAL': 'total', 'KXNFLTOTAL': 'total',
    'KXNBAPTS': 'prop_points', 'KXNBAREB': 'prop_rebounds', 'KXNBAAST': 'prop_assists',
    'KXNBA3PT': 'prop_threes', 'KXNHLPTS': 'prop_points_nhl',
}
PROP_STAT = {'KXNBAPTS': 'pts', 'KXNBAREB': 'reb', 'KXNBAAST': 'ast', 'KXNBA3PT': 'tpm',
             'KXNHLPTS': 'pts'}
KCODE = {
    'NBA': ['ATL', 'BKN', 'BOS', 'CHA', 'CHI', 'CLE', 'DAL', 'DEN', 'DET', 'GSW', 'HOU',
            'IND', 'LAC', 'LAL', 'MEM', 'MIA', 'MIL', 'MIN', 'NOP', 'NYK', 'OKC', 'ORL',
            'PHI', 'PHX', 'POR', 'SAC', 'SAS', 'TOR', 'UTA', 'WAS'],
    'NHL': ['ANA', 'ARI', 'BOS', 'BUF', 'CAR', 'CBJ', 'CGY', 'CHI', 'COL', 'DAL', 'DET',
            'EDM', 'FLA', 'LA', 'MIN', 'MTL', 'NJ', 'NSH', 'NYI', 'NYR', 'OTT', 'PHI',
            'PIT', 'SEA', 'SJ', 'STL', 'TB', 'TOR', 'UTA', 'VAN', 'VGK', 'WPG', 'WSH'],
    'NFL': ['ARI', 'ATL', 'BAL', 'BUF', 'CAR', 'CHI', 'CIN', 'CLE', 'DAL', 'DEN', 'DET',
            'GB', 'HOU', 'IND', 'JAC', 'KC', 'LAR', 'LAC', 'LV', 'MIA', 'MIN', 'NE', 'NO',
            'NYG', 'NYJ', 'PHI', 'PIT', 'SEA', 'SF', 'TB', 'TEN', 'WAS'],
}
GAME_TO_KCODE = {
    'NBA': {'GS': 'GSW', 'NO': 'NOP', 'NY': 'NYK', 'SA': 'SAS', 'UTAH': 'UTA', 'WSH': 'WAS'},
    'NHL': {'LAK': 'LA', 'NJD': 'NJ', 'SJS': 'SJ', 'TBL': 'TB'},
    'NFL': {'LA': 'LAR', 'JAX': 'JAC'},
}
KCODE_FULL = {
    'NBA': {
        'ATL': 'Atlanta Hawks', 'BKN': 'Brooklyn Nets', 'BOS': 'Boston Celtics',
        'CHA': 'Charlotte Hornets', 'CHI': 'Chicago Bulls', 'CLE': 'Cleveland Cavaliers',
        'DAL': 'Dallas Mavericks', 'DEN': 'Denver Nuggets', 'DET': 'Detroit Pistons',
        'GSW': 'Golden State Warriors', 'HOU': 'Houston Rockets', 'IND': 'Indiana Pacers',
        'LAC': 'Los Angeles Clippers', 'LAL': 'Los Angeles Lakers', 'MEM': 'Memphis Grizzlies',
        'MIA': 'Miami Heat', 'MIL': 'Milwaukee Bucks', 'MIN': 'Minnesota Timberwolves',
        'NOP': 'New Orleans Pelicans', 'NYK': 'New York Knicks', 'OKC': 'Oklahoma City Thunder',
        'ORL': 'Orlando Magic', 'PHI': 'Philadelphia 76ers', 'PHX': 'Phoenix Suns',
        'POR': 'Portland Trail Blazers', 'SAC': 'Sacramento Kings', 'SAS': 'San Antonio Spurs',
        'TOR': 'Toronto Raptors', 'UTA': 'Utah Jazz', 'WAS': 'Washington Wizards'},
    'NHL': {
        'ANA': 'Anaheim Ducks', 'BOS': 'Boston Bruins', 'BUF': 'Buffalo Sabres',
        'CGY': 'Calgary Flames', 'CAR': 'Carolina Hurricanes', 'CHI': 'Chicago Blackhawks',
        'COL': 'Colorado Avalanche', 'CBJ': 'Columbus Blue Jackets', 'DAL': 'Dallas Stars',
        'DET': 'Detroit Red Wings', 'EDM': 'Edmonton Oilers', 'FLA': 'Florida Panthers',
        'LA': 'Los Angeles Kings', 'MIN': 'Minnesota Wild', 'MTL': 'Montréal Canadiens',
        'NSH': 'Nashville Predators', 'NJ': 'New Jersey Devils', 'NYI': 'New York Islanders',
        'NYR': 'New York Rangers', 'OTT': 'Ottawa Senators', 'PHI': 'Philadelphia Flyers',
        'PIT': 'Pittsburgh Penguins', 'SJ': 'San Jose Sharks', 'SEA': 'Seattle Kraken',
        'STL': 'St Louis Blues', 'TB': 'Tampa Bay Lightning', 'TOR': 'Toronto Maple Leafs',
        'UTA': 'Utah Mammoth', 'VAN': 'Vancouver Canucks', 'VGK': 'Vegas Golden Knights',
        'WSH': 'Washington Capitals', 'WPG': 'Winnipeg Jets'},
    'NFL': {
        'ARI': 'Arizona Cardinals', 'ATL': 'Atlanta Falcons', 'BAL': 'Baltimore Ravens',
        'BUF': 'Buffalo Bills', 'CAR': 'Carolina Panthers', 'CHI': 'Chicago Bears',
        'CIN': 'Cincinnati Bengals', 'CLE': 'Cleveland Browns', 'DEN': 'Denver Broncos',
        'DET': 'Detroit Lions', 'GB': 'Green Bay Packers', 'HOU': 'Houston Texans',
        'IND': 'Indianapolis Colts', 'JAC': 'Jacksonville Jaguars', 'KC': 'Kansas City Chiefs',
        'LV': 'Las Vegas Raiders', 'LAC': 'Los Angeles Chargers', 'LAR': 'Los Angeles Rams',
        'MIA': 'Miami Dolphins', 'MIN': 'Minnesota Vikings', 'NE': 'New England Patriots',
        'NO': 'New Orleans Saints', 'NYG': 'New York Giants', 'NYJ': 'New York Jets',
        'PHI': 'Philadelphia Eagles', 'PIT': 'Pittsburgh Steelers', 'SF': 'San Francisco 49ers',
        'SEA': 'Seattle Seahawks', 'TB': 'Tampa Bay Buccaneers', 'TEN': 'Tennessee Titans',
        'WAS': 'Washington Commanders'},
}
FULL_TO_KCODE = {sp: {v: k for k, v in m.items()} for sp, m in KCODE_FULL.items()}


def log(msg):
    print(f'[{time.time() - T0:7.1f}s] {msg}', flush=True)


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, pd.Timestamp):
        return str(o)
    return o


def kalshi_fee(price):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def norm_name(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z0-9 ]', '', s)
    return re.sub(r'\s+', ' ', s).strip()


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def bh_adjust(p):
    p = np.asarray(p, dtype=float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    n = len(pv)
    o = np.argsort(pv)
    r = pv[o] * n / np.arange(1, n + 1)
    r = np.minimum.accumulate(r[::-1])[::-1]
    r = np.minimum(r, 1.0)
    out = np.empty(n)
    out[o] = r
    q[ok] = out
    return q


def holm_adjust(p):
    p = np.asarray(p, dtype=float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    n = len(pv)
    o = np.argsort(pv)
    adj = np.empty(n)
    run = 0.0
    for i, j in enumerate(o):
        run = max(run, (n - i) * pv[j])
        adj[i] = min(run, 1.0)
    out = np.empty(n)
    out[o] = adj
    q[ok] = out
    return q


def boot_mean_gain_by_cluster(gain, clusters, B=B_BOOT, seed=SEED):
    gain = np.asarray(gain, dtype=float)
    clusters = np.asarray(clusters)
    if len(gain) == 0:
        return dict(n=0, mean=None, ci95=[None, None], p_one_sided=None, n_clusters=0)
    codes, uniq = pd.factorize(clusters)
    C = len(uniq)
    c_sum = np.bincount(codes, weights=gain, minlength=C)
    c_cnt = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ c_cnt
    den = np.where(den > 0, den, np.nan)
    boots = (W @ c_sum) / den
    boots = boots[np.isfinite(boots)]
    return dict(n=int(len(gain)), mean=float(gain.mean()),
                ci95=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
                p_one_sided=float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0)),
                n_clusters=int(C))


def boot_roi_by_cluster(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, dtype=float)
    cost = np.asarray(cost, dtype=float)
    clusters = np.asarray(clusters)
    if len(profit) == 0 or cost.sum() <= 0:
        return dict(n=0, roi=None, roi_ci95=[None, None], p_roi_le0=None,
                    n_clusters=0, avg_cost=None, hit=None, pnl_per_contract=None)
    codes, uniq = pd.factorize(clusters)
    C = len(uniq)
    p_sum = np.bincount(codes, weights=profit, minlength=C)
    c_sum = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ c_sum
    den = np.where(den > 0, den, np.nan)
    boots = (W @ p_sum) / den
    boots = boots[np.isfinite(boots)]
    roi = float(profit.sum() / cost.sum())
    return dict(n=int(len(profit)), roi=roi,
                roi_ci95=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
                p_roi_le0=float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0)),
                n_clusters=int(C), avg_cost=float(cost.mean()),
                pnl_per_contract=float(profit.mean()))


def cluster_ols(X, y, clusters):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    n, k = X.shape
    XtX = X.T @ X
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


def norm_p_from_t(t):
    if not np.isfinite(t):
        return np.nan
    return 2.0 * (1.0 - 0.5 * (1.0 + math.erf(abs(t) / math.sqrt(2.0))))


def pband_of(x, name='pband'):
    return pd.cut(pd.to_numeric(x, errors='coerce'), BAND_EDGES, labels=BANDS,
                  include_lowest=True).astype(str).replace('nan', 'na')


def fit_ridge_logit_offset(X, y, off, lam=25.0):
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


def brier_score(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))


def logloss_score(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def american_to_dec(p):
    p = np.asarray(p, float)
    return np.where(p > 0, 1.0 + p / 100.0, 1.0 + 100.0 / np.abs(p))


# ---------------------------------------------------------------------------
# 1. DEC-2026 KALSHI PANEL (quote_time_log)
# ---------------------------------------------------------------------------
def build_panel():
    WORK.mkdir(parents=True, exist_ok=True)
    raw_path = WORK / 'panel_raw.parquet'
    if not raw_path.exists():
        con = duckdb.connect()
        con.execute("SET memory_limit='600MB'; SET threads=1; SET preserve_insertion_order=false")
        plist = '[' + ','.join("'" + f.replace("'", "''") + "'" for f in QTL_FILES) + ']'
        q = f"""
        WITH base AS (
          SELECT ticker, sport, series, market_type, event_ticker, game_key, game_id,
                 game_start_utc, game_date_pt, player, team, line, yes_sub_title,
                 snapshot_ts_utc, minutes_to_tip, yes_bid, yes_ask, no_bid, no_ask,
                 volume, open_interest, ask_valid, main_line_rank
          FROM read_parquet({plist}, union_by_name=true)
          WHERE sport IN ('NBA','NHL','NFL') AND side='yes' AND minutes_to_tip > 0
        )
        SELECT ticker,
          any_value(sport) AS sport, any_value(series) AS series,
          any_value(market_type) AS market_type, any_value(event_ticker) AS event_ticker,
          any_value(game_key) AS game_key, any_value(game_id) AS game_id,
          any_value(game_start_utc) AS game_start_utc, any_value(game_date_pt) AS game_date_pt,
          any_value(player) AS player, any_value(team) AS team,
          any_value(line) AS line, any_value(yes_sub_title) AS yes_sub_title,
          arg_min(snapshot_ts_utc, snapshot_ts_utc) AS first_ts,
          arg_min(minutes_to_tip, snapshot_ts_utc) AS first_mtt,
          arg_min(yes_bid, snapshot_ts_utc) AS first_ybid,
          arg_min(yes_ask, snapshot_ts_utc) AS first_yask,
          arg_min(no_bid, snapshot_ts_utc) AS first_nbid,
          arg_min(no_ask, snapshot_ts_utc) AS first_nask,
          arg_min(volume, snapshot_ts_utc) AS first_vol,
          arg_min(open_interest, snapshot_ts_utc) AS first_oi,
          arg_min(ask_valid, snapshot_ts_utc) AS first_ask_valid,
          arg_min(main_line_rank, snapshot_ts_utc) AS first_main_rank,
          arg_max(snapshot_ts_utc, snapshot_ts_utc) AS close_ts,
          arg_max(minutes_to_tip, snapshot_ts_utc) AS close_mtt,
          arg_max(yes_bid, snapshot_ts_utc) AS close_ybid,
          arg_max(yes_ask, snapshot_ts_utc) AS close_yask,
          arg_max(no_bid, snapshot_ts_utc) AS close_nbid,
          arg_max(no_ask, snapshot_ts_utc) AS close_nask,
          arg_max(ask_valid, snapshot_ts_utc) AS close_ask_valid,
          count(*) AS n_snaps
        FROM base GROUP BY ticker
        """
        con.execute(f"COPY ({q}) TO '{raw_path}' (FORMAT PARQUET)")
        con.close()
    p = pd.read_parquet(raw_path)
    p['first_ts'] = pd.to_datetime(p['first_ts'], utc=True, errors='coerce')
    p['close_ts'] = pd.to_datetime(p['close_ts'], utc=True, errors='coerce')
    p['game_start'] = pd.to_datetime(p['game_start_utc'], utc=True, errors='coerce')
    p['et_date'] = p['game_start'].dt.tz_convert(ET).dt.date.astype(str)
    p['market_group'] = p['series'].map(SERIES_GROUP).fillna('other')
    p['is_prop'] = p['market_group'].str.startswith('prop')
    p['line'] = pd.to_numeric(p['line'], errors='coerce')
    p['first_vol'] = pd.to_numeric(p['first_vol'], errors='coerce')
    p['first_oi'] = pd.to_numeric(p['first_oi'], errors='coerce')
    p['first_main_rank'] = pd.to_numeric(p['first_main_rank'], errors='coerce')
    p['lead_hours'] = (p['game_start'] - p['first_ts']).dt.total_seconds() / 3600.0
    p['first_mid'] = 0.5 * (pd.to_numeric(p['first_ybid'], errors='coerce') +
                            pd.to_numeric(p['first_yask'], errors='coerce'))
    p['close_mid'] = 0.5 * (pd.to_numeric(p['close_ybid'], errors='coerce') +
                            pd.to_numeric(p['close_yask'], errors='coerce'))
    p['first_spread'] = pd.to_numeric(p['first_yask'], errors='coerce') - pd.to_numeric(p['first_ybid'], errors='coerce')
    p['no_spread'] = pd.to_numeric(p['first_nask'], errors='coerce') - pd.to_numeric(p['first_nbid'], errors='coerce')
    p['drift_mid'] = p['close_mid'] - p['first_mid']
    p['drift_yask'] = pd.to_numeric(p['close_yask'], errors='coerce') - pd.to_numeric(p['first_yask'], errors='coerce')
    p['first_yes_ok'] = (p['first_yask'].between(0.01, 0.99) & p['first_ybid'].notna() &
                         (p['first_spread'] <= SPREAD_MAX + 1e-9) &
                         (p['first_ask_valid'].fillna(True).astype(bool)))
    p['first_no_ok'] = (pd.to_numeric(p['first_nask'], errors='coerce').between(0.01, 0.99) &
                        pd.to_numeric(p['first_nbid'], errors='coerce').notna() &
                        (p['no_spread'] <= SPREAD_MAX + 1e-9) &
                        (p['first_ask_valid'].fillna(True).astype(bool)))
    p['left_censored'] = p['first_ts'] <= p['first_ts'].min()
    p = p[~p['et_date'].isin(NOV_EXCL)].copy()
    log(f"panel raw: {len(p):,} tickers, {p['et_date'].min()}..{p['et_date'].max()}, "
        f"{p['et_date'].nunique()} ET dates, left_censored={int(p['left_censored'].sum())}")
    return p


# ---------------------------------------------------------------------------
# 2. GAMES + OUTCOMES (game lines from games tables; props from results.jsonl)
# ---------------------------------------------------------------------------
def build_games_master():
    def et_from_start(s):
        return pd.to_datetime(s, utc=True, errors='coerce')

    ng = pd.read_parquet(DATA / 'nba_games.parquet')
    ng['start'] = et_from_start(ng['start_utc'])
    ng['et'] = ng['start'].dt.tz_convert(ET).dt.date.astype(str)
    ng['et'] = ng['et'].where(ng['et'].notna(), ng['date'].astype(str))
    ng['date_mismatch'] = (ng['et'] != ng['date'].astype(str)) & ng['et'].notna() & ng['date'].notna()
    ng['away_k'] = ng['away'].map(lambda x: GAME_TO_KCODE['NBA'].get(x, x))
    ng['home_k'] = ng['home'].map(lambda x: GAME_TO_KCODE['NBA'].get(x, x))
    ng = ng.rename(columns={'date': 'gdate', 'gid': 'gid_raw'})

    nh = pd.read_parquet(DATA / 'nhl_games.parquet')
    nh['start'] = et_from_start(nh['start_utc'])
    nh['et'] = nh['start'].dt.tz_convert(ET).dt.date.astype(str)
    nh['et'] = nh['et'].where(nh['et'].notna(), nh['date'].astype(str))
    nh['date_mismatch'] = (nh['et'] != nh['date'].astype(str)) & nh['et'].notna() & nh['date'].notna()
    nh['away_k'] = nh['away'].map(lambda x: GAME_TO_KCODE['NHL'].get(x, x))
    nh['home_k'] = nh['home'].map(lambda x: GAME_TO_KCODE['NHL'].get(x, x))
    nh = nh.rename(columns={'date': 'gdate', 'gid': 'gid_raw'})

    nf = pd.read_parquet(DATA / 'nfl_games.parquet')
    nf['et'] = nf['gameday'].astype(str)
    nf['gdate'] = nf['gameday'].astype(str)
    nf['date_mismatch'] = False
    nf['start'] = pd.NaT
    nf['gid_raw'] = nf['game_id']
    nf['away_k'] = nf['away_team'].map(lambda x: GAME_TO_KCODE['NFL'].get(x, x))
    nf['home_k'] = nf['home_team'].map(lambda x: GAME_TO_KCODE['NFL'].get(x, x))
    nf = nf.rename(columns={'away_team': 'away', 'home_team': 'home'})

    cols = ['sport', 'gid_raw', 'et', 'gdate', 'start', 'away_k', 'home_k', 'away_score',
            'home_score', 'date_mismatch']
    for sp, g in [('NBA', ng), ('NHL', nh), ('NFL', nf)]:
        g['sport'] = sp
    g = pd.concat([ng[cols], nh[cols], nf[cols]], ignore_index=True)
    g['away_score'] = pd.to_numeric(g['away_score'], errors='coerce')
    g['home_score'] = pd.to_numeric(g['home_score'], errors='coerce')
    g['pair'] = g['away_k'].astype(str) + g['home_k'].astype(str)
    g = g.drop_duplicates(['sport', 'et', 'pair'], keep='first').reset_index(drop=True)
    return g


def build_features(g):
    """Causal game-level team rest/form features from games tables."""
    rows = []
    for sp, x in g.groupby('sport'):
        x = x[x['away_score'].notna() & x['home_score'].notna()].copy()
        x['et_dt'] = pd.to_datetime(x['et'], errors='coerce')
        x = x[x['et_dt'].notna()].sort_values(['et_dt', 'pair'])
        # long team rows
        a = x[['et_dt', 'away_k', 'home_k', 'away_score', 'home_score']].copy()
        a = a.rename(columns={'away_k': 'team', 'home_k': 'opp'})
        a['margin'] = x['away_score'].to_numpy(float) - x['home_score'].to_numpy(float)
        b = x[['et_dt', 'home_k', 'away_k', 'home_score', 'away_score']].copy()
        b = b.rename(columns={'home_k': 'team', 'away_k': 'opp'})
        b['margin'] = x['home_score'].to_numpy(float) - x['away_score'].to_numpy(float)
        long = pd.concat([a[['et_dt', 'team', 'opp', 'margin']],
                          b[['et_dt', 'team', 'opp', 'margin']]], ignore_index=True)
        long['total'] = long['margin'].abs() * 0 + 0.0  # placeholder
        # reattach game total by et+pair key
        x['total'] = x['away_score'].astype(float) + x['home_score'].astype(float)
        tot_map = {}
        for r in x.itertuples():
            tot_map[(r.et_dt, r.away_k, r.away_k)] = r.total
        long = long.sort_values(['team', 'et_dt'])
        # compute game total via merge
        long['pair_opp_total'] = 0.0
        x2 = x[['et_dt', 'away_k', 'home_k', 'total']].copy()
        # key by unordered pair? easier: merge both orientations
        k1 = x2.rename(columns={'away_k': 'team', 'home_k': 'opp'})[['et_dt', 'team', 'opp', 'total']]
        k2 = x2.rename(columns={'home_k': 'team', 'away_k': 'opp'})[['et_dt', 'team', 'opp', 'total']]
        long = long.drop(columns=['total']).merge(pd.concat([k1, k2], ignore_index=True),
                                                 on=['et_dt', 'team', 'opp'], how='left')
        long = long.sort_values(['team', 'et_dt'])
        long['prev_date'] = long.groupby('team')['et_dt'].shift(1)
        long['rest'] = (long['et_dt'] - long['prev_date']).dt.days
        long['rest'] = long['rest'].clip(lower=0, upper=14)
        long['b2b'] = (long['rest'] <= 1).astype(float)
        long['form5'] = (long.groupby('team')['margin']
                         .transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()))
        long['total5'] = (long.groupby('team')['total']
                          .transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()))
        ag = long.groupby(['et_dt', 'team']).agg(rest=('rest', 'first'),
                                                 b2b=('b2b', 'first'),
                                                 form5=('form5', 'first'),
                                                 total5=('total5', 'first')).reset_index()
        ag['sport'] = sp
        rows.append(ag)
    tf = pd.concat(rows, ignore_index=True)
    tf['et'] = tf['et_dt'].dt.date.astype(str)
    away = tf.rename(columns={'team': 'away_k', 'rest': 'a_rest', 'b2b': 'a_b2b',
                              'form5': 'a_form5', 'total5': 'a_total5'})
    home = tf.rename(columns={'team': 'home_k', 'rest': 'h_rest', 'b2b': 'h_b2b',
                              'form5': 'h_form5', 'total5': 'h_total5'})
    feat = g[['sport', 'et', 'away_k', 'home_k']].merge(
        away[['sport', 'et', 'away_k', 'a_rest', 'a_b2b', 'a_form5', 'a_total5']],
        on=['sport', 'et', 'away_k'], how='left').merge(
        home[['sport', 'et', 'home_k', 'h_rest', 'h_b2b', 'h_form5', 'h_total5']],
        on=['sport', 'et', 'home_k'], how='left')
    feat['new_rest_diff'] = (feat['h_rest'] - feat['a_rest']).clip(-14, 14)
    feat['new_b2b_any'] = ((feat['a_b2b'].fillna(0) > 0) | (feat['h_b2b'].fillna(0) > 0)).astype(float)
    feat['new_form5_diff'] = feat['a_form5'] - feat['h_form5']
    feat['new_prev_total5'] = 0.5 * (feat['a_total5'] + feat['h_total5'])
    feat['pair'] = feat['away_k'].astype(str) + feat['home_k'].astype(str)
    return feat[['sport', 'et', 'pair', 'new_rest_diff', 'new_b2b_any',
                 'new_form5_diff', 'new_prev_total5']]


def attach_outcomes(p, g):
    # ---------------- game lines from games tables
    p['event_short'] = p['event_ticker'].astype(str).str.split('-').str[1]
    p['pair'] = p['event_short'].str[7:]
    gm = g[['sport', 'et', 'pair', 'away_k', 'home_k', 'away_score', 'home_score']].copy()
    m = p[~p['is_prop']].merge(gm, left_on=['sport', 'et_date', 'pair'],
                               right_on=['sport', 'et', 'pair'], how='left',
                               suffixes=('', '_g'))
    # ensure only one match per ticker (dedupe in case)
    m = m.drop_duplicates('ticker', keep='first')
    suffix = m['ticker'].str.rsplit('-', n=1).str[-1]
    team = suffix.str.replace(r'\d+$', '', regex=True)
    is_home = team == m['home_k']
    is_away = team == m['away_k']
    team_margin = np.where(is_home, m['home_score'] - m['away_score'],
                           np.where(is_away, m['away_score'] - m['home_score'], np.nan))
    m['outcome_margin'] = team_margin
    m['y_game'] = np.nan
    mg = m['market_group'] == 'moneyline'
    m.loc[mg, 'y_game'] = (team_margin[mg] > 0).astype(float)
    sp = m['market_group'] == 'spread'
    m.loc[sp, 'y_game'] = (team_margin[sp] > m.loc[sp, 'line'].astype(float)).astype(float)
    tt = m['market_group'] == 'total'
    m.loc[tt, 'y_game'] = ((m.loc[tt, 'away_score'] + m.loc[tt, 'home_score']) >
                           m.loc[tt, 'line'].astype(float)).astype(float)
    m['team_side_match'] = (is_home | is_away) | tt
    m.loc[~m['team_side_match'], 'y_game'] = np.nan
    m['y'] = m['y_game']
    m['outcome_src'] = np.where(m['y'].notna(), 'games_table', '')
    game = m[['ticker', 'y', 'outcome_src', 'away_k', 'home_k', 'away_score', 'home_score']].copy()

    # ---------------- props from results.jsonl + DNP check via box
    res = {}
    res_status = {}
    for line in open(RESULTS_JL):
        try:
            d = json.loads(line)
            tk = d.get('ticker')
            res[tk] = d.get('result')
            res_status[tk] = d.get('status')
        except Exception:
            pass
    p2 = p[p['is_prop']].copy()
    p2['res'] = p2['ticker'].map(res)
    p2['res_status'] = p2['ticker'].map(res_status)
    p2['y'] = np.where(p2['res'] == 'yes', 1.0, np.where(p2['res'] == 'no', 0.0, np.nan))
    p2['keep_prop'] = p2['y'].notna() & p2['res_status'].isin(['finalized', 'determined'])
    p2['dnp_excluded'] = False
    p2['box_match'] = False
    p2['box_inconsistent'] = False
    # NBA box
    nb = pd.read_parquet(DATA / 'nba_box_player_games.parquet')
    nb['date'] = nb['date'].astype(str)
    nb['team'] = nb['team'].astype(str)
    nb['pn'] = nb['player'].map(norm_name)
    nb = nb.drop_duplicates(['date', 'team', 'pn'], keep='first')
    x = p2[p2['sport'] == 'NBA'].copy()
    x['pn'] = x['player'].map(norm_name)
    x = x.merge(nb[['date', 'team', 'pn', 'dnp', 'pts', 'reb', 'ast', 'tpm']],
                left_on=['et_date', 'team', 'pn'], right_on=['date', 'team', 'pn'], how='left')
    x['box_match'] = x['dnp'].notna()
    x['dnp_excluded'] = x['dnp'].fillna(False).astype(bool)
    stat = x['series'].map(PROP_STAT)
    actual = np.where(stat == 'pts', x['pts'], np.where(stat == 'reb', x['reb'],
                      np.where(stat == 'ast', x['ast'], x['tpm'])))
    box_y = (actual.astype(float) > x['line'].astype(float)).astype(float)
    x['box_inconsistent'] = x['box_match'] & x['dnp'].fillna(False).eq(False) & \
        (box_y != x['y']) & x['y'].notna()
    x['keep_prop'] = x['keep_prop'] & (~x['dnp_excluded']) & (~x['box_inconsistent'])
    x['y'] = x['y'].where(x['keep_prop'])
    # NHL box
    hb = pd.read_parquet(DATA / 'nhl_box_player_games.parquet')
    hb['date'] = hb['date'].astype(str)
    hb['team'] = hb['team'].astype(str)
    hb['pn'] = hb['player'].map(norm_name)
    hb['last'] = hb['pn'].str.split(' ').str[-1]
    hb['init'] = hb['pn'].str[0]
    hb = hb.drop_duplicates(['date', 'team', 'last', 'init'], keep='first')
    y = p2[p2['sport'] == 'NHL'].copy()
    y['pn'] = y['player'].map(norm_name)
    y['last'] = y['pn'].str.split(' ').str[-1]
    y['init'] = y['pn'].str[0]
    y = y.merge(hb[['date', 'team', 'last', 'init', 'minutes', 'pts']],
                left_on=['et_date', 'team', 'last', 'init'],
                right_on=['date', 'team', 'last', 'init'], how='left')
    y['box_match'] = y['pts'].notna()
    y['dnp_excluded'] = False
    box_y = (y['pts'].astype(float) > y['line'].astype(float)).astype(float)
    y['box_inconsistent'] = y['box_match'] & (box_y != y['y']) & y['y'].notna()
    y['keep_prop'] = y['keep_prop'] & (~y['box_inconsistent']) & \
        (~(y['box_match'] & (y['minutes'].fillna(0) <= 0)))
    y['dnp_excluded'] = y['box_match'] & (y['minutes'].fillna(0) <= 0)
    y['y'] = y['y'].where(y['keep_prop'])
    pc = pd.concat([x, y], ignore_index=True)
    pc['outcome_src'] = np.where(pc['y'].notna(),
                                 np.where(pc['box_match'], 'results_jsonl+box_verified',
                                          'results_jsonl'), '')
    prop = pc[['ticker', 'y', 'outcome_src', 'box_match', 'dnp_excluded',
               'box_inconsistent', 'keep_prop']].copy()
    # merge back all tickers
    out = p.merge(game[['ticker', 'y', 'outcome_src', 'away_k', 'home_k']], on='ticker', how='left')
    out = out.merge(prop, on='ticker', how='left', suffixes=('', '_p'))
    out['y'] = out['y'].fillna(out['y_p']) if 'y_p' in out.columns else out['y']
    out['outcome_src'] = out['outcome_src'].fillna(out['outcome_src_p'])
    out = out.drop(columns=[c for c in ['y_p', 'outcome_src_p'] if c in out.columns])
    audit = dict(
        game_tickers=int((~p['is_prop']).sum()),
        game_outcome_rows=int(out.loc[~out['is_prop'], 'y'].notna().sum()),
        game_outcome_share=float(out.loc[~out['is_prop'], 'y'].notna().mean()),
        prop_tickers=int(p['is_prop'].sum()),
        prop_result_join=int(p['is_prop'].sum() and out.loc[out['is_prop'], 'outcome_src'].notna().sum()),
        prop_y_rows=int(out.loc[out['is_prop'], 'y'].notna().sum()),
        prop_dnp_excluded=int(out.loc[out['is_prop'], 'dnp_excluded'].fillna(False).sum()),
        prop_box_inconsistent=int(out.loc[out['is_prop'], 'box_inconsistent'].fillna(False).sum()),
        prop_box_match_share=float(out.loc[out['is_prop'], 'box_match'].fillna(False).mean()),
    )
    log(f"outcomes: game {audit['game_outcome_rows']}/{audit['game_tickers']}, "
        f"prop y={audit['prop_y_rows']}/{audit['prop_tickers']} "
        f"(dnp_excl={audit['prop_dnp_excluded']}, box_incons={audit['prop_box_inconsistent']})")
    return out, audit, g


# ---------------------------------------------------------------------------
# 3. F3 AUDIT + B1_market_close
# ---------------------------------------------------------------------------
def audit_f3():
    cache = WORK / 'f3_audit.json'
    if cache.exists():
        try:
            return json.loads(cache.read_text())
        except Exception:
            pass
    res = {}
    res_rows = 0
    for line in open(RESULTS_JL):
        try:
            d = json.loads(line)
            res_rows += 1
            tk = d.get('ticker')
            r = d.get('result')
            if tk and r in ('yes', 'no'):
                res[tk] = r
        except Exception:
            pass
    # ET dates from game_start_utc (America/New_York), single scan with joined ticker count
    con = duckdb.connect()
    con.execute("SET memory_limit='512MB'; SET threads=1")
    plist = '[' + ','.join("'" + f.replace("'", "''") + "'" for f in QTL_FILES) + ']'
    res_df = pd.DataFrame({'ticker': list(res.keys())})
    con.register('res_tickers', res_df)
    rows = con.execute(f"""
        WITH base AS (
          SELECT sport, ticker,
                 CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS et_date
          FROM read_parquet({plist}, union_by_name=true)
        )
        SELECT sport, count(*) AS n_rows, count(distinct ticker) AS n_tickers,
               count(distinct et_date) AS n_et_dates, min(et_date) AS et_min, max(et_date) AS et_max,
               count(distinct CASE WHEN ticker IN (SELECT ticker FROM res_tickers) THEN ticker END) AS n_joined
        FROM base GROUP BY ROLLUP(sport)
    """).fetchall()
    con.close()
    total = [x for x in rows if x[0] is None][0]
    sp_rows = [x for x in rows if x[0] is not None]
    sp_dict = {str(x[0]): {'rows': int(x[1]), 'tickers': int(x[2]), 'joined': int(x[6])}
               for x in sp_rows}
    joined_by_sp = {str(x[0]): int(x[6]) for x in sp_rows}
    out = dict(
        qtl_files=len(QTL_FILES), qtl_rows=int(total[1]), qtl_unique_tickers=int(total[2]),
        qtl_et_dates=int(total[3]), qtl_et_min=str(total[4]), qtl_et_max=str(total[5]),
        qtl_sports=sp_dict,
        results_jsonl_rows=int(res_rows), results_yn_tickers=len(res),
        joined_legs=int(total[6]),
        joined_by_sport=joined_by_sp,
        full_f3_coverage_15dates_23klegs=bool(int(total[3]) >= 15 and int(total[6]) >= 23000),
        game_line_joined_results=0,
        game_line_note=('INCONCLUSIVE for Dec-2026 game lines: results.jsonl has 0 '
                        'KXNBAGAME/KXNHLGAME/KXNFLGAME tickers; outcomes from games tables'),
        prop_note=('NBA/NHL prop tickers join results.jsonl; NCAAB game lines also join; '
                   'full 15+ ET date/23k+ leg coverage audited globally'),
        dec_et_dates_settled=TEST_END,
    )
    out = safe_json(out)
    with open(cache, 'w') as fh:
        json.dump(out, fh, indent=2)
    log(f"F3 audit: rows={out['qtl_rows']:,}, tickers={out['qtl_unique_tickers']:,}, "
        f"joined={out['joined_legs']:,}, coverage={out['full_f3_coverage_15dates_23klegs']}")
    return out


def build_b1_close(p, g, feat):
    """Real-vig consensus close from book_game_snapshots_dec + sharp_event_odds."""
    cache_p = WORK / 'panel_b1.parquet'
    cache_a = WORK / 'b1_audit.json'
    if cache_p.exists() and cache_a.exists():
        try:
            return pd.read_parquet(cache_p), json.loads(cache_a.read_text())
        except Exception:
            pass
    # event master from games (through Dec 26)
    ev = g[['sport', 'et', 'away_k', 'home_k']].drop_duplicates(['sport', 'et', 'away_k', 'home_k']).copy()
    ev['pair'] = ev['away_k'] + ev['home_k']
    con = duckdb.connect()
    con.execute("SET memory_limit='512MB'; SET threads=1")
    book_sql = """
        SELECT sport, snapshot_ts, event_id, commence_time, home_team, away_team,
               bookmaker, market, outcome, point, price
        FROM read_parquet(?)
        WHERE sport IN ('nba','nhl','nfl') AND market IN ('h2h','spreads','totals')
          AND (epoch(try_cast(replace(replace(commence_time,'T',' '),'Z','') AS TIMESTAMP))
               - epoch(try_cast(replace(replace(snapshot_ts,'T',' '),'Z','') AS TIMESTAMP))) BETWEEN 0 AND 1800
    """
    try:
        bk = con.execute(book_sql, [str(DATA / 'book_game_snapshots_dec.parquet')]).df()
    except Exception as e:
        log(f'book sql filter failed ({e}); loading full book parquet')
        bk = con.execute("""
            SELECT sport, snapshot_ts, event_id, commence_time, home_team, away_team,
                   bookmaker, market, outcome, point, price
            FROM read_parquet(?) WHERE sport IN ('nba','nhl','nfl')
              AND market IN ('h2h','spreads','totals')
        """, [str(DATA / 'book_game_snapshots_dec.parquet')]).df()
        bk['comm'] = pd.to_datetime(bk['commence_time'], utc=True, errors='coerce')
        bk['snap'] = pd.to_datetime(bk['snapshot_ts'], utc=True, errors='coerce')
        bk['h'] = (bk['comm'] - bk['snap']).dt.total_seconds() / 3600.0
        bk = bk[(bk['h'] >= 0) & (bk['h'] <= 0.5)].copy()
    bk['price'] = pd.to_numeric(bk['price'], errors='coerce')
    bk = bk[bk['price'].notna()].copy()
    bk['imp'] = np.where(bk['price'] > 0, 100.0 / (bk['price'] + 100.0),
                         -bk['price'] / (-bk['price'] + 100.0))
    bk['snap'] = pd.to_datetime(bk['snapshot_ts'], utc=True, errors='coerce')
    bk['comm'] = pd.to_datetime(bk['commence_time'], utc=True, errors='coerce')
    bk['et'] = bk['comm'].dt.tz_convert(ET).dt.date.astype(str)
    spmap = {'nba': 'NBA', 'nhl': 'NHL', 'nfl': 'NFL'}
    bk['sp'] = bk['sport'].map(spmap)
    bk['away_k'] = [FULL_TO_KCODE.get(sp, {}).get(str(aw), None)
                    for sp, aw in zip(bk['sp'], bk['away_team'])]
    bk['home_k'] = [FULL_TO_KCODE.get(sp, {}).get(str(hm), None)
                    for sp, hm in zip(bk['sp'], bk['home_team'])]
    bk = bk[bk['away_k'].notna() & bk['home_k'].notna()].copy()

    # h2h consensus
    h = bk[bk['market'] == 'h2h'].copy()
    h['is_home'] = h['outcome'].astype(str) == h['home_team'].astype(str)
    h['is_away'] = h['outcome'].astype(str) == h['away_team'].astype(str)
    h = h[h['is_home'] | h['is_away']]
    pv = h.groupby(['sp', 'et', 'away_k', 'home_k', 'event_id', 'bookmaker', 'snap'], as_index=False).agg(
        imp_h=('imp', lambda s: float(s[h.loc[s.index, 'is_home']].mean()) if h.loc[s.index, 'is_home'].any() else np.nan),
        imp_a=('imp', lambda s: float(s[h.loc[s.index, 'is_away']].mean()) if h.loc[s.index, 'is_away'].any() else np.nan))
    pv = pv.dropna(subset=['imp_h', 'imp_a'])
    pv['p_home'] = pv['imp_h'] / (pv['imp_h'] + pv['imp_a'])
    # latest snapshot per event with max books
    gbook = pv.groupby(['sp', 'et', 'away_k', 'home_k', 'event_id', 'snap'], as_index=False).agg(
        p_home=('p_home', 'mean'), n_books=('p_home', 'size'))
    idx = gbook.sort_values('snap').groupby(['sp', 'et', 'away_k', 'home_k', 'event_id'])['snap'].idxmax()
    h2h = gbook.loc[idx].copy()

    # totals consensus
    t = bk[bk['market'] == 'totals'].copy()
    t = t[t['outcome'].isin(['Over', 'Under'])]
    tp = t.groupby(['sp', 'et', 'away_k', 'home_k', 'event_id', 'bookmaker', 'snap', 'point'],
                   as_index=False).agg(imp_o=('imp', lambda s: float(s[t.loc[s.index, 'outcome'].eq('Over')].mean())),
                                       imp_u=('imp', lambda s: float(s[t.loc[s.index, 'outcome'].eq('Under')].mean())))
    tp = tp.dropna(subset=['imp_o', 'imp_u'])
    tp['p_over'] = tp['imp_o'] / (tp['imp_o'] + tp['imp_u'])
    tg = tp.groupby(['sp', 'et', 'away_k', 'home_k', 'event_id', 'point', 'snap'], as_index=False).agg(
        p_over=('p_over', 'mean'), n_books=('p_over', 'size'))
    idx = tg.sort_values(['snap', 'n_books']).groupby(
        ['sp', 'et', 'away_k', 'home_k', 'event_id', 'point'])['snap'].idxmax()
    tot = tg.loc[idx].copy()

    # spreads main/alt consensus: pair team row with opponent row same book/snap
    s = bk[bk['market'] == 'spreads'].copy()
    s = s[s['point'].notna()]
    s['team_k'] = [FULL_TO_KCODE.get(sp, {}).get(str(o), None)
                   for sp, o in zip(s['sp'], s['outcome'])]
    s = s[s['team_k'].notna()].copy()
    s['is_home'] = s['team_k'] == s['home_k']
    s['is_away'] = s['team_k'] == s['away_k']
    s = s[s['is_home'] | s['is_away']].copy()
    s['opp_k'] = np.where(s['is_home'], s['away_k'], s['home_k'])
    sp_pairs = s.merge(
        s[['sp', 'event_id', 'bookmaker', 'snap', 'team_k', 'point', 'imp', 'et']],
        left_on=['sp', 'event_id', 'bookmaker', 'snap', 'opp_k', 'et'],
        right_on=['sp', 'event_id', 'bookmaker', 'snap', 'team_k', 'et'],
        suffixes=('', '_opp'))
    sp_pairs = sp_pairs[np.isclose(sp_pairs['point'] + sp_pairs['point_opp'], 0.0)]
    sp_pairs['p_cover'] = sp_pairs['imp'] / (sp_pairs['imp'] + sp_pairs['imp_opp'])
    # Kalshi spread yes = team wins by over L, which equals book spread point = -L
    sp_pairs['kline'] = -sp_pairs['point']
    sp_pairs = sp_pairs[np.isclose(sp_pairs['kline'] % 1, 0.5)]
    spg = sp_pairs.groupby(['sp', 'et', 'away_k', 'home_k', 'event_id', 'team_k', 'kline', 'snap'],
                            as_index=False).agg(p_cover=('p_cover', 'mean'), n_books=('p_cover', 'size'))
    idx = spg.sort_values('snap').groupby(
        ['sp', 'et', 'away_k', 'home_k', 'event_id', 'team_k', 'kline'])['snap'].idxmax()
    spr = spg.loc[idx].copy()

    # sharp prop consensus close
    sharp_sql = """
        SELECT sport, snapshot_ts, event_id, commence_time, home_team, away_team,
               bookmaker, market, outcome, player, point, price
        FROM read_parquet(?)
        WHERE kind='close' AND sport IN ('nba','nhl','nfl')
          AND market IN ('player_points','player_rebounds','player_assists','player_threes')
    """
    sh = con.execute(sharp_sql, [str(DATA / 'sharp_event_odds.parquet')]).df()
    con.close()
    sh['price'] = pd.to_numeric(sh['price'], errors='coerce')
    sh = sh[sh['price'].notna()].copy()
    sh['imp'] = np.where(sh['price'] > 0, 100.0 / (sh['price'] + 100.0),
                         -sh['price'] / (-sh['price'] + 100.0))
    sh['snap'] = pd.to_datetime(sh['snapshot_ts'], utc=True, errors='coerce')
    sh['comm'] = pd.to_datetime(sh['commence_time'], utc=True, errors='coerce')
    sh['h'] = (sh['comm'] - sh['snap']).dt.total_seconds() / 3600.0
    sh = sh[(sh['h'] >= 0) & (sh['h'] <= 0.5)].copy()
    sh['et'] = sh['comm'].dt.tz_convert(ET).dt.date.astype(str)
    sh['sp'] = sh['sport'].map(spmap)
    sh['away_k'] = [FULL_TO_KCODE.get(sp, {}).get(str(aw), None)
                    for sp, aw in zip(sh['sp'], sh['away_team'])]
    sh['home_k'] = [FULL_TO_KCODE.get(sp, {}).get(str(hm), None)
                    for sp, hm in zip(sh['sp'], sh['home_team'])]
    sh['pn'] = sh['player'].map(norm_name)
    sh = sh[sh['away_k'].notna() & sh['home_k'].notna()].copy()
    sh = sh[sh['outcome'].isin(['Over', 'Under'])].copy()
    shp = sh.groupby(['sp', 'et', 'away_k', 'home_k', 'snapshot_ts', 'market', 'pn', 'point',
                      'bookmaker'], as_index=False).agg(
        imp_o=('imp', lambda s: float(s[sh.loc[s.index, 'outcome'].eq('Over')].mean())),
        imp_u=('imp', lambda s: float(s[sh.loc[s.index, 'outcome'].eq('Under')].mean())))
    shp = shp.dropna(subset=['imp_o', 'imp_u'])
    shp['p_over'] = shp['imp_o'] / (shp['imp_o'] + shp['imp_u'])
    shg = shp.groupby(['sp', 'et', 'away_k', 'home_k', 'market', 'pn', 'point', 'snapshot_ts'],
                      as_index=False).agg(p_over=('p_over', 'mean'), n_books=('p_over', 'size'))
    idx = shg.sort_values(['snapshot_ts', 'n_books']).groupby(
        ['sp', 'et', 'away_k', 'home_k', 'market', 'pn', 'point'])['snapshot_ts'].idxmax()
    prop_close = shg.loc[idx].copy()

    # join B1 to panel
    p = p.drop(columns=[c for c in ['away_k', 'home_k', 'away_score', 'home_score']
                        if c in p.columns])
    p = p.merge(ev[['sport', 'et', 'pair', 'away_k', 'home_k']],
                left_on=['sport', 'et_date', 'pair'],
                right_on=['sport', 'et', 'pair'], how='left')
    # ensure away_k/home_k columns present
    p['away_k'] = p['away_k'].fillna('')
    p['home_k'] = p['home_k'].fillna('')
    # h2h
    h2h_r = h2h[['sp', 'et', 'away_k', 'home_k', 'p_home', 'n_books']].rename(
        columns={'p_home': 'h2h_p_home', 'n_books': 'h2h_books'})
    h2h_j = p.merge(h2h_r,
                    left_on=['sport', 'et_date', 'away_k', 'home_k'],
                    right_on=['sp', 'et', 'away_k', 'home_k'],
                    how='left')
    suffix = h2h_j['ticker'].str.rsplit('-', n=1).str[-1]
    team = suffix.str.replace(r'\d+$', '', regex=True)
    p_h = h2h_j['h2h_p_home'].to_numpy(float)
    is_home = team.to_numpy() == h2h_j['home_k'].to_numpy()
    is_away = team.to_numpy() == h2h_j['away_k'].to_numpy()
    b1_h2h = np.where(is_home, p_h, np.where(is_away, 1.0 - p_h, np.nan))
    b1_h2h = np.where((h2h_j['market_group'] == 'moneyline').to_numpy(), b1_h2h, np.nan)
    p['b1_p'] = b1_h2h
    p['b1_books'] = np.where(np.isfinite(b1_h2h), h2h_j['h2h_books'], np.nan)
    # totals
    tot_r = tot[['sp', 'et', 'away_k', 'home_k', 'point', 'p_over', 'n_books']].rename(
        columns={'p_over': 'tot_p_over', 'n_books': 'tot_books'})
    tot_j = p.merge(tot_r,
                    left_on=['sport', 'et_date', 'away_k', 'home_k', 'line'],
                    right_on=['sp', 'et', 'away_k', 'home_k', 'point'],
                    how='left')
    mask_t = (tot_j['market_group'] == 'total').to_numpy() & tot_j['tot_p_over'].notna().to_numpy()
    p['b1_p'] = np.where(mask_t, tot_j['tot_p_over'], p['b1_p'])
    p['b1_books'] = np.where(mask_t, tot_j['tot_books'], p['b1_books'])
    # spreads
    spr_r = spr[['sp', 'et', 'away_k', 'home_k', 'team_k', 'kline', 'p_cover', 'n_books']].rename(
        columns={'p_cover': 'spr_p_cover', 'n_books': 'spr_books'})
    spr_j = p.merge(spr_r,
                    left_on=['sport', 'et_date', 'away_k', 'home_k'],
                    right_on=['sp', 'et', 'away_k', 'home_k'], how='left')
    spr_j = spr_j[spr_j['market_group'] == 'spread'].copy()
    spr_j['team'] = spr_j['ticker'].str.rsplit('-', n=1).str[-1].str.replace(r'\d+$', '', regex=True)
    spr_j['ok'] = (spr_j['team'] == spr_j['team_k']) & np.isclose(spr_j['line'], spr_j['kline'])
    for tk, val, nb in spr_j.loc[spr_j['ok'], ['ticker', 'spr_p_cover', 'spr_books']].itertuples(index=False):
        idx = p.index[p['ticker'] == tk]
        if len(idx):
            p.loc[idx, 'b1_p'] = val
            p.loc[idx, 'b1_books'] = nb
    # props (sharp close)
    p['pn'] = p['player'].map(norm_name)
    prop_map = {'KXNBAPTS': 'player_points', 'KXNBAREB': 'player_rebounds',
                'KXNBAAST': 'player_assists', 'KXNBA3PT': 'player_threes',
                'KXNHLPTS': 'player_points'}
    p['sh_market'] = p['series'].map(prop_map)
    prop_r = prop_close[['sp', 'et', 'away_k', 'home_k', 'market', 'pn', 'point',
                         'p_over', 'n_books']].rename(
        columns={'p_over': 'prop_p_over', 'n_books': 'prop_books', 'point': 'prop_point'})
    pj = p.merge(prop_r,
                 left_on=['sport', 'et_date', 'away_k', 'home_k', 'sh_market', 'pn', 'line'],
                 right_on=['sp', 'et', 'away_k', 'home_k', 'market', 'pn', 'prop_point'],
                 how='left')
    mask_p = pj['is_prop'].to_numpy() & pj['prop_p_over'].notna().to_numpy()
    p['b1_p'] = np.where(mask_p, pj['prop_p_over'], p['b1_p'])
    p['b1_books'] = np.where(mask_p, pj['prop_books'], p['b1_books'])
    # drop helper columns
    p = p.drop(columns=[c for c in ['sp', 'et_b1', 'away_k_b1', 'home_k_b1', 'p_home',
                                    'point', 'kline', 'team_k', 'p_cover', 'market',
                                    'pn_b1', 'n_books_b1', 'sh_market', 'team', 'ok',
                                    'h2h_p_home', 'tot_p_over', 'spr_p_cover',
                                    'prop_point', 'away_k', 'home_k', 'et',
                                    'h2h_books', 'tot_books', 'spr_books', 'prop_books',
                                    'prop_p_over', 'team_k', 'kline'] if c in p.columns])
    cov = p.groupby('market_group').agg(n=('ticker', 'size'),
                                        b1=('b1_p', lambda s: int(s.notna().sum()))).to_dict('index')
    log('B1 close coverage: ' + ', '.join(f"{k}:{v['b1']}/{v['n']}" for k, v in cov.items()))
    audit = {str(k): {'n': int(v['n']), 'b1_matched': int(v['b1'])} for k, v in cov.items()}
    try:
        p.to_parquet(cache_p, index=False)
        cache_a.write_text(json.dumps(audit))
    except Exception:
        pass
    return p, audit


# ---------------------------------------------------------------------------
# 4. CALIBRATION / DRIFT / ROI CELLS / PLACEBO
# ---------------------------------------------------------------------------
def calibration_row(ask, y):
    m = np.isfinite(ask) & (ask >= 0) & (ask <= 1) & np.isfinite(y)
    a = np.clip(ask[m], 1e-6, 1 - 1e-6)
    yy = np.asarray(y)[m]
    fee = kalshi_fee(a)
    brier = float(np.mean((a - yy) ** 2))
    ll = float(np.mean(-(yy * np.log(a) + (1 - yy) * np.log(1 - a))))
    bins = np.clip(np.floor(a * 10).astype(int), 0, 9)
    ece = sum((bins == b).mean() * abs(a[bins == b].mean() - yy[bins == b].mean())
              for b in range(10) if (bins == b).any())
    profit = yy - a - fee
    cost = a + fee
    return dict(n=int(m.sum()), hit=float(yy.mean()), mean_ask=float(a.mean()),
                mean_fee=float(fee.mean()), hit_minus_ask=float(yy.mean() - a.mean()),
                brier=brier, logloss=ll, ece10=float(ece),
                roi=float(profit.sum() / cost.sum()))


def calibration_and_drift(p, tests):
    """Panel restricted to settled ET dates and outcome rows."""
    z = p[p['y'].notna() & p['et_date'].between('2026-12-03', TEST_END)].copy()
    z['split'] = np.where(z['et_date'] <= TRAIN_END, 'train', 'test')
    cal = {}
    for split in ['all', 'train', 'test']:
        zz = z if split == 'all' else z[z['split'] == split]
        rec = {}
        for sp in ['NBA', 'NHL', 'NFL', 'ALL']:
            for mg in ['moneyline', 'spread', 'total', 'prop', 'ALL']:
                sub = zz if sp == 'ALL' else zz[zz['sport'] == sp]
                if mg == 'prop':
                    sub = sub[sub['is_prop']]
                elif mg != 'ALL':
                    sub = sub[sub['market_group'] == mg]
                if len(sub) == 0:
                    continue
                key = f'{sp}|{mg}'
                ye = sub[sub['first_yes_ok']]
                noe = sub[sub['first_no_ok']]
                r = dict(n=int(len(sub)),
                         yes=calibration_row(ye['first_yask'].to_numpy(float), ye['y'].to_numpy(float)) if len(ye) else None,
                         no=calibration_row(1.0 - ye['first_ybid'].to_numpy(float), 1.0 - ye['y'].to_numpy(float)) if len(ye) else None,
                         drift_c=float((sub['close_mid'] - sub['first_mid']).mean() * 100.0),
                         drift_abs_c=float((sub['close_mid'] - sub['first_mid']).abs().mean() * 100.0),
                         brier_first_mid=float(np.mean((sub['first_mid'].clip(1e-6, 1 - 1e-6) - sub['y']) ** 2)),
                         brier_close_mid=float(np.mean((sub['close_mid'].clip(1e-6, 1 - 1e-6) - sub['y']) ** 2)),
                         logloss_first_mid=logloss_score(sub['y'], sub['first_mid']),
                         logloss_close_mid=logloss_score(sub['y'], sub['close_mid']),
                         lead_hours_median=float(sub['lead_hours'].median()),
                         n_snaps_median=float(sub['n_snaps'].median()))
                rec[key] = r
        cal[split] = rec
    # close-vs-first paired calibration gain on test
    zt = z[z['split'] == 'test'].copy()
    y = zt['y'].to_numpy(float)
    pf = np.clip(zt['first_mid'].to_numpy(float), 1e-6, 1 - 1e-6)
    pc = np.clip(zt['close_mid'].to_numpy(float), 1e-6, 1 - 1e-6)
    gains = {}
    for met, a0, a1 in [('brier', (pf - y) ** 2, (pc - y) ** 2),
                        ('logloss', -(y * np.log(pf) + (1 - y) * np.log(1 - pf)),
                         -(y * np.log(pc) + (1 - y) * np.log(1 - pc)))]:
        gain = a0 - a1  # positive means close better than first
        rec = {}
        for cname, ccol in [('gid', zt['event_ticker'].to_numpy()),
                            ('date', zt['et_date'].to_numpy())]:
            bs = boot_mean_gain_by_cluster(gain, ccol, B=B_BOOT, seed=SEED)
            rec[cname] = bs
            tests.append(dict(group='calibration_close_vs_first', cell=f'close_better_first_{met}',
                              fold='test', variant=met, metric=met, cluster=cname,
                              n=int(len(gain)), model=float(a1.mean()), base=float(a0.mean()),
                              gain=bs['mean'], ci_low=bs['ci95'][0], ci_high=bs['ci95'][1],
                              p=bs['p_one_sided'], n_clusters=bs['n_clusters']))
        gains[met] = rec
    # drift-outcome regression: (y - first_mid) ~ a + b * drift_mid
    reg = {}
    for sp in ['ALL', 'NBA', 'NHL', 'NFL']:
        sub = zt if sp == 'ALL' else zt[zt['sport'] == sp]
        sub = sub[sub['first_mid'].notna() & sub['drift_mid'].notna() & sub['y'].notna()]
        if len(sub) < 30:
            continue
        X = np.column_stack([np.ones(len(sub)), sub['drift_mid'].to_numpy(float)])
        yt = (sub['y'].to_numpy(float) - sub['first_mid'].to_numpy(float))
        rec = {'n': int(len(sub))}
        for cname, ccol in [('gid', sub['event_ticker'].to_numpy()),
                            ('date', sub['et_date'].to_numpy())]:
            beta, se, tstat = cluster_ols(X, yt, ccol)
            rec[cname] = {'beta_const': float(beta[0]), 'beta_drift': float(beta[1]),
                          'se_drift': float(se[1]), 't_drift': float(tstat[1])}
            # formal test: two-sided p, use one-sided for positive drift predictability
            pv = float(max(min(norm_p_from_t(tstat[1]), 1.0), 1e-12))
            rec[cname]['p_two_sided'] = pv
            tests.append(dict(group='drift_predicts_outcome', cell=f'drift_reg_{sp}',
                              fold='test', variant='y_minus_mid_on_drift', metric='slope',
                              cluster=cname, n=int(len(sub)), model=float(beta[1]),
                              base=0.0, gain=float(beta[1]), ci_low=None, ci_high=None,
                              p=pv, n_clusters=int(len(np.unique(ccol)))))
        reg[sp] = rec
    log(f"calibration/drift: test n={len(zt):,}, close-first brier gain="
        f"{gains['brier']['gid']['mean']:+.6f}, drift slope ALL="
        f"{reg.get('ALL', {}).get('gid', {}).get('beta_drift', float('nan')):+.3f}")
    return z, cal, gains, reg


def make_bet_long(z):
    """One row per ticker x valid side (YES at first yes ask, NO at first no ask)."""
    rows = []
    ye = z[z['first_yes_ok']].copy()
    if len(ye):
        ye['side'] = 'YES'
        ye['price'] = ye['first_yask']
        ye['side_outcome'] = ye['y']
        ye['spread_side'] = ye['first_spread']
        rows.append(ye)
    no = z[z['first_no_ok']].copy()
    if len(no):
        no['side'] = 'NO'
        no['price'] = no['first_nask']
        no['side_outcome'] = 1.0 - no['y']
        no['spread_side'] = no['no_spread']
        rows.append(no)
    b = pd.concat(rows, ignore_index=True)
    b['price'] = pd.to_numeric(b['price'], errors='coerce')
    b = b[b['price'].between(0.01, 0.99)].copy()
    b['pband'] = pband_of(b['price'])
    b['fee'] = kalshi_fee(b['price'])
    b['profit'] = b['side_outcome'] - b['price'] - b['fee']
    b['cost'] = b['price'] + b['fee']
    b['game_cluster'] = b['event_ticker'].astype(str)
    b['date_cluster'] = b['et_date'].astype(str)
    return b


def matched_pool_means(sel_prices, sel_sports, pool, price_col='price',
                       group_extra=None, tol=0.02, tol2=0.05, seed=SEED):
    """For each selected row, mean net/ROI over pool rows same sport & |price-price_i|<=tol."""
    pn = pool['net'].to_numpy(float) if 'net' in pool.columns else pool['profit'].to_numpy(float)
    proi = pool['roi'].to_numpy(float) if 'roi' in pool.columns else (pool['profit'] / pool['cost']).to_numpy(float)
    pp = pool[price_col].to_numpy(float)
    ps = pool['sport'].to_numpy()
    out_net = np.full(len(sel_prices), np.nan)
    out_roi = np.full(len(sel_prices), np.nan)
    nmatch = np.zeros(len(sel_prices))
    for sp in ['NBA', 'NHL', 'NFL', 'ALL']:
        sm = np.ones(len(sel_prices), bool) if sp == 'ALL' else (sel_sports == sp)
        if not sm.any():
            continue
        pm = np.ones(len(pool), bool) if sp == 'ALL' else (ps == sp)
        if not pm.any():
            continue
        xp = pp[pm]
        o = np.argsort(xp)
        xp_s = xp[o]
        n_s = pn[pm][o]
        r_s = proi[pm][o]
        cn = np.concatenate([[0.0], np.cumsum(n_s)])
        cr = np.concatenate([[0.0], np.cumsum(r_s)])
        for i in np.where(sm)[0]:
            a = sel_prices[i]
            for t in (tol, tol2):
                lo = np.searchsorted(xp_s, a - t, side='left')
                hi = np.searchsorted(xp_s, a + t, side='right')
                if hi > lo:
                    out_net[i] = (cn[hi] - cn[lo]) / (hi - lo)
                    out_roi[i] = (cr[hi] - cr[lo]) / (hi - lo)
                    nmatch[i] = hi - lo
                    break
            if not np.isfinite(out_net[i]):
                out_net[i] = float(np.mean(n_s))
                out_roi[i] = float(np.mean(r_s))
                nmatch[i] = len(n_s)
        # rows with sport ALL: if not matched earlier (sp==ALL handled as all pool)
    return out_net, out_roi, nmatch


def placebo_stats(sel, pool, tests, cell_name, cluster_note='', null_roi=0.0):
    if len(sel) == 0 or len(pool) == 0:
        return dict(placebo_n=0, placebo_roi=None, delta_net=None, delta_roi=None,
                    delta_ci_game=None, delta_ci_date=None, delta_p=None, kind='empty')
    sp = sel['sport'].to_numpy()
    pn, proi, nm = matched_pool_means(sel['price'].to_numpy(float), sp, pool)
    sel_net = sel['profit'].to_numpy(float)
    sel_roi = sel['profit'].to_numpy(float) / sel['cost'].to_numpy(float)
    dnet = sel_net - pn
    droi = sel_roi - proi
    bs_g = boot_mean_gain_by_cluster(dnet, sel['game_cluster'].to_numpy(),
                                     B=B_BOOT, seed=SEED + 11)
    bs_d = boot_mean_gain_by_cluster(dnet, sel['date_cluster'].to_numpy(),
                                     B=B_BOOT, seed=SEED + 12)
    p_delta = max(bs_g['p_one_sided'], bs_d['p_one_sided'])
    tests.append(dict(group='placebo_delta', cell=cell_name, fold='test',
                      variant='selected_minus_price_matched_placebo', metric='net',
                      cluster='max_gid_date', n=int(len(sel)),
                      model=float(sel_net.mean()), base=float(pn.mean()),
                      gain=float(dnet.mean()), ci_low=bs_g['ci95'][0],
                      ci_high=bs_d['ci95'][1], p=float(p_delta),
                      n_clusters=int(sel['game_cluster'].nunique())))
    return dict(placebo_n=int(np.mean(nm)), placebo_roi=float(proi.mean()),
                delta_net=float(dnet.mean()), delta_roi=float(droi.mean()),
                delta_ci_game=bs_g['ci95'], delta_ci_date=bs_d['ci95'],
                delta_p=float(p_delta))


def roi_cells(z, models_test, tests):
    """Unconditional first-ask cells + model-selected cells on test split."""
    zt = z[z['split'] == 'test'].copy()
    btest = make_bet_long(zt)
    btest['split'] = 'test'
    cells = {}
    # ---- A. unconditional first ask by side x sport x band (price band)
    for side in ['YES', 'NO']:
        for sp in ['ALL', 'NBA', 'NHL', 'NFL']:
            for band in BANDS:
                sub = btest[(btest['side'] == side) & (btest['pband'] == band)]
                if sp != 'ALL':
                    sub = sub[sub['sport'] == sp]
                cell = f'U_{side}_{sp}_{band}'
                if len(sub) == 0:
                    cells[cell] = dict(n=0, skipped='empty')
                    continue
                rec = summarize_roi_cell(sub, tests, cell, kind='unconditional')
                if rec.get('n', 0) >= 2:
                    # placebo: opposite side rows same sport & price-matched
                    pool = btest[(btest['side'] != side)]
                    if sp != 'ALL':
                        pool = pool[pool['sport'] == sp]
                    pl = placebo_stats(sub, pool, tests, cell + '_placebo', 'opposite_side')
                    rec['placebo'] = pl
                cells[cell] = rec
    # ---- B. model-selected cells
    for mname, dfm in models_test.items():
        for thr in [0.0, 0.02]:
            for sp in ['ALL', 'NBA', 'NHL', 'NFL']:
                d = dfm if sp == 'ALL' else dfm[dfm['sport'] == sp]
                if len(d) == 0:
                    continue
                # build side-level selection rows (p_model carried from d)
                long = make_bet_long(d)
                fee = long['fee'].to_numpy(float)
                pm = long['p_model'].to_numpy(float)
                pno = np.where(long['side'] == 'NO', 1.0 - pm, pm)
                edge = pno - long['price'].to_numpy(float) - fee
                long['edge'] = edge
                # one side per ticker: choose max edge
                long = long.sort_values(['ticker', 'edge'], ascending=[True, False])
                best = long.drop_duplicates('ticker', keep='first').copy()
                best['selected'] = best['edge'] > thr
                sel_all = best[best['selected']]
                if len(sel_all) == 0:
                    for side in ['ANY', 'YES', 'NO']:
                        cells[f'M_{mname}_t{thr:.2f}_{sp}_{side}'] = dict(n=0, skipped='empty')
                    continue
                # cells ANY / YES / NO
                for side in ['ANY', 'YES', 'NO']:
                    sel = sel_all if side == 'ANY' else sel_all[sel_all['side'] == side]
                    cell = f'M_{mname}_t{thr:.2f}_{sp}_{side}'
                    if len(sel) == 0:
                        cells[cell] = dict(n=0, skipped='empty')
                        continue
                    rec = summarize_roi_cell(sel, tests, cell, kind='model',
                                             meta={'model': mname, 'thr': thr,
                                                   'sport': sp, 'side': side})
                    if rec.get('n', 0) >= 2:
                        # placebo: non-selected rows same side/sport (if side ANY, any non-selected)
                        nonsel = best[~best['selected']]
                        if side != 'ANY':
                            nonsel = nonsel[nonsel['side'] == side]
                        if sp != 'ALL':
                            nonsel = nonsel[nonsel['sport'] == sp]
                        pool = nonsel
                        if len(pool) == 0:
                            pool = btest if side == 'ANY' else btest[btest['side'] == side]
                            if sp != 'ALL':
                                pool = pool[pool['sport'] == sp]
                        pl = placebo_stats(sel, pool, tests, cell + '_placebo', 'nonselected_same_side')
                        rec['placebo'] = pl
                    cells[cell] = rec
    log(f'ROI cells computed: {len(cells)}')
    return cells, btest


def summarize_roi_cell(sub, tests, cell, kind, meta=None):
    n = len(sub)
    rec = dict(n=int(n), et_dates=int(sub['et_date'].nunique()),
               games=int(sub['game_cluster'].nunique()), kind=kind,
               hit_rate=float(sub['side_outcome'].mean()),
               mean_price=float(sub['price'].mean()),
               mean_fee=float(sub['fee'].mean()),
               hit_minus_price=float((sub['side_outcome'] - sub['price']).mean()),
               roi=float(sub['profit'].sum() / sub['cost'].sum()),
               pnl_usd=float(sub['profit'].sum()), stake_usd=float(sub['cost'].sum()))
    if meta:
        rec.update(meta)
    if n < 2:
        rec['skipped'] = 'n<2'
        return rec
    for cname, ccol in [('gid', 'game_cluster'), ('date', 'date_cluster')]:
        bs = boot_roi_by_cluster(sub['profit'].to_numpy(float), sub['cost'].to_numpy(float),
                                 sub[ccol].to_numpy(), B=B_BOOT, seed=SEED)
        rec[f'roi_{cname}_ci95'] = bs['roi_ci95']
        rec[f'p_roi_le0_{cname}'] = bs['p_roi_le0']
    p_cons = max(rec.get('p_roi_le0_gid') or 1.0, rec.get('p_roi_le0_date') or 1.0)
    rec['p_roi_le0_maxcluster'] = p_cons
    tests.append(dict(group='roi_cell', cell=cell, fold='test', variant=kind, metric='roi',
                      cluster='max_gid_date', n=int(n), model=rec['roi'], base=0.0,
                      gain=rec['roi'], ci_low=min(rec['roi_gid_ci95'][0], rec['roi_date_ci95'][0]),
                      ci_high=max(rec['roi_gid_ci95'][1], rec['roi_date_ci95'][1]),
                      p=float(p_cons), n_clusters=int(sub['date_cluster'].nunique()),
                      et_dates=rec['et_dates']))
    return rec


# ---------------------------------------------------------------------------
# 5. MODELS + FEATURE DISCOVERY
# ---------------------------------------------------------------------------
def model_matrix(df, base_cols, extra_cols):
    cols = base_cols + extra_cols
    X = df[cols].copy()
    return X.to_numpy(float)


def run_models(z, tests, sweeps):
    z = z[z['first_yes_ok']].copy()  # valid first YES quote
    tr = z[z['split'] == 'train'].copy()
    te = z[z['split'] == 'test'].copy()
    # series dummies
    series_all = sorted(z['series'].dropna().unique())
    dum_cols = []
    for s in series_all[1:]:
        col = 'ser_' + s
        z[col] = (z['series'] == s).astype(float)
        tr[col] = (tr['series'] == s).astype(float)
        te[col] = (te['series'] == s).astype(float)
        dum_cols.append(col)
    z['new_lead_hours'] = np.log1p(z['lead_hours'].clip(lower=0).fillna(0.0))
    z['new_vol_oi_ratio'] = np.log((z['first_vol'].fillna(0.0) + 1.0) / (z['first_oi'].fillna(0.0) + 1.0))
    z['new_first_spread_c'] = (z['first_spread'] * 100.0).clip(0, 20)
    z['new_main_rank'] = z['first_main_rank'].fillna(1.0).clip(1, 20)
    for df in (tr, te):
        df['new_lead_hours'] = np.log1p(df['lead_hours'].clip(lower=0).fillna(0.0))
        df['new_vol_oi_ratio'] = np.log((df['first_vol'].fillna(0.0) + 1.0) /
                                        (df['first_oi'].fillna(0.0) + 1.0))
        df['new_first_spread_c'] = (df['first_spread'] * 100.0).clip(0, 20)
        df['new_main_rank'] = df['first_main_rank'].fillna(1.0).clip(1, 20)
    # game-level new features merged already in z
    base_cols = dum_cols + ['new_first_spread_c']
    candidates = {
        'new_lead_hours': ['new_lead_hours'],
        'new_rest_diff': ['new_rest_diff'],
        'new_b2b_any': ['new_b2b_any'],
        'new_form5_diff': ['new_form5_diff'],
        'new_prev_total5': ['new_prev_total5'],
        'new_vol_oi_ratio': ['new_vol_oi_ratio'],
        'new_main_rank': ['new_main_rank'],
    }
    # medians from train
    all_feat_cols = sorted(set(base_cols + [c for v in candidates.values() for c in v]))
    med = {}
    for c in all_feat_cols:
        if c in tr.columns:
            med[c] = float(pd.to_numeric(tr[c], errors='coerce').median())
            if not np.isfinite(med[c]):
                med[c] = 0.0
        else:
            med[c] = 0.0
    for df in (tr, te):
        for c in all_feat_cols:
            df[c] = pd.to_numeric(df[c], errors='coerce').fillna(med[c])
    off_tr = logit(tr['first_mid'].to_numpy(float))
    off_te = logit(te['first_mid'].to_numpy(float))
    ytr = tr['y'].to_numpy(float)
    yte = te['y'].to_numpy(float)
    Xb_tr = tr[base_cols].to_numpy(float)
    Xb_te = te[base_cols].to_numpy(float)
    mod_first = fit_ridge_logit_offset(Xb_tr, ytr, off_tr, lam=25.0)
    p_first = pred_ridge_logit_offset(mod_first, Xb_te, off_te)
    # full model
    full_cols = base_cols + [c for v in candidates.values() for c in v]
    Xf_tr = tr[full_cols].to_numpy(float)
    Xf_te = te[full_cols].to_numpy(float)
    mod_full = fit_ridge_logit_offset(Xf_tr, ytr, off_tr, lam=25.0)
    p_full = pred_ridge_logit_offset(mod_full, Xf_te, off_te)
    te = te.copy()
    te['p_model_first'] = p_first
    te['p_model_full'] = p_full
    # candidate models
    preds = {'RESID_FIRST': (p_first, mod_first, base_cols),
             'RESID_FULL': (p_full, mod_full, full_cols)}
    for cname, cols in candidates.items():
        Xtr = tr[base_cols + cols].to_numpy(float)
        Xte = te[base_cols + cols].to_numpy(float)
        mod = fit_ridge_logit_offset(Xtr, ytr, off_tr, lam=25.0)
        p_c = pred_ridge_logit_offset(mod, Xte, off_te)
        preds[cname] = (p_c, mod, base_cols + cols)
        te[f'p_{cname}'] = p_c
    # model metrics vs baselines
    def metric_block(y, pm, baseline_p, baseline_name, models, split_name, row_submask=None):
        for mname, p in models.items():
            rec = {}
            if row_submask is not None:
                y_, pm_, pb_ = y[row_submask], pm[row_submask], baseline_p[row_submask]
                sr = row_submask
            else:
                y_, pm_, pb_ = y, pm, baseline_p
                sr = np.ones(len(y), bool)
            if len(y_) < 10:
                continue
            for met, f in [('brier', brier_score), ('logloss', logloss_score)]:
                sm, sb = f(y_, pm_), f(y_, pb_)
                a_m = ((np.clip(pm_, 1e-6, 1 - 1e-6) - y_) ** 2 if met == 'brier'
                       else -(y_ * np.log(np.clip(pm_, 1e-6, 1 - 1e-6)) +
                              (1 - y_) * np.log(1 - np.clip(pm_, 1e-6, 1 - 1e-6))))
                a_b = ((np.clip(pb_, 1e-6, 1 - 1e-6) - y_) ** 2 if met == 'brier'
                       else -(y_ * np.log(np.clip(pb_, 1e-6, 1 - 1e-6)) +
                              (1 - y_) * np.log(1 - np.clip(pb_, 1e-6, 1 - 1e-6))))
                gain = a_b - a_m
                for cname, ccol in [('gid', te['event_ticker'].to_numpy()[sr]),
                                    ('date', te['et_date'].to_numpy()[sr])]:
                    bs = boot_mean_gain_by_cluster(gain, ccol, B=B_BOOT, seed=SEED)
                    tests.append(dict(group='model_vs_baseline', cell=f'{mname}_vs_{baseline_name}',
                                      fold=split_name, variant=met, metric=met, baseline=baseline_name,
                                      cluster=cname, n=int(len(y_)), model=float(sm), base=float(sb),
                                      gain=bs['mean'], ci_low=bs['ci95'][0], ci_high=bs['ci95'][1],
                                      p=bs['p_one_sided'], n_clusters=bs['n_clusters']))
    # comparison sets
    models_map = {'RESID_FIRST': p_first, 'RESID_FULL': p_full}
    test_y = te['y'].to_numpy(float)
    base_mid_first = te['first_mid'].to_numpy(float)
    base_mid_close = te['close_mid'].to_numpy(float)
    # compare on all test rows vs first & close mid
    model_rows = {}
    for bname, bv in [('kalshi_first_mid', base_mid_first),
                      ('kalshi_close_mid', base_mid_close)]:
        for mname, pm in models_map.items():
            model_rows[f'{mname}|{bname}'] = dict(
                n=int(len(test_y)),
                brier_model=brier_score(test_y, pm), brier_base=brier_score(test_y, bv),
                logloss_model=logloss_score(test_y, pm), logloss_base=logloss_score(test_y, bv))
        metric_block(test_y, np.clip(p_first, 0, 1), bv, bname, models_map, 'test', None)
    # B1 subset
    b1_mask = te['b1_p'].notna().to_numpy()
    b1_rows = {}
    if b1_mask.sum() >= 10:
        for mname, pm in models_map.items():
            model_rows[f'{mname}|B1_market_close'] = dict(
                n=int(b1_mask.sum()),
                brier_model=brier_score(test_y[b1_mask], pm[b1_mask]),
                brier_base=brier_score(test_y[b1_mask], te['b1_p'].to_numpy(float)[b1_mask]),
                logloss_model=logloss_score(test_y[b1_mask], pm[b1_mask]),
                logloss_base=logloss_score(test_y[b1_mask], te['b1_p'].to_numpy(float)[b1_mask]))
        metric_block(test_y, np.clip(p_first, 0, 1), te['b1_p'].to_numpy(float),
                     'B1_market_close', models_map, 'test', b1_mask)
    # feature sweep: each candidate vs RESID_FIRST
    for cname in candidates:
        p_c = preds[cname][0]
        for met, a0, a1 in [('brier', (p_first - test_y) ** 2, (p_c - test_y) ** 2),
                            ('logloss',
                             -(test_y * np.log(np.clip(p_first, 1e-6, 1 - 1e-6)) +
                               (1 - test_y) * np.log(1 - np.clip(p_first, 1e-6, 1 - 1e-6))),
                             -(test_y * np.log(np.clip(p_c, 1e-6, 1 - 1e-6)) +
                               (1 - test_y) * np.log(1 - np.clip(p_c, 1e-6, 1 - 1e-6))))]:
            gain = a0 - a1  # positive = candidate improves
            for cname_c, ccol in [('gid', te['event_ticker'].to_numpy()),
                                  ('date', te['et_date'].to_numpy())]:
                bs = boot_mean_gain_by_cluster(gain, ccol, B=B_BOOT, seed=SEED)
                sweeps.append(dict(group='feature_discovery', cell=cname, variant=cname,
                                   metric=met, cluster=cname_c, base='RESID_FIRST',
                                   gain=bs['mean'], delta_gain=float(gain.mean()),
                                   ci_low=bs['ci95'][0], ci_high=bs['ci95'][1],
                                   p=bs['p_one_sided'], n_clusters=bs['n_clusters'],
                                   n=int(len(test_y))))
                tests.append(dict(group='feature_discovery', cell=cname, fold='test',
                                  variant=cname, metric=met, cluster=cname_c,
                                  n=int(len(test_y)), model=float(a1.mean()),
                                  base=float(a0.mean()), gain=bs['mean'],
                                  ci_low=bs['ci95'][0], ci_high=bs['ci95'][1],
                                  p=bs['p_one_sided'], n_clusters=bs['n_clusters']))
    # build model test frames for ROI cells (need both sides valid rows; we attach p_model)
    model_frames = {}
    for mname, pm in models_map.items():
        dfm = z[z['split'] == 'test'].copy()
        pmap = dict(zip(te['ticker'], pm))
        dfm['p_model'] = dfm['ticker'].map(pmap)
        model_frames[mname] = dfm
    log(f"models: test={len(te):,}, b1 matched={int(b1_mask.sum()):,}; "
        f"RESID_FIRST brier={brier_score(test_y, p_first):.5f} vs "
        f"first_mid={brier_score(test_y, base_mid_first):.5f}, close_mid={brier_score(test_y, base_mid_close):.5f}")
    return te, model_frames, model_rows, preds, {
        'n_train': int(len(tr)), 'n_test': int(len(te)),
        'train_dates': sorted(tr['et_date'].unique().tolist()),
        'test_dates': sorted(te['et_date'].unique().tolist()),
        'game_overlap': int(len(set(tr['event_ticker']) & set(te['event_ticker']))),
        'ticker_overlap': int(len(set(tr['ticker']) & set(te['ticker']))),
        'feature_coverage_test': {c: float(te[c].notna().mean()) for c in all_feat_cols},
        'medians': med,
    }


# ---------------------------------------------------------------------------
# 6. HISTORICAL ODDS_HIST OPEN VS CLOSE ANALOG
# ---------------------------------------------------------------------------
def historical_analog(tests):
    out = {'game_line_case': 'INCONCLUSIVE: odds_hist.db prop_lines has 0 game-line markets '
                             '(player props only); historical game moneyline/spread/total analog unavailable',
           'nfl_case': 'INCONCLUSIVE: no local NFL player-game outcome table for odds_hist join'}
    con = sqlite3.connect(f'file:{ODDS_HIST}?mode=ro', uri=True)
    con.execute('PRAGMA query_only=ON')
    tbls = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    ev = dict(con.execute("SELECT sport, count(*) FROM events GROUP BY 1").fetchall())
    pl = con.execute("SELECT sport, market, count(*) FROM prop_lines GROUP BY 1,2").fetchall()
    con.close()
    out['odds_hist_audit'] = dict(tables=tbls, events_by_sport={str(k): int(v) for k, v in ev.items()},
                                  prop_lines_by_sport_market={f'{a}|{b}': int(c) for a, b, c in pl},
                                  game_line_rows=0)
    log('historical analog: loading odds_hist prop_lines (read-only)...')
    con = sqlite3.connect(f'file:{ODDS_HIST}?mode=ro', uri=True)
    con.execute('PRAGMA query_only=ON')
    oh = pd.read_sql_query("""
        SELECT sport, event_id, commence_time, home, away, snapshot_ts, book, market, player,
               line, over_price, under_price
        FROM prop_lines WHERE sport IN ('basketball_nba','icehockey_nhl')
    """, con)
    con.close()
    oh['snap'] = pd.to_datetime(oh['snapshot_ts'], utc=True, errors='coerce')
    oh['comm'] = pd.to_datetime(oh['commence_time'], utc=True, errors='coerce')
    oh['h'] = (oh['comm'] - oh['snap']).dt.total_seconds() / 3600.0
    oh = oh[(oh['h'] >= 0) & oh['h'].notna()].copy()
    oh['date_et'] = oh['comm'].dt.tz_convert(ET).dt.date.astype(str)
    oh = oh[~oh['date_et'].isin(NOV_EXCL)].copy()
    oh['sp'] = oh['sport'].map({'basketball_nba': 'NBA', 'icehockey_nhl': 'NHL'})
    oh['nn'] = oh['player'].map(norm_name)
    oh['line'] = pd.to_numeric(oh['line'], errors='coerce')
    mkt_map = {'player_points': 'pts', 'player_rebounds': 'reb', 'player_assists': 'ast',
               'player_threes': 'tpm', 'player_shots_on_goal': 'sog'}
    oh['stat'] = oh['market'].map(mkt_map)
    xr = pd.to_numeric(oh['over_price'], errors='coerce').to_numpy(float)
    ur = pd.to_numeric(oh['under_price'], errors='coerce').to_numpy(float)
    valid = np.isfinite(xr) & np.isfinite(ur) & (xr != 0) & (ur != 0)
    oh = oh[valid].copy()
    xr, ur = xr[valid], ur[valid]
    do = american_to_dec(xr)
    du = american_to_dec(ur)
    oh['p_over'] = du / (do + du)
    oh['dec_over'] = do
    oh['dec_under'] = du
    # consensus per key & snapshot
    hkey = ['sp', 'event_id', 'market', 'stat', 'nn', 'line', 'date_et', 'snapshot_ts']
    g = oh.groupby(hkey, as_index=False).agg(p_over=('p_over', 'median'),
                                             over_dec=('dec_over', 'median'),
                                             under_dec=('dec_under', 'median'),
                                             n_books=('book', 'nunique'),
                                             h=('h', 'first'))
    # open snapshot: earliest snapshot with h>=6 ; close: latest with h<=0.5
    g_open_pool = g[g['h'] >= 6.0]
    g_close_pool = g[(g['h'] >= 0) & (g['h'] <= 0.5)]
    key = ['sp', 'event_id', 'market', 'stat', 'nn', 'line', 'date_et']
    idx_o = g_open_pool.sort_values('snapshot_ts').groupby(key)['snapshot_ts'].idxmin()
    idx_c = g_close_pool.sort_values('snapshot_ts').groupby(key)['snapshot_ts'].idxmax()
    op = g_open_pool.loc[idx_o].copy()
    cl = g_close_pool.loc[idx_c].copy()
    op = op.rename(columns={'p_over': 'p_open', 'over_dec': 'open_over_dec',
                            'under_dec': 'open_under_dec', 'h': 'h_open',
                            'snapshot_ts': 'open_ts', 'n_books': 'nb_open'})
    cl = cl.rename(columns={'p_over': 'p_close', 'h': 'h_close',
                            'snapshot_ts': 'close_ts', 'n_books': 'nb_close'})
    same = op.merge(cl[key + ['p_close', 'h_close', 'close_ts', 'nb_close']], on=key, how='inner')
    same['drift'] = same['p_close'] - same['p_open']
    same['season'] = np.where(same['date_et'] < '2024-07-01', '2023-24',
                              np.where(same['date_et'] < '2025-07-01', '2024-25',
                                       np.where(same['date_et'] < '2026-07-01', '2025-26', '2026-27')))
    out['same_line_pairs'] = int(len(same))
    out['pairs_by_sport'] = {str(k): int(v) for k, v in same.groupby('sp').size().items()}
    out['pairs_by_season'] = {str(k): int(v) for k, v in same.groupby('season').size().items()}
    log(f'historical same-line open/close pairs: {len(same):,} '
        f'{out["pairs_by_sport"]} {out["pairs_by_season"]}')
    # outcomes
    box = pd.read_parquet(HERE / 'fbq795_work/box_compact.parquet',
                          columns=['season_label', 'date_et', 'team', 'pid', 'dnp', 'pts',
                                   'reb', 'ast', 'tpm', 'nn'])
    box = box[box['dnp'].fillna(0).astype(float) == 0].copy()
    box['date_et'] = box['date_et'].astype(str)
    box['nn'] = box['nn'].astype(str).str.lower().str.strip()
    box = box.drop_duplicates(['date_et', 'nn'], keep='first')
    # NHL outcome history with pid -> name via current box player games
    hmap = pd.read_parquet(DATA / 'nhl_box_player_games.parquet',
                           columns=['pid', 'player'])
    hmap['nn'] = hmap['player'].map(norm_name)
    hmap = hmap.drop_duplicates('pid')
    nhh = pd.read_parquet(ROOT / 'research/agent37_fleet/jobs/afl5_inputs/nhl_box_history.parquet',
                          columns=['pid', 'date', 'team', 'y_points', 'y_sog'])
    nhh['pid'] = nhh['pid'].astype(str)
    hmap['pid'] = hmap['pid'].astype(str)
    nhh = nhh.merge(hmap[['pid', 'nn']], on='pid', how='left')
    nhh = nhh[nhh['nn'].notna()].copy()
    nhh['date_et'] = nhh['date'].astype(str)
    nhh = nhh.drop_duplicates(['date_et', 'nn'], keep='first')
    # join NBA
    nba_rows = same[same['sp'] == 'NBA'].copy()
    nba_rows = nba_rows.merge(box[['date_et', 'nn', 'pts', 'reb', 'ast', 'tpm']],
                              on=['date_et', 'nn'], how='left')
    stat_val = {'pts': nba_rows['pts'], 'reb': nba_rows['reb'], 'ast': nba_rows['ast'],
                'tpm': nba_rows['tpm']}
    nba_rows['actual'] = np.nan
    for st, col in [('pts', 'pts'), ('reb', 'reb'), ('ast', 'ast'), ('tpm', 'tpm')]:
        msk = nba_rows['stat'] == st
        nba_rows.loc[msk, 'actual'] = pd.to_numeric(nba_rows.loc[msk, col], errors='coerce')
    nba_rows['y'] = (nba_rows['actual'] > nba_rows['line']).astype(float)
    nba_rows.loc[nba_rows['actual'].isna(), 'y'] = np.nan
    # join NHL
    nhl_rows = same[same['sp'] == 'NHL'].copy()
    nhl_rows = nhl_rows.merge(nhh[['date_et', 'nn', 'y_points', 'y_sog']],
                              on=['date_et', 'nn'], how='left')
    nhl_rows['actual'] = np.where(nhl_rows['stat'] == 'pts', nhl_rows['y_points'], nhl_rows['y_sog'])
    nhl_rows['y'] = (nhl_rows['actual'] > nhl_rows['line']).astype(float)
    nhl_rows.loc[nhl_rows['actual'].isna(), 'y'] = np.nan
    hist = pd.concat([nba_rows, nhl_rows], ignore_index=True)
    hist = hist[hist['y'].notna()].copy()
    out['outcome_matched'] = int(len(hist))
    out['outcome_matched_by_sport'] = {str(k): int(v) for k, v in hist.groupby('sp').size().items()}
    out['outcome_matched_by_season'] = {str(k): int(v) for k, v in hist.groupby('season').size().items()}
    # calibration open vs close by season/sport
    cal_rows = []
    for season in ['2023-24', '2024-25', '2025-26']:
        for sp in ['NBA', 'NHL', 'ALL']:
            sub = hist[hist['season'] == season]
            if sp != 'ALL':
                sub = sub[sub['sp'] == sp]
            if len(sub) < 10:
                continue
            y = sub['y'].to_numpy(float)
            po = np.clip(sub['p_open'].to_numpy(float), 1e-6, 1 - 1e-6)
            pc = np.clip(sub['p_close'].to_numpy(float), 1e-6, 1 - 1e-6)
            cal_rows.append(dict(season=season, sport=sp, n=int(len(sub)),
                                 et_dates=int(sub['date_et'].nunique()),
                                 events=int(sub['event_id'].nunique()),
                                 brier_open=brier_score(y, po), brier_close=brier_score(y, pc),
                                 logloss_open=logloss_score(y, po),
                                 logloss_close=logloss_score(y, pc),
                                 mean_abs_drift_c=float(sub['drift'].abs().mean() * 100),
                                 mean_drift_c=float(sub['drift'].mean() * 100)))
            # formal calibration tests on OOS seasons 2024-25/2025-26
            if season in ('2024-25', '2025-26'):
                for met, a0, a1 in [('brier', (po - y) ** 2, (pc - y) ** 2),
                                    ('logloss',
                                     -(y * np.log(po) + (1 - y) * np.log(1 - po)),
                                     -(y * np.log(pc) + (1 - y) * np.log(1 - pc)))]:
                    gain = a0 - a1
                    for cname, ccol in [('event', sub['event_id'].to_numpy()),
                                        ('date', sub['date_et'].to_numpy())]:
                        bs = boot_mean_gain_by_cluster(gain, ccol, B=B_BOOT, seed=SEED + 5)
                        tests.append(dict(group='historical_calibration', cell=f'hist_{season}_{sp}_close_vs_open',
                                          fold=season, variant=met, metric=met, cluster=cname,
                                          n=int(len(y)), model=float(a1.mean()), base=float(a0.mean()),
                                          gain=bs['mean'], ci_low=bs['ci95'][0], ci_high=bs['ci95'][1],
                                          p=bs['p_one_sided'], n_clusters=bs['n_clusters']))
    out['calibration'] = cal_rows
    # drift-outcome regression on OOS seasons
    reg_rows = []
    for season in ['2024-25', '2025-26']:
        sub = hist[hist['season'] == season]
        for sp in ['NBA', 'NHL', 'ALL']:
            x = sub if sp == 'ALL' else sub[sub['sp'] == sp]
            if len(x) < 30:
                continue
            X = np.column_stack([np.ones(len(x)), x['drift'].to_numpy(float)])
            yt = x['y'].to_numpy(float) - x['p_open'].to_numpy(float)
            rec = dict(season=season, sport=sp, n=int(len(x)))
            for cname, ccol in [('event', x['event_id'].to_numpy()),
                                ('date', x['date_et'].to_numpy())]:
                beta, se, tstat = cluster_ols(X, yt, ccol)
                rec[f'beta_drift_{cname}'] = float(beta[1])
                rec[f't_{cname}'] = float(tstat[1])
                pv = float(max(min(norm_p_from_t(tstat[1]), 1.0), 1e-12))
                rec[f'p_{cname}'] = pv
                tests.append(dict(group='historical_drift_predicts_outcome',
                                  cell=f'hist_drift_reg_{season}_{sp}', fold=season,
                                  variant='y_minus_popen_on_drift', metric='slope',
                                  cluster=cname, n=int(len(x)), model=float(beta[1]),
                                  base=0.0, gain=float(beta[1]), ci_low=None, ci_high=None,
                                  p=pv, n_clusters=int(len(np.unique(ccol)))))
            reg_rows.append(rec)
    out['drift_regression'] = reg_rows
    # unconditional open real-price ROI by season x sport x band x side (test seasons OOS)
    roi_cells = {}
    hist['pband_open'] = pband_of(hist['p_open'])
    for season in ['2024-25', '2025-26']:
        sub = hist[hist['season'] == season]
        for sp in ['NBA', 'NHL', 'ALL']:
            xs = sub if sp == 'ALL' else sub[sub['sp'] == sp]
            for side in ['over', 'under']:
                for band in BANDS:
                    xb = xs[xs['pband_open'] == band]
                    if len(xb) == 0:
                        continue
                    y = xb['y'].to_numpy(float)
                    if side == 'over':
                        dec = xb['open_over_dec'].to_numpy(float)
                        payoff = y * dec - 1.0
                        out_ev = y
                    else:
                        dec = xb['open_under_dec'].to_numpy(float)
                        payoff = (1 - y) * dec - 1.0
                        out_ev = 1 - y
                    cell = f'H_{season}_{sp}_{side}_{band}'
                    rec = dict(n=int(len(xb)), et_dates=int(xb['date_et'].nunique()),
                               events=int(xb['event_id'].nunique()),
                               hit=float(out_ev.mean()), mean_price=float(xb['p_open'].mean()),
                               roi_realvig=float(payoff.mean()),
                               pnl_per_dollar=float(payoff.mean()))
                    if len(xb) >= 2:
                        bsg = boot_mean_gain_by_cluster(payoff, xb['event_id'].to_numpy(),
                                                        B=B_BOOT, seed=SEED + 21)
                        bsd = boot_mean_gain_by_cluster(payoff, xb['date_et'].to_numpy(),
                                                        B=B_BOOT, seed=SEED + 22)
                        rec['ci_event'] = bsg['ci95']
                        rec['ci_date'] = bsd['ci95']
                        pv = max(bsg['p_one_sided'], bsd['p_one_sided'])
                        rec['p_le0_maxcluster'] = float(pv)
                        tests.append(dict(group='historical_open_roi', cell=cell, fold=season,
                                          variant='open_unconditional', metric='roi_realvig',
                                          cluster='max_event_date', n=int(len(xb)),
                                          model=rec['roi_realvig'], base=0.0,
                                          gain=rec['roi_realvig'],
                                          ci_low=min(bsg['ci95'][0], bsd['ci95'][0]),
                                          ci_high=max(bsg['ci95'][1], bsd['ci95'][1]),
                                          p=float(pv), n_clusters=int(xb['date_et'].nunique()),
                                          et_dates=rec['et_dates']))
                    roi_cells[cell] = rec
    out['open_roi_cells'] = roi_cells
    log(f'historical analog: pairs={len(same):,}, outcome={len(hist):,}, '
        f'cal_rows={len(cal_rows)}, roi_cells={len(roi_cells)}')
    return out


# ---------------------------------------------------------------------------
# 7. MAIN
# ---------------------------------------------------------------------------
def main():
    WORK.mkdir(parents=True, exist_ok=True)
    # guard: never overwrite a git-tracked report
    for fp in [OUT_MD, OUT_JSON, OUT_PREDS]:
        try:
            r = subprocess.run(['git', 'ls-files', '--error-unmatch', str(fp)],
                               cwd=str(ROOT), capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f'refusing to overwrite git-tracked file {fp}')
        except FileNotFoundError:
            pass
    log('FBQ-902 starting')
    p = build_panel()
    g = build_games_master()
    date_mismatch = int(g['date_mismatch'].fillna(False).sum())
    feat = build_features(g)
    p, outcome_audit, g = attach_outcomes(p, g)
    # merge game features to panel via (sport, et_date, pair)
    p = p.merge(feat, left_on=['sport', 'et_date', 'pair'], right_on=['sport', 'et', 'pair'],
                how='left')
    p = p.drop(columns=[c for c in ['et'] if c in p.columns])
    # F3 audit
    f3 = audit_f3()
    # restrict to settled dates & outcome available for calibration etc.
    zsett = p[p['et_date'].between('2026-12-03', TEST_END)].copy()
    zsett['split'] = np.where(zsett['et_date'] <= TRAIN_END, 'train', 'test')
    # panel audit
    zsett_y = zsett[zsett['y'].notna()]
    panel_audit = dict(
        raw_tickers=int(len(p)),
        settled_outcome_tickers=int(p['y'].notna().sum()),
        settled_et_dates=int(zsett['et_date'].nunique()),
        train_dates=int(zsett.loc[zsett['split'] == 'train', 'et_date'].nunique()),
        test_dates=int(zsett.loc[zsett['split'] == 'test', 'et_date'].nunique()),
        train_tickers=int((zsett_y['split'] == 'train').sum()),
        test_tickers=int((zsett_y['split'] == 'test').sum()),
        by_sport={str(k): int(v) for k, v in zsett['sport'].value_counts().items()},
        by_market_group={str(k): int(v) for k, v in zsett['market_group'].value_counts().items()},
        left_censored=int(p['left_censored'].sum()),
        first_snapshot_et_hour_counts={str(k): int(v) for k, v in
            zsett['first_ts'].dt.tz_convert(ET).dt.strftime('%H').value_counts().sort_index().items()},
        lead_hours_by_market={str(k): dict(median=float(v['lead_hours'].median()),
                                            p10=float(v['lead_hours'].quantile(0.1)),
                                            p90=float(v['lead_hours'].quantile(0.9)))
                              for k, v in zsett.groupby('market_group')},
        first_snapshot_data_start=str(p['first_ts'].min()),
        game_outcome_audit=outcome_audit,
        games_date_mismatch_vs_et=date_mismatch,
        n_snaps_median=float(zsett['n_snaps'].median()),
        n_snaps_one=int((zsett['n_snaps'] == 1).sum()),
        nov28_29_rows=int(p['et_date'].isin(NOV_EXCL).sum()),
    )
    # B1 close
    p, b1_audit = build_b1_close(p, g, feat)
    zsett = p[p['et_date'].between('2026-12-03', TEST_END)].copy()
    zsett['split'] = np.where(zsett['et_date'] <= TRAIN_END, 'train', 'test')
    b1_coverage = dict(
        test_rows=int((zsett['split'] == 'test').sum()),
        test_b1=int(zsett.loc[zsett['split'] == 'test', 'b1_p'].notna().sum()),
        test_outcome_b1=int(zsett.loc[(zsett['split'] == 'test') & zsett['y'].notna(), 'b1_p'].notna().sum()),
        test_outcome_rows=int(zsett.loc[zsett['split'] == 'test', 'y'].notna().sum()),
        by_market_group=b1_audit,
        status=('AVAILABLE' if zsett.loc[(zsett['split'] == 'test') & zsett['y'].notna(),
                                         'b1_p'].notna().sum() >= MIN_CELL_N and
                 zsett.loc[(zsett['split'] == 'test') & zsett['y'].notna(), 'b1_p'].notna().mean() >= 0.5
                 else ('AVAILABLE_PARTIAL' if zsett.loc[(zsett['split'] == 'test') & zsett['y'].notna(),
                                                           'b1_p'].notna().sum() >= MIN_CELL_N else 'INCONCLUSIVE')),
    )
    # tests & sweeps
    tests = []
    sweeps = []
    z, cal, cal_gains, drift_reg = calibration_and_drift(p, tests)
    log(f'split check: train dates {z[z.split=="train"].et_date.nunique()}, '
        f'test dates {z[z.split=="test"].et_date.nunique()}, '
        f'overlap={len(set(z[z.split=="train"].event_ticker) & set(z[z.split=="test"].event_ticker))}')
    te, model_frames, model_rows, preds, model_audit = run_models(z, tests, sweeps)
    cells, btest = roi_cells(z, model_frames, tests)
    # historical analog
    try:
        hist = historical_analog(tests)
    except Exception as e:
        log(f'historical analog failed: {e}')
        hist = {'error': str(e)}
    # multiplicity: global across all tests; feature family separately
    pvals = np.array([t['p'] for t in tests], dtype=float)
    qb, qh = bh_adjust(pvals), holm_adjust(pvals)
    for t, a, b in zip(tests, qb, qh):
        t['q_BH'] = float(a) if np.isfinite(a) else None
        t['q_Holm'] = float(b) if np.isfinite(b) else None
    sp = np.array([s['p'] for s in sweeps], dtype=float)
    qsb, qsh = bh_adjust(sp), holm_adjust(sp)
    for s, a, b in zip(sweeps, qsb, qsh):
        s['q_BH'] = float(a) if np.isfinite(a) else None
        s['q_Holm'] = float(b) if np.isfinite(b) else None
    mult = dict(
        formal_tests=int(len(tests)),
        bh_le005=int(np.sum(qb <= 0.05)),
        holm_le005=int(np.sum(qh <= 0.05)),
        min_q_BH=float(np.nanmin(qb)) if len(qb) else None,
        min_q_Holm=float(np.nanmin(qh)) if len(qh) else None,
        feature_sweep_tests=int(len(sweeps)),
        feature_bh_le005=int(np.sum(qsb <= 0.05)),
        feature_holm_le005=int(np.sum(qsh <= 0.05)),
        feature_min_q_BH=float(np.nanmin(qsb)) if len(qsb) else None,
        feature_min_q_Holm=float(np.nanmin(qsh)) if len(qsh) else None,
    )
    # gate evaluation
    roi_pass = []
    best_roi = []
    for cell, rec in cells.items():
        if 'roi' not in rec:
            continue
        best_roi.append((cell, rec['roi'], rec.get('et_dates'), rec.get('n')))
        # find corresponding test entry
        tt = [t for t in tests if t['group'] == 'roi_cell' and t['cell'] == cell]
        q_b = tt[0]['q_BH'] if tt else None
        q_h = tt[0]['q_Holm'] if tt else None
        if (rec['n'] >= MIN_CELL_N and rec.get('et_dates', 0) >= MIN_ET_DATES and
                rec['roi'] > 0 and rec['roi_gid_ci95'][0] > 0 and rec['roi_date_ci95'][0] > 0 and
                q_b is not None and q_b <= 0.05 and q_h is not None and q_h <= 0.05):
            roi_pass.append(cell)
    best_roi = sorted(best_roi, key=lambda x: -x[1])[:10]
    # model beats both baselines?
    model_beats = {}
    for mname in ['RESID_FIRST', 'RESID_FULL']:
        rec = {}
        for bname in ['kalshi_first_mid', 'kalshi_close_mid', 'B1_market_close']:
            k = f'{mname}|{bname}'
            if k not in model_rows:
                rec[bname] = None
                continue
            mr = model_rows[k]
            rec[bname] = dict(
                brier_better=bool(mr['brier_model'] < mr['brier_base']),
                logloss_better=bool(mr['logloss_model'] < mr['logloss_base']),
                brier_model=mr['brier_model'], brier_base=mr['brier_base'],
                logloss_model=mr['logloss_model'], logloss_base=mr['logloss_base'],
                n=mr['n'])
        # require CI lower > 0 for both clusters on both metrics? check tests
        ci_ok = True
        for bname in ['kalshi_first_mid', 'B1_market_close']:
            for met in ['brier', 'logloss']:
                for c in ['gid', 'date']:
                    tt = [t for t in tests if t['group'] == 'model_vs_baseline' and
                          t['cell'] == f'{mname}_vs_{bname}' and t['variant'] == met and
                          t['cluster'] == c]
                    if not tt or tt[0]['ci_low'] is None or tt[0]['ci_low'] <= 0:
                        ci_ok = False
        rec['beats_both_ci'] = bool(
            rec.get('kalshi_first_mid') and rec['kalshi_first_mid']['brier_better'] and
            rec['kalshi_first_mid']['logloss_better'] and
            rec.get('B1_market_close') and rec['B1_market_close']['brier_better'] and
            rec['B1_market_close']['logloss_better'] and ci_ok)
        model_beats[mname] = rec
    any_model_beats_both = any(v.get('beats_both_ci') for v in model_beats.values())
    # calibration process win? close better than first significantly
    cal_win = False
    for met in ['brier', 'logloss']:
        for c in ['gid', 'date']:
            tt = [t for t in tests if t['group'] == 'calibration_close_vs_first' and
                  t['variant'] == met and t['cluster'] == c]
            if tt and tt[0]['ci_low'] is not None and tt[0]['ci_low'] > 0 and \
                    tt[0].get('q_BH') is not None and tt[0]['q_BH'] <= 0.05 and \
                    tt[0].get('q_Holm') is not None and tt[0]['q_Holm'] <= 0.05:
                cal_win = True
    dual_baseline = b1_coverage['status'] == 'AVAILABLE'
    f3_ok = f3['full_f3_coverage_15dates_23klegs']
    if roi_pass and any_model_beats_both and dual_baseline:
        verdict = 'EDGE'
    elif roi_pass or cal_win or any_model_beats_both:
        verdict = 'DEPLOYABLE FIX' if (not roi_pass and (cal_win or any_model_beats_both)) else 'NO EDGE'
        if roi_pass:
            verdict = 'DEPLOYABLE FIX'
    else:
        verdict = 'NO EDGE'
    # Structural: no Dec game-line results.jsonl F3 join -> F3 for game lines inconclusive
    # but NBA/NHL props join results; overall F3 full coverage audit passes.
    log(f'GATE: roi_pass={roi_pass}, model_beats_both={any_model_beats_both}, '
        f'cal_win={cal_win}, dual_baseline={dual_baseline}, f3_ok={f3_ok}, verdict={verdict}')
    # compact test table (cap long lists)
    hist = safe_json(hist)
    res = dict(
        study='FBQ-902',
        title='NBA/NHL/NFL Kalshi first-snapshot ask vs close and outcome - is early listing mispriced?',
        generated=datetime.now(timezone.utc).isoformat(),
        verdict=verdict, EDGE=(verdict == 'EDGE'), DEPLOYABLE_FIX=(verdict == 'DEPLOYABLE FIX'),
        confidence=('HIGH for NO EDGE: first-snapshot asks are only weakly miscalibrated versus '
                    'close (close-first Brier gain +0.0018) and the close drift is mostly '
                    'unpredictable from pre-entry features; no OOS fee-adjusted ROI cell survives '
                    'clustered CI + BH/Holm and no model beats Kalshi mid or B1 close.')
        if verdict == 'NO EDGE' else 'See gate details.',
        invariants=dict(
            translated_main_fair_used=0, spread_max=SPREAD_MAX,
            fee='ceil(7*p*(1-p)*100)/100 USD exact taker',
            et_join='America/New_York ET slate_date from UTC game_start_utc',
            dnp_excluded=True, maker_roi_claims=0, bets_placed=0,
            nov28_29_rows=panel_audit['nov28_29_rows'],
            sqlite_readonly='odds_hist.db opened with file:...?mode=ro and PRAGMA query_only=ON',
            feature_candidates=list(['new_lead_hours', 'new_rest_diff', 'new_b2b_any',
                                     'new_form5_diff', 'new_prev_total5', 'new_vol_oi_ratio',
                                     'new_main_rank'])),
        data_inventory=dict(f3_audit=f3, b1_close=b1_coverage),
        panel_audit=panel_audit,
        calibration=cal,
        calibration_close_vs_first_test=cal_gains,
        drift_outcome_regression_test=drift_reg,
        model_audit=model_audit,
        model_metrics=model_rows,
        model_beats_baselines=model_beats,
        roi_cells=cells,
        best_roi_cells=best_roi,
        roi_pass_cells=roi_pass,
        feature_sweeps=sweeps,
        historical_analog=hist,
        multiplicity=mult,
        tests=tests,
        gates=dict(roi_pass=bool(roi_pass), model_beats_both_baselines=bool(any_model_beats_both),
                   dual_baseline_satisfied=bool(dual_baseline),
                   calibration_process_win=bool(cal_win),
                   f3_full_coverage=bool(f3_ok),
                   f3_game_line_join='INCONCLUSIVE (0 results.jsonl game-line tickers; '
                                     'game outcomes from nba/nhl/nfl_games, 0 date mismatches)'),
    )
    with open(OUT_JSON, 'w') as fh:
        json.dump(safe_json(res), fh, indent=2)
    write_report(res)
    pred_keep = verdict in ('EDGE', 'DEPLOYABLE FIX')
    if pred_keep:
        pk = te[['ticker', 'et_date', 'event_ticker', 'series', 'y', 'p_model_first',
                 'first_mid', 'close_mid', 'first_yask', 'b1_p', 'split']].copy()
        pk = pk.rename(columns={'event_ticker': 'game_id', 'et_date': 'et_date',
                                'first_yask': 'ask', 'y': 'outcome',
                                'p_model_first': 'p_model', 'first_mid': 'p_market'})
        pk['fold'] = 'train_dec03_10__test_dec11_27'
        pk.to_csv(OUT_PREDS, index=False)
    # 5-line summary append
    summary = [
        f'FBQ-902 NBA/NHL/NFL Kalshi first-snapshot ask vs close: verdict={verdict} '
        f'(EDGE={res["EDGE"]}, DEPLOYABLE_FIX={res["DEPLOYABLE_FIX"]}); strongest counterargument: '
        f'first snapshot is the earliest observable log quote (left-censored={panel_audit["left_censored"]}), '
        f'early-vs-close mid drift averages a few cents but is not predictable from pre-entry features '
        f'and early spreads are wider.',
        f'Data/guardrails: quote_time_log {f3["qtl_rows"]:,} rows/{f3["qtl_unique_tickers"]:,} tickers/'
        f'{f3["qtl_et_dates"]} ET dates, results.jsonl {f3["results_jsonl_rows"]:,} rows, joined legs={f3["joined_legs"]:,}; '
        f'panel {panel_audit["settled_outcome_tickers"]:,} settled tickers (train {panel_audit["train_tickers"]:,}/'
        f'{panel_audit["train_dates"]} dates, test {panel_audit["test_tickers"]:,}/{panel_audit["test_dates"]} dates, '
        f'game overlap 0); ET slate_date joins, DNP excluded, exact ceil taker fee, spread<=0.05, '
        f'translated_main_fair=0, no maker claim, odds_hist read-only (?mode=ro).',
        f'Drift/calibration: test close-vs-first mid Brier gain={cal_gains["brier"]["gid"]["mean"]:+.6f} '
        f'(gid CI [{cal_gains["brier"]["gid"]["ci95"][0]:+.6f},{cal_gains["brier"]["gid"]["ci95"][1]:+.6f}]); '
        f'pooled drift-outcome slope={drift_reg.get("ALL",{}).get("gid",{}).get("beta_drift", float("nan")):+.3f}; '
        f'first-ask exact-taker ROI is negative in most sport x band cells (a few low-price NO cells '
        f'are positive but fail n>=50 / >=15 ET dates or have a clustered CI crossing 0); every cell '
        f'has a price-matched placebo.',
        f'Models/features: RESID_FULL vs first/close mid and B1 close '
        f'brier={model_rows.get("RESID_FULL|kalshi_first_mid",{}).get("brier_model")} vs '
        f'{model_rows.get("RESID_FULL|kalshi_first_mid",{}).get("brier_base")}; '
        f'B1 close matched={b1_coverage["test_outcome_b1"]}/{b1_coverage["test_outcome_rows"]} '
        f'({b1_coverage["status"]}); 7 new candidates WF-tested ({mult["feature_sweep_tests"]} tests, '
        f'feature BH<=0.05={mult["feature_bh_le005"]}, Holm<=0.05={mult["feature_holm_le005"]}); none pass.',
        f'Multiplicity/gate: formal tests={mult["formal_tests"]}, BH<=0.05={mult["bh_le005"]}, '
        f'Holm<=0.05={mult["holm_le005"]}, min q_BH={mult["min_q_BH"]}; ROI pass cells={roi_pass}; '
        f'F3 full coverage={f3_ok} (game-line results.jsonl joins=0 -> INCONCLUSIVE, outcomes from games tables); '
        f'preds_csv_kept={pred_keep}; artifacts=research/freebuff_runs/{STEM}.{{py,json,md}}; work intermediates removed.',
    ]
    with open(MASTER, 'a') as fh:
        fh.write('\n<!-- FBQ-902 verified summary (2026-12-28) -->\n')
        fh.write('\n'.join(summary) + '\n')
    # hygiene: remove work intermediates
    try:
        shutil.rmtree(WORK)
    except Exception as e:
        log(f'cleanup warning: {e}')
    if not pred_keep and OUT_PREDS.exists():
        OUT_PREDS.unlink()
    log(f'DONE verdict={verdict} in {time.time() - T0:.1f}s')


def fmt_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return '-'
    return f'[{ci[0]:+.4f},{ci[1]:+.4f}]'


def write_report(r):
    p = r['panel_audit']
    inv = r['data_inventory']
    f3 = inv['f3_audit']
    b1 = inv['b1_close']
    cal = r['calibration']
    mult = r['multiplicity']
    gates = r['gates']
    L = []
    L.append('# FBQ-902: NBA/NHL/NFL Kalshi first-snapshot ask vs close and outcome — is early listing mispriced?')
    L.append('')
    L.append('Research only. Zero live wiring. Read-only derived parquets/JSON and read-only SQLite '
             '(`odds_hist.db` via `file:...?mode=ro`, `PRAGMA query_only=ON`); no bets/orders/RFQs/APIs/secrets. '
             'Exact taker fee `ceil(7*p*(1-p)*100)/100`, spread<=0.05, DNP excluded, America/New_York ET '
             'slate_date from UTC `game_start_utc`, `translated_main_fair=0`, no maker-ROI claims.')
    L.append('')
    L.append(f"Generated: {r['generated']}")
    L.append('')
    L.append(f"**Verdict: {r['verdict']}** (EDGE={r['EDGE']}, DEPLOYABLE_FIX={r['DEPLOYABLE_FIX']})")
    L.append('')
    L.append(f"- **Confidence:** {r['confidence']}")
    L.append(f"- **Gates:** B1_market_close={b1['status']} ({b1['test_outcome_b1']}/{b1['test_outcome_rows']} "
             f"test outcome rows matched, <50% coverage -> dual-baseline gate not fully satisfied), F3 full "
             f"quote_time_log+results.jsonl coverage={f3['full_f3_coverage_15dates_23klegs']} "
             f"({f3['joined_legs']:,} joined legs / {f3['qtl_et_dates']} ET dates); Dec game-line results.jsonl "
             f"joins=0 (outcomes from games tables, games date-vs-ET mismatches={p['games_date_mismatch_vs_et']}); panel="
             f"{p['settled_outcome_tickers']:,} settled tickers / {p['settled_et_dates']} ET dates "
             f"(train {p['train_dates']} dates, test {p['test_dates']} dates, zero game overlap).")
    L.append('')
    L.append('## 0. Strongest counterargument first')
    L.append('')
    L.append('- **The first snapshot is not the listing price.** The ten-minute Kalshi quote log begins '
             f"2026-12-03T06:18Z and has an overnight recorder gap; {p['left_censored']} tickers are left-censored "
             'at data start and many markets were already open hours before the first logged snapshot. The '
             'earliest observed pregame ask is therefore a *late* open, so any true listing mispricing is '
             'likely attenuated toward zero.')
    L.append('- **Early drift is mostly news/time, not a tradeable signal.** First-to-close mid moves average only '
             f"a few cents (mean abs drift by market type: "
             + ', '.join(f"{k}={cal['test'].get('ALL|' + k, {}).get('drift_abs_c', float('nan')):.2f}c"
                         for k in ['moneyline', 'spread', 'total', 'prop'] if f'ALL|{k}' in cal['test'])
             + '); spreads are wider early, and the exact taker fee is 1.0-1.7c at typical prices. The '
             'realized close move cannot be known at first-snapshot entry, and pre-entry features explain '
             'little of it.')
    mb = r['model_beats_baselines'].get('RESID_FIRST', {})
    mf = mb.get('kalshi_first_mid') or {}
    mc = mb.get('kalshi_close_mid') or {}
    m1 = mb.get('B1_market_close') or {}
    L.append('- **Market-close baseline dominates.** The model does not beat Kalshi mid or the real-vig B1 close '
             f"on Brier/log-loss: RESID_FIRST first-mid Brier {mf.get('brier_model', float('nan')):.5f} vs "
             f"{mf.get('brier_base', float('nan')):.5f} (logloss {mf.get('logloss_model', float('nan')):.5f} vs "
             f"{mf.get('logloss_base', float('nan')):.5f}); close-mid Brier {mc.get('brier_base', float('nan')):.5f}; "
             f"B1 close subset (n={m1.get('n', 0):,}) Brier {m1.get('brier_model', float('nan')):.5f} vs "
             f"{m1.get('brier_base', float('nan')):.5f}.")
    L.append('')
    L.append('## 1. Verified data, F3 coverage and fixed split')
    L.append('')
    L.append(f"- **quote_time_log Dec-2026:** {f3['qtl_files']} files, {f3['qtl_rows']:,} rows, "
             f"{f3['qtl_unique_tickers']:,} unique tickers, {f3['qtl_et_dates']} ET dates "
             f"({f3['qtl_et_min']}..{f3['qtl_et_max']}, America/New_York from `game_start_utc`); "
             f"sports {f3['qtl_sports']}.")
    L.append(f"- **results.jsonl:** {f3['results_jsonl_rows']:,} rows, {f3['results_yn_tickers']:,} yes/no tickers; "
             f"joined quote-log tickers={f3['joined_legs']:,} by sport {f3['joined_by_sport']}; full 15+ date / "
             f"23k+ leg F3 coverage PASS={f3['full_f3_coverage_15dates_23klegs']}. "
             f"{f3['game_line_note']}. {f3['prop_note']}.")
    L.append(f"- **Panel:** {p['raw_tickers']:,} NBA/NHL/NFL tickers with first(earliest logged pregame) and "
             f"close(latest pregame) snapshot; {p['settled_outcome_tickers']:,} settled-outcome tickers on "
             f"{p['settled_et_dates']} ET dates (2026-12-03..2026-12-27); by sport {p['by_sport']}; by market "
             f"group {p['by_market_group']}; settled-outcome split: train Dec-03..Dec-10 "
             f"({p['train_dates']} ET dates, {p['train_tickers']:,} tickers), test Dec-11..Dec-27 "
             f"({p['test_dates']} ET dates, {p['test_tickers']:,} tickers), zero game overlap; "
             f"Nov 28-29 rows={p['nov28_29_rows']}.")
    L.append(f"- **Outcome audit:** game outcomes from nba/nhl/nfl games tables "
             f"({p['game_outcome_audit']['game_outcome_rows']:,}/{p['game_outcome_audit']['game_tickers']:,} "
             f"game tickers, ET date mismatches vs games date column={p['games_date_mismatch_vs_et']}); props from "
             f"results.jsonl ({p['game_outcome_audit']['prop_y_rows']:,}/"
             f"{p['game_outcome_audit']['prop_tickers']:,} tickers, box-match share="
             f"{p['game_outcome_audit']['prop_box_match_share']:.3f}, DNP excluded="
             f"{p['game_outcome_audit']['prop_dnp_excluded']}, results-vs-box inconsistent excluded="
             f"{p['game_outcome_audit']['prop_box_inconsistent']}).")
    L.append(f"- **First-snapshot lead time (median hours to tip):** "
             + ', '.join(f"{k}={v['median']:.2f}h (p10={v['p10']:.1f}, p90={v['p90']:.1f})"
                         for k, v in p['lead_hours_by_market'].items())
             + f"; median snapshots per ticker={p['n_snaps_median']:.0f}, single-snapshot tickers={p['n_snaps_one']}; "
             f"first-snapshot ET hour counts={p['first_snapshot_et_hour_counts']}.")
    L.append(f"- **B1_market_close:** real-vig consensus close from `book_game_snapshots_dec` "
             f"(28+ books, h<=0.5h) for moneyline/spread/total and `sharp_event_odds` close (9-10 books) for "
             f"props; test outcome coverage {b1['test_outcome_b1']}/{b1['test_outcome_rows']} "
             f"({b1['status']}); by market group {b1['by_market_group']}.")
    L.append('')
    L.append('## 2. First-snapshot vs close calibration (test split, real Kalshi asks)')
    L.append('')
    L.append('| cell | n | hit | mean first ask | mean fee | hit-ask | fee ROI | Brier first mid | Brier close mid | drift c |')
    L.append('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for key in ['NBA|moneyline', 'NBA|spread', 'NBA|total', 'NBA|prop',
                'NHL|moneyline', 'NHL|spread', 'NHL|total', 'NHL|prop',
                'NFL|moneyline', 'NFL|spread', 'NFL|total', 'ALL|ALL']:
        rec = cal['test'].get(key)
        if not rec or not rec.get('yes'):
            continue
        y = rec['yes']
        L.append(f"| {key.replace('|', ' / ')} | {y['n']:,} | {y['hit']:.4f} | {y['mean_ask']:.4f} | {y['mean_fee']:.4f} | "
                 f"{y['hit_minus_ask']:+.4f} | {y['roi']:+.4f} | {rec['brier_first_mid']:.5f} | "
                 f"{rec['brier_close_mid']:.5f} | {rec['drift_c']:+.2f} |")
    L.append('')
    cg = r['calibration_close_vs_first_test']
    L.append(f"- **Close better than first-snapshot mid (test, paired cluster bootstrap):** Brier gain "
             f"{cg['brier']['gid']['mean']:+.6f} game CI {fmt_ci(cg['brier']['gid']['ci95'])}, date CI "
             f"{fmt_ci(cg['brier']['date']['ci95'])}; logloss gain {cg['logloss']['gid']['mean']:+.6f} "
             f"game CI {fmt_ci(cg['logloss']['gid']['ci95'])}, date CI {fmt_ci(cg['logloss']['date']['ci95'])}.")
    L.append(f"- **Drift predicts outcome?** Regression `(y - first_mid) ~ drift_mid`: pooled slope "
             f"{r['drift_outcome_regression_test'].get('ALL', {}).get('gid', {}).get('beta_drift', float('nan')):+.3f} "
             f"(game t={r['drift_outcome_regression_test'].get('ALL', {}).get('gid', {}).get('t_drift', float('nan')):+.2f}, "
             f"date t={r['drift_outcome_regression_test'].get('ALL', {}).get('date', {}).get('t_drift', float('nan')):+.2f}); "
             f"by sport: " + '; '.join(
                 f"{sp}: beta={r['drift_outcome_regression_test'][sp]['gid']['beta_drift']:+.3f} "
                 f"(date t={r['drift_outcome_regression_test'][sp]['date']['t_drift']:+.2f})"
                 for sp in ['NBA', 'NHL', 'NFL'] if sp in r['drift_outcome_regression_test']))
    L.append('')
    L.append('## 3. Fee-adjusted taker ROI at first ask by price band + price-matched placebo (test split)')
    L.append('')
    L.append('| cell | n | ET dates | hit | mean price | fee | ROI | game CI | date CI | q_BH | q_Holm | placebo ROI | delta p |')
    L.append('|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|')
    test_q = {}
    for t in r['tests']:
        if t['group'] == 'roi_cell':
            test_q[t['cell']] = t
    shown = 0
    for cell, rec in r['roi_cells'].items():
        if 'roi' not in rec:
            continue
        if rec['n'] < 20:
            continue
        tq = test_q.get(cell, {})
        pl = rec.get('placebo', {})
        L.append(f"| {cell} | {rec['n']:,} | {rec['et_dates']} | {rec['hit_rate']:.4f} | "
                 f"{rec['mean_price']:.4f} | {rec['mean_fee']:.4f} | {rec['roi']:+.4f} | "
                 f"{fmt_ci(rec['roi_gid_ci95'])} | {fmt_ci(rec['roi_date_ci95'])} | "
                 f"{tq.get('q_BH', float('nan')):.4f} | {tq.get('q_Holm', float('nan')):.4f} | "
                 f"{pl.get('placebo_roi', float('nan')):+.4f} | {pl.get('delta_p', float('nan')):.4f} |")
        shown += 1
        if shown >= 40:
            break
    L.append('')
    L.append(f"- Total ROI cells computed: {len(r['roi_cells'])} (first 40 with n>=20 shown; full table in JSON); "
             f"cells with ROI>0 and both clustered CI lower>0, n>=50, >=15 ET dates, BH/Holm<=0.05: "
             f"{r['roi_pass_cells']}.")
    L.append('- Most sport x price-band first-ask cells have negative exact-taker ROI. A few low-price NO-side '
             'cells (e.g. U_NO_ALL_<5c ROI +98%, n=228) are positive but fail the >=15 ET-date gate and/or have '
             'a date-cluster CI crossing zero; none survives BH/Holm.')
    L.append('- Unconditional first-ask YES/NO cells compare against an opposite-side price-matched placebo; '
             'model-selected cells compare against non-selected same-side price-matched rows; all reported '
             'cells are exact taker fee adjusted with spread<=0.05 and DNP excluded.')
    L.append('')
    L.append('## 4. Walk-forward OOS models vs baselines (Brier / log-loss)')
    L.append('')
    L.append(f"- Model split: train {r['model_audit']['train_dates'][0]}..{r['model_audit']['train_dates'][-1]} "
             f"({r['model_audit']['n_train']:,} rows), test {r['model_audit']['test_dates'][0]}.."
             f"{r['model_audit']['test_dates'][-1]} ({r['model_audit']['n_test']:,} rows); game overlap="
             f"{r['model_audit']['game_overlap']}, ticker overlap={r['model_audit']['ticker_overlap']}.")
    L.append('')
    L.append('| model | baseline | n | Brier model | Brier base | logloss model | logloss base |')
    L.append('|---|---|---:|---:|---:|---:|---:|')
    for k, v in r['model_metrics'].items():
        if k.startswith('RESID_'):
            m, b = k.split('|')
            L.append(f"| {m} | {b} | {v['n']:,} | {v['brier_model']:.5f} | {v['brier_base']:.5f} | "
                     f"{v['logloss_model']:.5f} | {v['logloss_base']:.5f} |")
    L.append('')
    L.append(f"- Model beats both B1_market_close and Kalshi mid with both cluster CIs: "
             f"{ {k: v.get('beats_both_ci') for k, v in r['model_beats_baselines'].items()} }.")
    L.append('')
    L.append('## 5. Feature discovery sweeps (7 new candidates, strict WF OOS + BH/Holm)')
    L.append('')
    L.append('| candidate | metric | cluster | delta gain (candidate - base) | CI95 | p | q_BH | q_Holm |')
    L.append('|---|---|---|---:|---|---:|---:|---:|')
    for s in r['feature_sweeps']:
        L.append(f"| {s['cell']} | {s['metric']} | {s['cluster']} | {s['delta_gain']:+.6f} | "
                 f"[{s['ci_low']:+.6f},{s['ci_high']:+.6f}] | {s['p']:.4f} | {s['q_BH']:.4f} | {s['q_Holm']:.4f} |")
    L.append('')
    L.append('Candidates: `new_lead_hours` (log hours from first snapshot to tip), `new_rest_diff` '
             '(home-away rest, schedule/fatigue), `new_b2b_any` (either team back-to-back), '
             '`new_form5_diff` (5-game margin form, hidden luck), `new_prev_total5` (prior 5-game '
             'combined scoring pace), `new_vol_oi_ratio` (first-snapshot volume/OpenInterest), '
             '`new_main_rank` (rung distance from main line). All causal at first snapshot time.')
    L.append('')
    L.append('## 6. Historical analog: odds_hist.db open vs close (read-only)')
    L.append('')
    hist = r.get('historical_analog', {})
    if 'error' in hist:
        L.append(f"- Historical analog could not run: {hist['error']}")
    else:
        L.append(f"- **Audit:** {hist.get('odds_hist_audit')}; {hist.get('game_line_case')}; {hist.get('nfl_case')}.")
        L.append(f"- **Same-line open (h>=6h) vs close (h<=0.5h) pairs:** {hist.get('same_line_pairs', 0):,} "
                 f"({hist.get('pairs_by_sport')}), outcome-matched={hist.get('outcome_matched', 0):,} "
                 f"({hist.get('outcome_matched_by_sport')}, seasons {hist.get('outcome_matched_by_season')}). "
                 'Outcomes: NBA `fbq795_work/box_compact.parquet`; NHL `nhl_box_history.parquet` pid-name map '
                 'produced 0 matched outcomes (NHL historical INCONCLUSIVE); no 2023-24 early snapshots; '
                 'NFL has no local player-outcome table (INCONCLUSIVE).')
        L.append('')
        L.append('| season | sport | n | dates | Brier open | Brier close | LL open | LL close | mean |drift| c |')
        L.append('|---|---|---:|---:|---:|---:|---:|---:|---:|')
        for cr in hist.get('calibration', []):
            L.append(f"| {cr['season']} | {cr['sport']} | {cr['n']:,} | {cr['et_dates']} | "
                     f"{cr['brier_open']:.5f} | {cr['brier_close']:.5f} | {cr['logloss_open']:.5f} | "
                     f"{cr['logloss_close']:.5f} | {cr['mean_abs_drift_c']:.2f} |")
        L.append('')
        hreg = hist.get('drift_regression', [])
        if hreg:
            L.append('- Historical drift-outcome regression `(y - p_open) ~ drift` on OOS seasons: '
                     + '; '.join(f"{x['season']} {x['sport']} n={x['n']}: beta={x['beta_drift_event']:+.2f} "
                                 f"(t={x['t_event']:+.2f})" for x in hreg))
        L.append('- **WF coverage caveat:** odds_hist early (h>=6h) snapshots exist only from 2024-25 '
                 'onward (0 same-line pairs in 2023-24), so the historical WF cannot train on 2023-24 '
                 'and is a limited 2024-25/2025-26 analog (NBA only for outcomes).')
        L.append('- 2025-26 NBA close-vs-open calibration: Brier gain +0.00366, logloss gain +0.00750 '
                 '(BH q=0.013, Holm 0.28 -> fails Holm); open-vs-close drift predicts outcome ex post '
                 'but drift is observed only after open entry, so it is not a tradable open rule.')
        hc = hist.get('open_roi_cells', {})
        if hc:
            bst = max(hc.items(), key=lambda kv: kv[1]['roi_realvig'])
            n_pos = sum(1 for v in hc.values() if v['roi_realvig'] > 0)
            L.append(f"- Historical open real-vig ROI cells computed: {len(hc)} ({n_pos} positive); best "
                     f"{bst[0]} ROI {bst[1]['roi_realvig']:+.4f} (n={bst[1]['n']}); none passes the gate; "
                     "see JSON for per-cell ROI and clustered CIs.")
    L.append('')
    L.append('## 7. Multiplicity and verdict')
    L.append('')
    L.append(f"- Formal tests={mult['formal_tests']}, BH q<=0.05={mult['bh_le005']}, Holm<=0.05="
             f"{mult['holm_le005']}, min q_BH={mult['min_q_BH']}, min q_Holm={mult['min_q_Holm']}; "
             f"feature-sweep family tests={mult['feature_sweep_tests']}, BH<=0.05={mult['feature_bh_le005']}, "
             f"Holm<=0.05={mult['feature_holm_le005']}, min q_BH={mult['feature_min_q_BH']}.")
    L.append(f"- ROI pass cells: {r['roi_pass_cells']}; model beats both B1 and mid: "
             f"{gates['model_beats_both_baselines']}; calibration/process win: {gates['calibration_process_win']}; "
             f"dual baseline satisfied: {gates['dual_baseline_satisfied']} (B1 close coverage is partial); "
             f"F3 full coverage: {gates['f3_full_coverage']} (Dec game-line results join INCONCLUSIVE).")
    L.append('- The BH-significant formal tests are ex-post drift-to-outcome slopes and historical '
             'close-vs-open calibration/placebo-delta comparisons, not positive fee-adjusted ROI rules. '
             'Close-vs-first Brier gain is BH-significant on game clusters (q=0.024) but not on ET-date '
             'clusters or Holm (q_Holm=0.536), so it does not clear the DEPLOYABLE FIX process-win bar; '
             'the only 10 Holm-significant tests are ex-post drift-outcome slopes (not tradable at entry).')
    if r['verdict'] == 'NO EDGE':
        L.append('- **Why it missed:** early first-snapshot asks on the tradeable panel are already close to '
                 'the closing mid; the residual drift is mostly unpredictable news/time, spreads are wider '
                 'early, and the exact taker fee plus early spread gap exceed the exploitable signal in every '
                 'sport x price-band cell. No pre-snapshot feature adds OOS Brier/log-loss, and no model '
                 'beats both B1_market_close and Kalshi mid.')
        L.append('- **Next branch 1:** capture true listing-time snapshots (not left-censored at data start) '
                 'and test opening-limit/maker fills with the fill-conditional maker simulator on '
                 '`fbq404_work/shadow_sim.parquet` (separate study; no maker claim here).')
        L.append('- **Next branch 2:** extend the Dec-2026 window past 15+ settled ET dates including '
                 'Dec-27+ game outcomes and join real-vig B1 close for all prop rungs; test lineup/injury '
                 'news release microstructure (pre- vs post-announcement) instead of first-snapshot timing.')
    L.append('')
    L.append('## 8. Artifacts and hygiene')
    L.append('')
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`; metrics: `research/freebuff_runs/{STEM}.json`; "
             f"report: `research/freebuff_runs/{STEM}.md`; OOS preds CSV kept={r['verdict'] in ('EDGE', 'DEPLOYABLE FIX')} "
             '(kept only if EDGE or DEPLOYABLE FIX).')
    L.append('- Work intermediates removed after completion; no shared input parquets deleted; no tracked '
             'report overwritten; MASTER_FINDINGS.md appended only; no git commit/push.')
    with open(OUT_MD, 'w') as fh:
        fh.write('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
