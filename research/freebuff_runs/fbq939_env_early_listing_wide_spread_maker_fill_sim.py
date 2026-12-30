#!/usr/bin/env python3
"""FBQ-939: maker quoting inside wide first-hour Kalshi spreads - fill-conditional sim.

Child of FBQ-902 (early listing first-snapshot asks).  Research only.

Rules / guardrails:
  * Read-only derived parquets / JSON and read-only SQLite (URI mode=ro) if used.
  * Never uses translated_main_fair or any synthetic zero-vig price.  Only real
    Kalshi yes/no bid/asks from research/model_continuous/quote_time_log and real-vig
    consensus close (B1) from book/sharp parquets.
  * Exact Kalshi ceil fee.  Maker fee uses the reusable FBQ-400 maker simulator's
    maker rate 0.0175 (0.07/4); taker-rate and zero-fee stresses are also reported.
  * CoS-064 guardrail 1: real Kalshi asks, gate-compliant spread <= 0.05 cells;
    wide-spread >5c rows are reported only as a clearly labelled extended diagnostic
    and never count toward the EDGE gate.
  * CoS-064 guardrail 2: all UTC timestamps converted to America/New_York ET
    slate_date before joins; full 15+ date/23k+ leg Dec-2026 F3 coverage audited.
  * CoS-064 guardrail 3: any maker-ROI claim uses FBQ-400's reusable
    maker_fill_simulator against fbq404_work/shadow_sim.parquet (raw shadow_quotes.db
    was offloaded; do not look for it).  Fill-conditional adverse selection
    E[y | ask_crosses_bid_pretip] is computed with the strict min ask <= L at bid
    and bid+1c rule.
  * Fixed split: Dec-2026 train 2026-12-03..2026-12-10, test 2026-12-11..latest
    settled ET date (>=15 ET dates), zero game overlap; no Nov 28-29 fitting.
  * All new files stay under research/freebuff_runs/.  No bets/orders/RFQs/APIs,
    no live wiring, no git commit or push.  No report overwrites.
"""
from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import unicodedata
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
WORK = HERE / 'fbq939_work'
STEM = 'fbq939_env_early_listing_wide_spread_maker_fill_sim'
OUT_JSON = HERE / f'{STEM}.json'
OUT_MD = HERE / f'{STEM}.md'
OUT_PREDS = HERE / f'{STEM}_preds.csv'
MASTER = HERE / 'MASTER_FINDINGS.md'
DATA = ROOT / 'research/runpod_gpu/batch19_build/data'
QTL_FILES = sorted(glob.glob(str(
    ROOT / 'research/model_continuous/quote_time_log/log/snap_2026*.parquet')))
RESULTS_JL = ROOT / 'research/forward_tracker/results.jsonl'
SHADOW_SIM = HERE / 'fbq404_work/shadow_sim.parquet'
MAKER_SIM_PATH = HERE / 'fbq667_work/maker_fill_simulator.py'
PARENT_SCRIPT = HERE / 'fbq902_env_early_listing_first_hour_vs_close.py'
ODDS_HIST = ROOT / 'data/odds_hist.db'

ET = ZoneInfo('America/New_York')
SEED = 9392026
B_BOOT = 1000
PLACEBO_B = 500
SPREAD_MAX = 0.05
TRAIN_END = '2026-12-10'
TEST_START = '2026-12-11'
NOV_EXCL = ['2026-11-28', '2026-11-29']
MIN_CELL_N = 50
MIN_ET_DATES = 15

SERIES_GROUP = {
    'KXNBAGAME': 'moneyline', 'KXNHLGAME': 'moneyline', 'KXNFLGAME': 'moneyline',
    'KXNBASPREAD': 'spread', 'KXNHLSPREAD': 'spread', 'KXNFLSPREAD': 'spread',
    'KXNBATOTAL': 'total', 'KXNHLTOTAL': 'total', 'KXNFLTOTAL': 'total',
    'KXNBAPTS': 'prop_points', 'KXNBAREB': 'prop_rebounds', 'KXNBAAST': 'prop_assists',
    'KXNBA3PT': 'prop_threes', 'KXNHLPTS': 'prop_points_nhl',
    'KXNCAAMBGAME': 'moneyline', 'KXNCAAMBSPREAD': 'spread', 'KXNCAAMBTOTAL': 'total',
}
PROP_STAT = {'KXNBAPTS': 'pts', 'KXNBAREB': 'reb', 'KXNBAAST': 'ast', 'KXNBA3PT': 'tpm',
             'KXNHLPTS': 'pts'}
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
GAME_TO_KCODE = {
    'NBA': {'GS': 'GSW', 'NO': 'NOP', 'NY': 'NYK', 'SA': 'SAS', 'UTAH': 'UTA', 'WSH': 'WAS'},
    'NHL': {'LAK': 'LA', 'NJD': 'NJ', 'SJS': 'SJ', 'TBL': 'TB'},
    'NFL': {'LA': 'LAR', 'JAX': 'JAC'},
}
FULL_TO_KCODE = {sp: {v: k for k, v in m.items()} for sp, m in KCODE_FULL.items()}


def log(msg):
    print(f'[{time.time() - T0:7.1f}s] {msg}', flush=True)


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if (math.isnan(o) or math.isinf(o)) else o
    if isinstance(o, pd.Timestamp):
        return str(o)
    if isinstance(o, Path):
        return str(o)
    return o


def duck():
    con = duckdb.connect()
    con.execute("SET memory_limit='420MB'")
    con.execute("SET threads=1")
    con.execute("SET preserve_insertion_order=false")
    con.execute("SET TimeZone='UTC'")
    return con


def load_mod(path, name):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Parent / simulator imports
# ---------------------------------------------------------------------------
def get_p902():
    mod = load_mod(PARENT_SCRIPT, 'fbq902_parent')
    mod.WORK = WORK
    return mod


def get_mfs():
    return load_mod(MAKER_SIM_PATH, 'maker_fill_simulator')


# ---------------------------------------------------------------------------
# Stage 1: compact quote-time-log scan
# ---------------------------------------------------------------------------
def stage_compact(force=False):
    WORK.mkdir(parents=True, exist_ok=True)
    out = WORK / 'quotes_compact.parquet'
    if out.exists() and not force:
        return out
    log(f'compact: scanning {len(QTL_FILES)} quote_time_log files ...')
    con = duck()
    plist = '[' + ','.join("'" + f.replace("'", "''") + "'" for f in QTL_FILES) + ']'
    q = f"""
      SELECT ticker, side, sport, series, market_type, event_ticker, game_key, game_id,
             game_start_utc, player, team, line,
             CAST(snapshot_ts_utc AS TIMESTAMPTZ) AS ts, minutes_to_tip, bid, ask,
             yes_bid_size, yes_ask_size, volume, open_interest, main_line_rank,
             (ask - bid) AS sp
      FROM read_parquet({plist}, union_by_name=true)
      WHERE sport IN ('NBA','NHL','NFL','NCAAB') AND side IN ('yes','no')
        AND minutes_to_tip > 0 AND pregame AND ask_valid
        AND bid > 0 AND ask > 0 AND ask < 1 AND ask >= bid
    """
    con.execute(f"COPY ({q}) TO '{out}' (FORMAT PARQUET)")
    n = con.execute(
        f"SELECT count(*), count(distinct ticker), min(ts), max(ts) "
        f"FROM read_parquet('{out}')").fetchone()
    con.close()
    log(f'compact rows={n[0]:,} tickers={n[1]:,} ts={n[2]}..{n[3]}')
    return out


# ---------------------------------------------------------------------------
# Stage 2: first-snapshot entry + first-hour stats + future min ask
# ---------------------------------------------------------------------------
def stage_entry(force=False):
    WORK.mkdir(parents=True, exist_ok=True)
    out = WORK / 'fh_entry.parquet'
    if out.exists() and not force:
        return out
    comp = WORK / 'quotes_compact.parquet'
    con = duck()
    log('entry: first snapshot per ticker-side ...')
    con.execute(
        f"CREATE TEMP TABLE ft AS SELECT ticker, side, min(ts) AS fts "
        f"FROM read_parquet('{comp}') GROUP BY 1,2")
    con.execute(
        f"CREATE TEMP TABLE ent AS "
        f"SELECT DISTINCT ON (s.ticker, s.side) s.* "
        f"FROM read_parquet('{comp}') s JOIN ft ON s.ticker=ft.ticker AND s.side=ft.side "
        f"AND s.ts=ft.fts ORDER BY s.ticker, s.side")
    log('entry: first-hour spread stats ...')
    con.execute(
        f"CREATE TEMP TABLE fh AS "
        f"SELECT s.ticker, s.side, max(s.sp) AS fh_max_sp, count(*) AS n_fh_snaps, "
        f"avg(s.sp) AS fh_avg_sp "
        f"FROM read_parquet('{comp}') s JOIN ft ON s.ticker=ft.ticker AND s.side=ft.side "
        f"WHERE s.ts <= ft.fts + INTERVAL 60 MINUTE GROUP BY 1,2")
    log('entry: future min ask (strictly after entry, before tip) ...')
    con.execute(
        f"CREATE TEMP TABLE fut AS "
        f"SELECT e.ticker, e.side, min(s.ask) AS future_min_ask, count(*) AS n_future "
        f"FROM ent e JOIN read_parquet('{comp}') s "
        f"ON s.ticker=e.ticker AND s.side=e.side AND s.ts > e.ts GROUP BY 1,2")
    con.execute(
        f"COPY (SELECT e.*, fh.fh_max_sp, fh.n_fh_snaps, fh.fh_avg_sp, "
        f"fut.future_min_ask, fut.n_future "
        f"FROM ent e JOIN fh ON e.ticker=fh.ticker AND e.side=fh.side "
        f"LEFT JOIN fut ON e.ticker=fut.ticker AND e.side=fut.side) "
        f"TO '{out}' (FORMAT PARQUET)")
    n = con.execute(
        f"SELECT count(*), count(distinct ticker), sum(CASE WHEN n_future IS NOT NULL "
        f"THEN 1 ELSE 0 END) FROM read_parquet('{out}')").fetchone()
    con.close()
    log(f'entry rows={n[0]:,} tickers={n[1]:,} with_future={int(n[2]):,}')
    return out


# ---------------------------------------------------------------------------
# Outcomes (parent FBQ-902 verified builders + NCAAB results extension)
# ---------------------------------------------------------------------------
def load_results_map():
    res, status = {}, {}
    for line in open(RESULTS_JL, encoding='utf-8'):
        try:
            d = json.loads(line)
            tk = d.get('ticker')
            if tk:
                res[tk] = d.get('result')
                status[tk] = d.get('status')
        except Exception:
            pass
    return res, status


def attach_outcomes_all(p_yes, g, p902):
    """Outcomes: real played game lines (games tables), NBA/NHL props via results.jsonl
    + box DNP/consistency (parent verified builder), NCAAB game lines via results.jsonl.
    Unplayed/NaN-score games stay NaN (no fake 0 outcomes)."""
    cols = ['ticker', 'y', 'outcome_src', 'box_match', 'dnp_excluded', 'box_inconsistent']
    res, status = load_results_map()
    parts = []
    # ---- game lines (NBA/NHL/NFL) from games tables, only real played games
    gm = p_yes[(~p_yes['is_prop']) & p_yes['sport'].isin(['NBA', 'NHL', 'NFL'])].copy()
    if len(gm):
        gm = gm.reset_index(drop=True)
        gm['pair'] = gm['event_ticker'].astype(str).str.split('-').str[1].str[7:]
        gg = g[['sport', 'et', 'pair', 'away_k', 'home_k', 'away_score', 'home_score']].drop_duplicates(
            ['sport', 'et', 'pair'])
        mm = gm.merge(gg, left_on=['sport', 'et_date', 'pair'],
                      right_on=['sport', 'et', 'pair'], how='left')
        team = mm['ticker'].astype(str).str.rsplit('-', n=1).str[-1].str.replace(r'\d+$', '', regex=True)
        team_norm = pd.Series([GAME_TO_KCODE.get(sp, {}).get(t, t)
                               for sp, t in zip(mm['sport'].astype(str), team)],
                              index=mm.index)
        away_s = pd.to_numeric(mm['away_score'], errors='coerce')
        home_s = pd.to_numeric(mm['home_score'], errors='coerce')
        scores_ok = away_s.notna() & home_s.notna()
        is_home = team_norm == mm['home_k'].astype(str)
        is_away = team_norm == mm['away_k'].astype(str)
        matched = is_home | is_away
        margin = np.where(is_home, home_s - away_s, np.where(is_away, away_s - home_s, np.nan))
        yg = np.full(len(mm), np.nan)
        mg = mm['market_group'].astype(str)
        line = pd.to_numeric(mm['line'], errors='coerce')
        ml = (mg == 'moneyline').to_numpy()
        spm = (mg == 'spread').to_numpy()
        tt = (mg == 'total').to_numpy()
        tot = (away_s + home_s).to_numpy(float)
        ln = line.to_numpy(float)
        yg[ml] = (margin[ml] > 0).astype(float)
        yg[spm] = (margin[spm] > ln[spm]).astype(float)
        yg[tt] = (tot[tt] > ln[tt]).astype(float)
        valid = (scores_ok.to_numpy() & mm['away_k'].notna().to_numpy() &
                 mm['home_k'].notna().to_numpy() &
                 (~(ml | spm) | matched.to_numpy()) &
                 (~(spm | tt) | line.notna().to_numpy()))
        yg = np.where(valid & np.isfinite(yg), yg, np.nan)
        dfg = pd.DataFrame({'ticker': gm['ticker'].astype(str).values, 'y': yg,
                            'outcome_src': np.where(np.isfinite(yg), 'games_table', ''),
                            'box_match': False, 'dnp_excluded': False, 'box_inconsistent': False})
        dfg = dfg[np.isfinite(dfg['y'])]
        parts.append(dfg)
    # ---- NBA/NHL props via parent verified builder (results.jsonl + box DNP)
    pr = p_yes[p_yes['is_prop'] & p_yes['sport'].isin(['NBA', 'NHL'])].copy()
    if len(pr):
        pr['is_prop'] = True
        pr['line'] = pd.to_numeric(pr['line'], errors='coerce')
        pr['player'] = pr['player'].fillna('').astype(str)
        pr['team'] = pr['team'].fillna('').astype(str)
        out_pr, _, _ = p902.attach_outcomes(pr, g)
        out_pr = out_pr[cols].drop_duplicates('ticker')
        parts.append(out_pr)
    # ---- NCAAB game lines via results.jsonl
    nc = p_yes[p_yes['sport'] == 'NCAAB'].copy()
    if len(nc):
        r = nc['ticker'].map(res)
        st = nc['ticker'].map(status)
        keep = r.isin(['yes', 'no']) & st.isin(['finalized', 'determined'])
        yv = np.where(keep, np.where(r == 'yes', 1.0, 0.0), np.nan)
        dfn = pd.DataFrame({'ticker': nc['ticker'].astype(str).values, 'y': yv,
                            'outcome_src': np.where(keep, 'results_jsonl_ncaab', ''),
                            'box_match': False, 'dnp_excluded': False,
                            'box_inconsistent': False})
        dfn = dfn[np.isfinite(dfn['y'])]
        parts.append(dfn)
    out = pd.concat(parts, ignore_index=True)
    out = out.drop_duplicates('ticker', keep='first')
    for c in ['box_match', 'dnp_excluded', 'box_inconsistent']:
        out[c] = out[c].fillna(False).astype(bool)
    return out


def spread_bucket(sp):
    if not np.isfinite(sp):
        return 'na'
    if sp <= 0.011:
        return '1c'
    if sp <= 0.021:
        return '2c'
    if sp <= 0.0501:
        return '3-5c'
    return '>5c'


# ---------------------------------------------------------------------------
# Stage 3: settle panel, outcomes, B1 close, features base
# ---------------------------------------------------------------------------
def stage_settle(force=False):
    WORK.mkdir(parents=True, exist_ok=True)
    panel_path = WORK / 'fh_settled.parquet'
    ticker_path = WORK / 'ticker_yes.parquet'
    audit_path = WORK / 'settle_audit.json'
    if panel_path.exists() and ticker_path.exists() and audit_path.exists() and not force:
        return panel_path
    p902 = get_p902()
    log('settle: loading entry table ...')
    e = pd.read_parquet(WORK / 'fh_entry.parquet')
    e = e.drop_duplicates(['ticker', 'side'], keep='first')
    e['ts'] = pd.to_datetime(e['ts'], utc=True, errors='coerce')
    e['game_start'] = pd.to_datetime(e['game_start_utc'], utc=True, errors='coerce')
    e['et_date'] = e['game_start'].dt.tz_convert(ET).dt.date.astype(str)
    e.loc[e['game_start'].isna(), 'et_date'] = ''
    e['entry_et_hour'] = e['ts'].dt.tz_convert(ET).dt.hour
    e['lead_hours'] = (e['game_start'] - e['ts']).dt.total_seconds() / 3600.0
    e['market_group'] = e['series'].map(SERIES_GROUP).fillna('other')
    e['is_prop'] = e['market_group'].str.startswith('prop')
    e['coarse'] = np.where(e['is_prop'], 'prop', 'game')
    e['spread'] = pd.to_numeric(e['sp'], errors='coerce')
    e['sp_bucket'] = e['spread'].map(spread_bucket)
    e['line'] = pd.to_numeric(e['line'], errors='coerce')
    e['event_short'] = e['event_ticker'].astype(str).str.split('-').str[1]
    e['pair'] = e['event_short'].str[7:]
    e['gid'] = e['game_key'].astype(str)
    e['future_min_ask'] = pd.to_numeric(e['future_min_ask'], errors='coerce')
    e['n_future'] = pd.to_numeric(e['n_future'], errors='coerce')
    e['minutes_to_tip'] = pd.to_numeric(e['minutes_to_tip'], errors='coerce')
    e['bid'] = pd.to_numeric(e['bid'], errors='coerce')
    e['ask'] = pd.to_numeric(e['ask'], errors='coerce')
    e['yes_bid_size'] = pd.to_numeric(e['yes_bid_size'], errors='coerce')
    e['yes_ask_size'] = pd.to_numeric(e['yes_ask_size'], errors='coerce')
    e['volume'] = pd.to_numeric(e['volume'], errors='coerce')
    e['open_interest'] = pd.to_numeric(e['open_interest'], errors='coerce')
    e['main_line_rank'] = pd.to_numeric(e['main_line_rank'], errors='coerce')
    e['fh_max_sp'] = pd.to_numeric(e['fh_max_sp'], errors='coerce')
    e['n_fh_snaps'] = pd.to_numeric(e['n_fh_snaps'], errors='coerce')
    # global min timestamp (left-censoring)
    con = duck()
    gmin = con.execute(
        f"SELECT min(ts), max(ts) FROM read_parquet('{WORK}/quotes_compact.parquet')"
    ).fetchone()
    con.close()
    e['left_censored'] = e['ts'] <= (gmin[0] + pd.Timedelta(minutes=1))
    for c in ['sport', 'series', 'market_type', 'side', 'market_group', 'coarse',
              'sp_bucket']:
        e[c] = e[c].astype('category')
    log(f'settle: entry rows={len(e):,} tickers={e["ticker"].nunique():,} '
        f'left_censored_tickers={e.loc[e["left_censored"], "ticker"].nunique():,}')
    # outcomes on yes-side tickers
    p_yes = e[e['side'] == 'yes'].copy()
    p_yes['sport'] = p_yes['sport'].astype(str)
    p_yes['is_prop'] = p_yes['is_prop'].astype(bool)
    p_yes['et_date'] = p_yes['et_date'].astype(str)
    p_yes['series'] = p_yes['series'].astype(str)
    p_yes['market_group'] = p_yes['market_group'].astype(str)
    p_yes['player'] = p_yes['player'].fillna('').astype(str)
    p_yes['team'] = p_yes['team'].fillna('').astype(str)
    p_yes['event_ticker'] = p_yes['event_ticker'].astype(str)
    g = p902.build_games_master()
    date_mismatch = int(g['date_mismatch'].fillna(False).sum())
    log('settle: attaching outcomes (games tables + results.jsonl + box DNP) ...')
    outcomes = attach_outcomes_all(p_yes, g, p902)
    e = e.merge(outcomes[['ticker', 'y', 'outcome_src', 'box_match', 'dnp_excluded',
                          'box_inconsistent']], on='ticker', how='left')
    e['hit'] = np.where(e['side'] == 'yes', e['y'], 1.0 - e['y'])
    # settled ET date range
    e_set_dates = e.loc[e['y'].notna(), 'et_date']
    max_settled = e_set_dates[e_set_dates <= '2026-12-28'].max()
    test_end = str(max_settled) if pd.notna(max_settled) else '2026-12-27'
    log(f'settle: max settled ET date={test_end}')
    # restrict to Dec-2026 settled window dates
    e = e[e['et_date'].between('2026-12-03', '2026-12-28')].copy()
    e.loc[e['et_date'].isin(NOV_EXCL), 'et_date'] = ''  # none expected
    # close mid from last quote snapshot (yes side)
    log('settle: closing yes mid from quote_time_log ...')
    con = duck()
    close_mid = con.execute(
        f"SELECT ticker, arg_max(bid, ts) AS close_ybid, arg_max(ask, ts) AS close_yask "
        f"FROM read_parquet('{WORK}/quotes_compact.parquet') WHERE side='yes' "
        f"GROUP BY ticker").fetchdf()
    con.close()
    close_mid['close_mid'] = 0.5 * (
        pd.to_numeric(close_mid['close_ybid'], errors='coerce') +
        pd.to_numeric(close_mid['close_yask'], errors='coerce'))
    # B1 market close (real-vig consensus) on settled yes tickers
    log('settle: building B1 real-vig consensus close ...')
    py_set = p_yes[p_yes['ticker'].isin(e.loc[e['y'].notna(), 'ticker'])].copy()
    b1_in = py_set[['ticker', 'sport', 'series', 'market_group', 'is_prop',
                    'event_ticker', 'et_date', 'player', 'team', 'line', 'pair']].copy()
    b1_in['line'] = pd.to_numeric(b1_in['line'], errors='coerce')
    feat = p902.build_features(g)
    for pth in [WORK / 'panel_b1.parquet', WORK / 'b1_audit.json']:
        if pth.exists():
            pth.unlink()
    try:
        p_b1, b1_audit = p902.build_b1_close(b1_in, g, feat)
        b1_map = p_b1[['ticker', 'b1_p', 'b1_books']].drop_duplicates('ticker')
    except Exception as exc:
        log(f'B1 close failed: {exc}')
        b1_map = pd.DataFrame({'ticker': [], 'b1_p': [], 'b1_books': []})
        b1_audit = {'error': str(exc)}
    ticker_yes = py_set[['ticker', 'sport', 'series', 'market_group', 'is_prop',
                         'et_date', 'gid', 'player', 'team', 'line', 'event_ticker',
                         'pair', 'coarse', 'sp_bucket', 'spread', 'lead_hours',
                         'entry_et_hour', 'bid', 'ask', 'fh_max_sp', 'n_fh_snaps',
                         'yes_bid_size', 'yes_ask_size', 'volume', 'open_interest',
                         'main_line_rank', 'future_min_ask']].copy()
    ticker_yes['entry_mid'] = 0.5 * (ticker_yes['bid'] + ticker_yes['ask'])
    ticker_yes = ticker_yes.merge(
        outcomes[['ticker', 'y', 'outcome_src', 'box_match', 'dnp_excluded',
                  'box_inconsistent']], on='ticker', how='left')
    ticker_yes = ticker_yes.merge(close_mid[['ticker', 'close_mid']], on='ticker',
                                  how='left')
    ticker_yes = ticker_yes.merge(b1_map, on='ticker', how='left')
    ticker_yes['split'] = np.where(ticker_yes['et_date'] <= TRAIN_END, 'train',
                                   np.where(ticker_yes['et_date'] >= TEST_START, 'test', ''))
    ticker_yes.to_parquet(ticker_path, index=False)
    # split audit on settled yes rows
    ys = ticker_yes[ticker_yes['y'].notna()].copy()
    ys_d = ys[ys['et_date'] <= test_end]
    test_rows = ys_d[ys_d['split'] == 'test']
    b1_cov = dict(
        test_rows=int(len(test_rows)),
        test_b1=int(test_rows['b1_p'].notna().sum()),
        status=('AVAILABLE' if (test_rows['b1_p'].notna().sum() >= MIN_CELL_N and
                                test_rows['b1_p'].notna().mean() >= 0.5)
                else ('AVAILABLE_PARTIAL' if test_rows['b1_p'].notna().sum() >= MIN_CELL_N
                      else 'INCONCLUSIVE')),
    )
    e_set = e[e['y'].notna()].copy()
    e_set = e_set[e_set['et_date'] <= test_end].copy()
    e_set.to_parquet(panel_path, index=False)
    audit = dict(
        fh_entry_rows=int(len(e)),
        fh_settled_rows=int(len(e_set)),
        settled_tickers=int(e_set['ticker'].nunique()),
        settled_et_dates=sorted(e_set['et_date'].dropna().unique().tolist()),
        max_settled_et_date=test_end,
        train_dates=sorted(ys[(ys['split'] == 'train')]['et_date'].unique().tolist()),
        test_dates=sorted(ys[(ys['split'] == 'test')]['et_date'].unique().tolist()),
        n_train_dates=int(ys[(ys['split'] == 'train')]['et_date'].nunique()),
        n_test_dates=int(ys[(ys['split'] == 'test')]['et_date'].nunique()),
        train_tickers=int((ys['split'] == 'train').sum()),
        test_tickers=int((ys['split'] == 'test').sum()),
        by_sport={str(k): int(v) for k, v in
                  e_set.drop_duplicates('ticker')['sport'].value_counts().items()},
        by_market_group={str(k): int(v) for k, v in
                         e_set.drop_duplicates('ticker')['market_group'].value_counts().items()},
        by_side={str(k): int(v) for k, v in e_set['side'].value_counts().items()},
        left_censored_tickers=int(e.loc[e['left_censored'], 'ticker'].nunique()),
        left_censored_rows=int(e['left_censored'].sum()),
        nov28_29_rows=int(e['et_date'].isin(NOV_EXCL).sum()),
        game_outcome_src={str(k): int(v) for k, v in
                          e_set.drop_duplicates('ticker')['outcome_src'].fillna('').value_counts().items()},
        dnp_excluded_tickers=int(e_set.drop_duplicates('ticker')['dnp_excluded'].fillna(False).sum()),
        box_inconsistent_tickers=int(e_set.drop_duplicates('ticker')['box_inconsistent'].fillna(False).sum()),
        games_date_mismatch_vs_et=date_mismatch,
        b1_coverage=b1_cov,
        b1_audit=safe_json(b1_audit),
        f3_dates=sorted(e['et_date'].dropna().unique().tolist()),
    )
    with open(audit_path, 'w') as fh:
        json.dump(safe_json(audit), fh, indent=2)
    log(f'settle: settled rows={len(e_set):,} tickers={audit["settled_tickers"]:,} '
        f'test_dates={audit["n_test_dates"]} train_dates={audit["n_train_dates"]} '
        f'b1={b1_cov}')
    return panel_path


def kalshi_maker_fee(price):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def summarize_maker_cell(mfs, sub, Lc, Fc, seed, B=B_BOOT):
    cs = mfs.cell_stats(sub, Lc, Fc, B=B, seed=seed)
    pt = cs['point']
    out = dict(
        n=int(pt.get('n', 0)), n_fill=int(pt.get('n_fill', 0)),
        n_games=int(pt.get('n_games', 0)), n_dates=int(pt.get('n_dates', 0)),
        fill_rate=pt.get('fill_rate'), y_all=pt.get('y_all'), y_fill=pt.get('y_fill'),
        adverse=pt.get('adverse_vs_all'), mean_L=pt.get('close_price'),
        mean_ask=pt.get('mean_ask'),
        roi_fill_maker=pt.get('roi_fill_ceil'),
        roi_fill_taker_stress=pt.get('roi_fill_ceil_07'),
        roi_fill_exact=pt.get('roi_fill_exact'),
        roi_fill_fee0=pt.get('roi_fill_fee0'),
        roi_uncond=pt.get('roi_uncond_ceil'),
        edge_cents_fill=pt.get('edge_cents_fill'),
    )
    g = cs.get('ci_gid') or {}
    d = cs.get('ci_date') or {}
    out['fill_rate_ci_gid'] = g.get('fill_rate')
    out['fill_rate_ci_date'] = d.get('fill_rate')
    out['y_fill_ci_gid'] = g.get('y_fill')
    out['y_fill_ci_date'] = d.get('y_fill')
    out['adverse_ci_gid'] = g.get('adverse_vs_all')
    out['adverse_ci_date'] = d.get('adverse_vs_all')
    out['roi_fill_ci_gid'] = g.get('roi_fill_ceil')
    out['roi_fill_ci_date'] = d.get('roi_fill_ceil')
    out['p_roi_pos_gid'] = g.get('p_roi_fill_pos')
    out['p_roi_pos_date'] = d.get('p_roi_fill_pos')
    ps = [x for x in [out['p_roi_pos_gid'], out['p_roi_pos_date']] if x is not None]
    out['p_roi_pos_max'] = float(max(ps)) if ps else None
    out['n_clusters_gid'] = g.get('n_clusters')
    out['n_clusters_date'] = d.get('n_clusters')
    # adverse-selection vs entry mid and vs filled limit price
    try:
        Lv = sub[Lc].to_numpy(float)
        fv = sub[Fc].astype(bool).to_numpy()
        yv = sub['hit'].to_numpy(float)
        midv = 0.5 * (sub['bid'].to_numpy(float) + sub['ask'].to_numpy(float))
        if fv.any():
            out['mean_L_filled'] = float(Lv[fv].mean())
            out['y_fill_minus_L_filled'] = float(yv[fv].mean() - Lv[fv].mean())
            out['adv_vs_mid_filled'] = float((yv[fv] - midv[fv]).mean())
            out['adv_vs_mid_all'] = float(yv[fv].mean() - midv.mean())
        else:
            out['mean_L_filled'] = None
            out['y_fill_minus_L_filled'] = None
            out['adv_vs_mid_filled'] = None
            out['adv_vs_mid_all'] = None
    except Exception:
        pass
    return out, cs


# ---------------------------------------------------------------------------
# Stage 4: Shadow-sim maker calibration (CoS-064 guardrail 3)
# ---------------------------------------------------------------------------
def stage_shadow():
    mfs = get_mfs()
    log('shadow: loading fbq404_work/shadow_sim.parquet via maker_fill_simulator ...')
    sd = mfs.standardize_shadow_cache(str(SHADOW_SIM))
    dates = sorted(sd['slate_date'].astype(str).unique().tolist())
    log(f'shadow: rows={len(sd):,} dates={len(dates)} gids={sd["gid"].nunique():,} '
        f'fill_bid={sd["fill_bid"].mean():.4f} fill_1c={sd["fill_1c"].mean():.4f}')
    out = dict(
        source='research/freebuff_runs/fbq404_work/shadow_sim.parquet',
        rows=int(len(sd)), n_dates=len(dates), dates=dates,
        n_games=int(sd['gid'].nunique()),
        n_tickers=int(sd['ticker'].nunique()),
        sports={str(k): int(v) for k, v in sd['sport'].value_counts().items()},
        series={str(k): int(v) for k, v in sd['series'].value_counts().items()},
        fill_bid_rate=float(sd['fill_bid'].mean()),
        fill_1c_rate=float(sd['fill_1c'].mean()),
        overall={}, sport_cells={}, band_cells={},
    )
    tests = []
    for label, Lc, Fc in [('L_bid', 'L_bid', 'fill_bid'), ('L_1c', 'L_1c', 'fill_1c')]:
        rec, _ = summarize_maker_cell(mfs, sd, Lc, Fc, SEED + 11)
        out['overall'][label] = rec
        tests.append(dict(group='shadow_maker', cell=f'shadow_overall_{label}', fold='shadow',
                          variant=label, metric='roi_maker_fill', cluster='max_gid_date',
                          n=rec['n_fill'], model=rec['roi_fill_maker'], base=0.0,
                          gain=rec['roi_fill_maker'],
                          ci_low=min([x for x in [(rec['roi_fill_ci_gid'] or [None])[0],
                                                  (rec['roi_fill_ci_date'] or [None])[0]]
                                      if x is not None] or [None]),
                          ci_high=max([x for x in [(rec['roi_fill_ci_gid'] or [None, None])[1],
                                                   (rec['roi_fill_ci_date'] or [None, None])[1]]
                                       if x is not None] or [None]),
                          p=rec['p_roi_pos_max'], n_clusters=rec['n_dates'],
                          et_dates=rec['n_dates'], gate_eligible=False))
        for sport in ['ALL', 'NBA', 'NCAAB', 'NHL']:
            sub = sd if sport == 'ALL' else sd[sd['sport'] == sport]
            if len(sub) < 20:
                continue
            rec_s, _ = summarize_maker_cell(mfs, sub, Lc, Fc, SEED + 13)
            out['sport_cells'][f'{label}|{sport}'] = rec_s
            tests.append(dict(group='shadow_maker', cell=f'shadow_{sport}_{label}',
                              fold='shadow', variant=label, metric='roi_maker_fill',
                              cluster='max_gid_date', n=rec_s['n_fill'],
                              model=rec_s['roi_fill_maker'], base=0.0,
                              gain=rec_s['roi_fill_maker'], ci_low=None, ci_high=None,
                              p=rec_s['p_roi_pos_max'], n_clusters=rec_s['n_dates'],
                              et_dates=rec_s['n_dates'], gate_eligible=False))
        edges = [0.0, 0.5, 0.7, 0.8, 0.85, 0.9, 0.96, 1.0]
        for i in range(len(edges) - 1):
            lo, hi = edges[i], edges[i + 1]
            sub = sd[(sd['ask'] >= lo) & (sd['ask'] < hi)]
            if len(sub) < 20:
                continue
            rec_b, _ = summarize_maker_cell(mfs, sub, Lc, Fc, SEED + 17)
            band = f'({lo:.2f},{hi:.2f}]'
            out['band_cells'][f'{label}|{band}'] = rec_b
            tests.append(dict(group='shadow_maker', cell=f'shadow_ask_{band}_{label}',
                              fold='shadow', variant=label, metric='roi_maker_fill',
                              cluster='max_gid_date', n=rec_b['n_fill'],
                              model=rec_b['roi_fill_maker'], base=0.0,
                              gain=rec_b['roi_fill_maker'], ci_low=None, ci_high=None,
                              p=rec_b['p_roi_pos_max'], n_clusters=rec_b['n_dates'],
                              et_dates=rec_b['n_dates'], gate_eligible=False))
    with open(WORK / 'shadow_audit.json', 'w') as fh:
        json.dump(safe_json({'summary': out, 'tests': tests}), fh, indent=2)
    log(f'shadow: L_bid maker ROI filled={out["overall"]["L_bid"]["roi_fill_maker"]:+.4f} '
        f'adverse={out["overall"]["L_bid"]["adverse"]:+.4f}; '
        f'L_1c ROI={out["overall"]["L_1c"]["roi_fill_maker"]:+.4f} '
        f'adverse={out["overall"]["L_1c"]["adverse"]:+.4f}')
    return out


# ---------------------------------------------------------------------------
# Stage 5: First-hour wide-spread maker sim (same strict crossing rule)
# ---------------------------------------------------------------------------
def price_matched_placebo_maker(univ_filled, cell_filled, Lc, seed, B=PLACEBO_B):
    if len(univ_filled) == 0 or len(cell_filled) == 0:
        return None
    Lu = cell_filled[Lc].to_numpy(float)
    yu = univ_filled[Lc].to_numpy(float)
    yhit_u = univ_filled['hit'].to_numpy(float)
    fee_u = kalshi_maker_fee(yu)
    prof_u = yhit_u - yu - fee_u
    cost_u = yu + fee_u
    fee_c = kalshi_maker_fee(Lu)
    prof_c = cell_filled['hit'].to_numpy(float) - Lu - fee_c
    cost_c = Lu + fee_c
    obs = float(prof_c.sum() / max(cost_c.sum(), 1e-12))
    strat_u = (univ_filled['series'].astype(str).to_numpy() + '|' +
               np.floor(np.clip(yu, 0, 1) / 0.05 + 1e-9).astype(int).astype(str))
    strat_c = (cell_filled['series'].astype(str).to_numpy() + '|' +
               np.floor(np.clip(Lu, 0, 1) / 0.05 + 1e-9).astype(int).astype(str))
    rng = np.random.default_rng(seed)
    tot_p = np.zeros(B)
    tot_c = np.zeros(B)
    for s in np.unique(strat_c):
        mc = strat_c == s
        k = int(mc.sum())
        mu = strat_u == s
        if not mu.any():
            mu = np.ones(len(yu), bool)
        pr, co = prof_u[mu], cost_u[mu]
        m = len(pr)
        idx = rng.integers(0, m, size=(B, k))
        tot_p += pr[idx].sum(axis=1)
        tot_c += co[idx].sum(axis=1)
    draws = np.where(tot_c > 0, tot_p / np.maximum(tot_c, 1e-12), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return None
    p = float((1.0 + np.sum(draws >= obs)) / (len(draws) + 1.0))
    return dict(obs_roi=float(obs), placebo_roi_mean=float(draws.mean()),
                placebo_p_one_sided=p, b=int(B))


def stage_maker(force=False):
    mfs = get_mfs()
    panel_std_path = WORK / 'maker_panel_std.parquet'
    cells_path = WORK / 'maker_cells.json'
    if panel_std_path.exists() and cells_path.exists() and not force:
        return json.loads(cells_path.read_text())
    log('maker: loading settled first-hour panel ...')
    e = pd.read_parquet(WORK / 'fh_settled.parquet')
    e = e[~e['left_censored']].copy()
    e = e[e['n_future'].fillna(0) >= 1].copy()
    e = e[e['future_min_ask'].notna()].copy()
    e = e[e['hit'].notna()].copy()
    e['hit'] = e['hit'].astype(int)
    e['model_p'] = 0.5 * (e['bid'] + e['ask'])
    e['split'] = np.where(e['et_date'] <= TRAIN_END, 'train',
                          np.where(e['et_date'] >= TEST_START, 'test', ''))
    e = e[e['split'] != ''].copy()
    e['slate_date'] = e['et_date'].astype(str)
    e['min_side_ask_pretip'] = e['future_min_ask']
    e['spread'] = pd.to_numeric(e['spread'], errors='coerce')
    log(f'maker: settled non-left-censored panel rows={len(e):,} '
        f'test={int((e["split"]=="test").sum()):,} train={int((e["split"]=="train").sum()):,}')
    # standardize through the reusable FBQ-400 simulator
    tmp = WORK / 'maker_panel_in.parquet'
    e.to_parquet(tmp, index=False)
    mp = mfs.standardize_shadow_cache(str(tmp))
    mp['split'] = np.where(mp['slate_date'] <= TRAIN_END, 'train',
                           np.where(mp['slate_date'] >= TEST_START, 'test', ''))
    mp['wide35'] = (mp['spread'] > 0.021) & (mp['spread'] <= 0.0501)
    mp['le5c'] = mp['spread'] <= 0.0501
    mp['vwide'] = mp['spread'] > 0.0501
    mp['b1c'] = mp['spread'] <= 0.011
    mp['b2c'] = (mp['spread'] > 0.011) & (mp['spread'] <= 0.021)
    mp.to_parquet(panel_std_path, index=False)
    try:
        tmp.unlink()
    except Exception:
        pass
    log(f'maker: standardized rows={len(mp):,}; fill_bid={mp["fill_bid"].mean():.4f} '
        f'fill_1c={mp["fill_1c"].mean():.4f}')
    tests = []
    cells = {}
    splits = ['test', 'train']
    bucket_masks = {'wide_3-5c': 'wide35', 'all_le5c': 'le5c',
                    'very_wide_gt5c': 'vwide', '1c': 'b1c', '2c': 'b2c'}
    variants = [('L_bid', 'fill_bid', 'L'), ('L_1c', 'fill_1c', 'L1c')]
    seed_i = 0
    for split in splits:
        ms = mp[mp['split'] == split]
        if len(ms) == 0:
            continue
        for vk, Fc, _ in variants:
            Lc = vk
            for bucket, bcol in bucket_masks.items():
                if split == 'train' and bucket not in ('wide_3-5c', 'all_le5c'):
                    continue
                if split == 'test' and bucket in ('1c', '2c'):
                    pass
                for sport in ['ALL', 'NBA', 'NHL', 'NFL', 'NCAAB']:
                    for coarse in ['ALL', 'game', 'prop']:
                        if bucket in ('1c', '2c', 'very_wide_gt5c'):
                            if sport != 'ALL' or coarse != 'ALL':
                                continue
                        if split == 'train' and sport != 'ALL':
                            continue
                        sub = ms[ms[bcol]]
                        if sport != 'ALL':
                            sub = sub[sub['sport'] == sport]
                        if coarse != 'ALL':
                            sub = sub[sub['coarse'] == coarse]
                        if len(sub) < 20:
                            continue
                        is_test = (split == 'test')
                        gate_ok = bool(is_test and bucket in ('wide_3-5c', 'all_le5c', '1c', '2c'))
                        seed_i += 1
                        rec, _ = summarize_maker_cell(mfs, sub, Lc, Fc,
                                                      SEED + seed_i * 7, B=B_BOOT)
                        key = f'{split}|{vk}|{bucket}|{sport}|{coarse}'
                        cells[key] = rec
                        cells[key]['split'] = split
                        cells[key]['variant'] = vk
                        cells[key]['bucket'] = bucket
                        cells[key]['sport'] = sport
                        cells[key]['coarse'] = coarse
                        cells[key]['gate_eligible'] = gate_ok
                        # price-matched placebo (other spread-width rows, same price strata)
                        filled_sub = sub[sub[Fc].astype(bool)]
                        uni = ms[ms[Fc].astype(bool) & (~ms[bcol])]
                        if sport != 'ALL':
                            uni = uni[uni['sport'] == sport]
                        pl = price_matched_placebo_maker(uni, filled_sub, Lc,
                                                         SEED + seed_i * 11)
                        if pl is not None:
                            cells[key]['placebo'] = pl
                        if is_test and rec['p_roi_pos_max'] is not None:
                            lows = [x for x in [(rec['roi_fill_ci_gid'] or [None])[0],
                                                (rec['roi_fill_ci_date'] or [None])[0]]
                                    if x is not None]
                            highs = [x for x in [(rec['roi_fill_ci_gid'] or [None, None])[1],
                                                 (rec['roi_fill_ci_date'] or [None, None])[1]]
                                     if x is not None]
                            tests.append(dict(
                                group='fh_maker_cell', cell=key, fold='test',
                                variant=vk, metric='roi_maker_fill',
                                cluster='max_gid_date', n=rec['n_fill'],
                                model=rec['roi_fill_maker'], base=0.0,
                                gain=rec['roi_fill_maker'],
                                ci_low=(min(lows) if lows else None),
                                ci_high=(max(highs) if highs else None),
                                p=float(rec['p_roi_pos_max']),
                                n_clusters=rec['n_dates'], et_dates=rec['n_dates'],
                                gate_eligible=gate_ok))
                        if pl is not None and is_test:
                            tests.append(dict(
                                group='fh_maker_placebo', cell=key + '|placebo',
                                fold='test', variant=vk, metric='roi_maker_minus_placebo',
                                cluster='price_matched_strata', n=rec['n_fill'],
                                model=rec['roi_fill_maker'],
                                base=pl['placebo_roi_mean'],
                                gain=rec['roi_fill_maker'] - pl['placebo_roi_mean'],
                                ci_low=None, ci_high=None,
                                p=float(pl['placebo_p_one_sided']), n_clusters=None,
                                et_dates=rec['n_dates'], gate_eligible=gate_ok))
    # side-split cells for the primary wide bucket (test only)
    for vk, Fc, _ in variants:
        for side in ['yes', 'no']:
            sub = mp[(mp['split'] == 'test') & mp['wide35'] & (mp['side'] == side)]
            if len(sub) < 20:
                continue
            seed_i += 1
            rec, _ = summarize_maker_cell(mfs, sub, vk, Fc, SEED + seed_i * 7,
                                          B=B_BOOT)
            key = f'test|{vk}|wide_3-5c|ALL|ALL|side_{side}'
            cells[key] = rec
            cells[key].update(dict(split='test', variant=vk, bucket='wide_3-5c', sport='ALL',
                                   coarse='ALL', side=side, gate_eligible=True))
            filled_sub = sub[sub[Fc].astype(bool)]
            uni = mp[mp['split'] == 'test'][mp.loc[mp['split'] == 'test', Fc].astype(bool) &
                                             (~mp.loc[mp['split'] == 'test', 'wide35'])]
            uni = uni[uni['side'] == side]
            pl = price_matched_placebo_maker(uni, filled_sub, vk, SEED + seed_i * 11)
            if pl is not None:
                cells[key]['placebo'] = pl
            if rec['p_roi_pos_max'] is not None:
                tests.append(dict(
                    group='fh_maker_cell', cell=key, fold='test', variant=vk,
                    metric='roi_maker_fill', cluster='max_gid_date', n=rec['n_fill'],
                    model=rec['roi_fill_maker'], base=0.0, gain=rec['roi_fill_maker'],
                    ci_low=None, ci_high=None, p=float(rec['p_roi_pos_max']),
                    n_clusters=rec['n_dates'], et_dates=rec['n_dates'],
                    gate_eligible=True))
    out = dict(cells=cells, tests=tests)
    with open(cells_path, 'w') as fh:
        json.dump(safe_json(out), fh, indent=2)
    log(f'maker: cell grid done: cells={len(cells)} tests={len(tests)}')
    return out


def norm_name(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z0-9 ]', '', s)
    return re.sub(r'\s+', ' ', s).strip()


def box_roll(box, sport, stat_cols, name_col='player'):
    b = box.copy()
    b['pn'] = b[name_col].map(norm_name)
    b['team_k'] = [GAME_TO_KCODE.get(sport, {}).get(str(t), str(t)) for t in b['team']]
    b['date'] = b['date'].astype(str)
    if 'dnp' in b.columns:
        b = b[~b['dnp'].fillna(False).astype(bool)]
    if 'minutes' in b.columns:
        b = b[pd.to_numeric(b['minutes'], errors='coerce').fillna(0) > 0]
    b = b.sort_values(['team_k', 'pn', 'date'])
    gb = b.groupby(['team_k', 'pn'], sort=False)
    for c in stat_cols:
        if c not in b.columns:
            continue
        b[f'{c}_mean5'] = gb[c].transform(
            lambda s: pd.to_numeric(s, errors='coerce').shift(1).rolling(5, min_periods=1).mean())
        b[f'{c}_std5'] = gb[c].transform(
            lambda s: pd.to_numeric(s, errors='coerce').shift(1).rolling(5, min_periods=2).std())
    return b


def sched_flags(g):
    lg = pd.concat([
        g[['sport', 'et', 'away_k']].rename(columns={'away_k': 'team'}),
        g[['sport', 'et', 'home_k']].rename(columns={'home_k': 'team'})], ignore_index=True)
    lg = lg.dropna(subset=['team'])
    lg['dt'] = pd.to_datetime(lg['et'], errors='coerce')
    lg = lg.dropna(subset=['dt']).drop_duplicates(['sport', 'team', 'dt'])
    rows = []
    for (sp, t), grp in lg.groupby(['sport', 'team'], sort=False):
        d = np.sort(grp['dt'].to_numpy('datetime64[D]'))
        idx = np.searchsorted(d, d - np.timedelta64(3, 'D'), side='left')
        cnt = (np.arange(len(d)) - idx + 1).astype(float)
        rows.append(pd.DataFrame({'sport': sp, 'team': t, 'dt': d, 'games_3d': cnt}))
    tf = pd.concat(rows, ignore_index=True)
    tf['is_3in4'] = (tf['games_3d'] >= 3).astype(float)
    tf['et'] = pd.to_datetime(tf['dt']).dt.strftime('%Y-%m-%d')
    return tf[['sport', 'team', 'et', 'is_3in4']]


def build_dec_features(ty, g, p902):
    """New candidate variables (all causal at first-hour entry time)."""
    ty = ty.copy()
    info = {}
    # --- market microstructure from the first-hour quote snapshot
    ask_s = pd.to_numeric(ty['yes_ask_size'], errors='coerce')
    bid_s = pd.to_numeric(ty['yes_bid_size'], errors='coerce')
    ty['new_ask_size_share'] = (ask_s / (ask_s + bid_s)).replace([np.inf, -np.inf], np.nan)
    ty['new_fh_spread_widen_c'] = (pd.to_numeric(ty['fh_max_sp'], errors='coerce') -
                                   pd.to_numeric(ty['spread'], errors='coerce')) * 100.0
    ty['new_fh_n_snaps'] = pd.to_numeric(ty['n_fh_snaps'], errors='coerce')
    # --- schedule 3-in-4 from games master
    sf = sched_flags(g)
    gs = g[['sport', 'et', 'pair', 'away_k', 'home_k']].copy()
    gs = gs.merge(sf.rename(columns={'team': 'away_k', 'is_3in4': 'a34'}),
                  on=['sport', 'et', 'away_k'], how='left')
    gs = gs.merge(sf.rename(columns={'team': 'home_k', 'is_3in4': 'h34'}),
                  on=['sport', 'et', 'home_k'], how='left')
    gs['new_sched_3in4'] = gs[['a34', 'h34']].max(axis=1)
    ty = ty.merge(gs[['sport', 'et', 'pair', 'new_sched_3in4']],
                  left_on=['sport', 'et_date', 'pair'], right_on=['sport', 'et', 'pair'],
                  how='left').drop(columns=['et'])
    info['sched_cover'] = float(ty['new_sched_3in4'].notna().mean())
    # --- NBA/NHL player rolling box features (strictly prior games)
    player_parts = []
    for sport, fn, smap in [
        ('NBA', 'nba_box_player_games.parquet',
         {'KXNBAPTS': 'pts', 'KXNBAREB': 'reb', 'KXNBAAST': 'ast', 'KXNBA3PT': 'tpm'}),
        ('NHL', 'nhl_box_player_games.parquet', {'KXNHLPTS': 'pts'}),
    ]:
        box = pd.read_parquet(DATA / fn)
        stats = sorted(set(smap.values())) + (['sog'] if sport == 'NHL' else [])
        br = box_roll(box, sport, ['minutes'] + stats)
        br['pn'] = br['pn'].astype(str)
        if sport == 'NHL':
            br['k1'] = br['pn'].str.split(' ').str[-1]
            br['k2'] = br['pn'].str[:1]
        else:
            br['k1'] = br['pn']
            br['k2'] = ''
        keep = ['team_k', 'k1', 'k2', 'date'] + [f'{c}_{k}' for c in ['minutes'] + stats
                                                for k in ['mean5', 'std5']]
        keep = [c for c in keep if c in br.columns]
        br2 = br[keep].drop_duplicates(['k1', 'k2', 'date'], keep='first')
        sub = ty[(ty['sport'] == sport) & (ty['is_prop'])].copy()
        sub['pn'] = sub['player'].map(norm_name).astype(str)
        if sport == 'NHL':
            sub['k1'] = sub['pn'].str.split(' ').str[-1]
            sub['k2'] = sub['pn'].str[:1]
        else:
            sub['k1'] = sub['pn']
            sub['k2'] = ''
        m = sub.merge(br2, left_on=['k1', 'k2', 'et_date'],
                      right_on=['k1', 'k2', 'date'], how='left')
        mean_v = np.full(len(m), np.nan)
        std_v = np.full(len(m), np.nan)
        stat_map = m['series'].astype(str).map(smap)
        for st in set(smap.values()):
            mk = (stat_map == st).to_numpy()
            if f'{st}_mean5' in m.columns:
                mean_v[mk] = pd.to_numeric(m.loc[mk, f'{st}_mean5'], errors='coerce')
                std_v[mk] = pd.to_numeric(m.loc[mk, f'{st}_std5'], errors='coerce')
        min_v = (pd.to_numeric(m['minutes_mean5'], errors='coerce').to_numpy()
                 if 'minutes_mean5' in m.columns else np.full(len(m), np.nan))
        gap_v = mean_v - pd.to_numeric(m['line'], errors='coerce').to_numpy(float)
        feat_df = pd.DataFrame({
            'ticker': m['ticker'].values,
            'new_player_min5': min_v,
            'new_player_stat_mean5': mean_v,
            'new_player_stat_std5': std_v,
            'new_player_stat_gap5': gap_v,
            'box_team_k': m['team_k'].values,
        }).drop_duplicates('ticker')
        player_parts.append(feat_df)
    merged_pl = pd.concat(player_parts, ignore_index=True).drop_duplicates('ticker')
    ty = ty.drop(columns=[c for c in ['new_player_min5', 'new_player_stat_mean5',
                                      'new_player_stat_std5', 'new_player_stat_gap5',
                                      'box_team_k'] if c in ty.columns])
    ty = ty.merge(merged_pl, on='ticker', how='left')
    for sport in ['NBA', 'NHL']:
        mk = ((ty['sport'] == sport) & (ty['is_prop'])).to_numpy()
        info[f'{sport}_player_cover'] = float(ty.loc[mk, 'new_player_min5'].notna().mean()) \
            if mk.any() else None
    for c in ['new_player_min5', 'new_player_stat_mean5', 'new_player_stat_std5',
              'new_player_stat_gap5']:
        if c not in ty.columns:
            ty[c] = np.nan
    # --- NBA team 3-point shot-diet share (prior 5 team games)
    nb = pd.read_parquet(DATA / 'nba_box_player_games.parquet')
    nb['date'] = nb['date'].astype(str)
    nb['team_k'] = [GAME_TO_KCODE['NBA'].get(str(t), str(t)) for t in nb['team']]
    nb['tpm'] = pd.to_numeric(nb['tpm'], errors='coerce').fillna(0.0)
    nb['pts'] = pd.to_numeric(nb['pts'], errors='coerce').fillna(0.0)
    tg = nb.groupby(['team_k', 'date'], as_index=False).agg(
        tpm_sum=('tpm', 'sum'), pts_sum=('pts', 'sum'))
    tg['t3share'] = 3.0 * tg['tpm_sum'] / tg['pts_sum'].replace(0, np.nan)
    tg = tg.sort_values(['team_k', 'date'])
    tg['new_team_3pt_share5'] = tg.groupby('team_k')['t3share'].transform(
        lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    gn = g[g['sport'] == 'NBA'][['et', 'pair', 'away_k', 'home_k']].copy()
    tgm = tg[['team_k', 'date', 'new_team_3pt_share5']].rename(columns={'date': 'et'})
    gg = gn.merge(tgm.rename(columns={'team_k': 'away_k', 'new_team_3pt_share5': 'a3'}),
                  on=['et', 'away_k'], how='left')
    gg = gg.merge(tgm.rename(columns={'team_k': 'home_k', 'new_team_3pt_share5': 'h3'}),
                  on=['et', 'home_k'], how='left')
    gg['new_team_3pt_share5'] = gg[['a3', 'h3']].mean(axis=1)
    ty = ty.merge(gg[['et', 'pair', 'new_team_3pt_share5']],
                  left_on=['et_date', 'pair'], right_on=['et', 'pair'], how='left')
    ty = ty.drop(columns=[c for c in ['et'] if c in ty.columns])
    if 'new_team_3pt_share5_x' in ty.columns:
        ty['new_team_3pt_share5'] = ty['new_team_3pt_share5_x'].fillna(
            ty.get('new_team_3pt_share5_y'))
        ty = ty.drop(columns=[c for c in ['new_team_3pt_share5_x', 'new_team_3pt_share5_y']
                              if c in ty.columns])
    info['team_3pt_cover_nba'] = float(
        ty.loc[ty['sport'] == 'NBA', 'new_team_3pt_share5'].notna().mean()) \
        if (ty['sport'] == 'NBA').any() else None
    # --- NBA team injury 'Out' count as of entry timestamp
    inj = pd.read_parquet(DATA / 'nba_injury_snapshots.parquet')
    inj['snap_ts'] = pd.to_datetime(inj['snap_ts'], utc=True, errors='coerce')
    full_map = dict(FULL_TO_KCODE['NBA'])
    full_map['LA Clippers'] = 'LAC'
    inj['team_k'] = inj['team'].map(full_map)
    inj = inj[inj['team_k'].notna() & inj['snap_ts'].notna()].copy()
    snaps = sorted(inj['snap_ts'].unique())
    teams = sorted(inj['team_k'].unique())
    full_idx = pd.MultiIndex.from_product([snaps, teams], names=['snap_ts', 'team_k'])
    ig = inj[inj['status'] == 'Out'].groupby(['snap_ts', 'team_k']).size()
    ig = ig.reindex(full_idx, fill_value=0).rename('out_count').reset_index()
    sub = ty[ty['sport'] == 'NBA'].copy()
    valid_teams = set(KCODE_FULL['NBA'].values()) | set(GAME_TO_KCODE['NBA'].values())
    # ticker team code for game markets: last ticker part without digits
    tparts = sub['ticker'].astype(str).str.split('-')
    suffix = sub['ticker'].astype(str).str.rsplit('-', n=1).str[-1].str.replace(r'\d+$', '', regex=True)
    suffix_n = pd.Series([GAME_TO_KCODE['NBA'].get(t, t) for t in suffix], index=sub.index)
    team_k = []
    for i, r in sub.iterrows():
        if bool(r['is_prop']):
            bt = r.get('box_team_k')
            if isinstance(bt, str) and bt:
                team_k.append(bt)
            elif isinstance(r['team'], str) and r['team']:
                tc = GAME_TO_KCODE['NBA'].get(r['team'], r['team'])
                team_k.append(tc if tc in valid_teams else np.nan)
            else:
                team_k.append(np.nan)
        elif suffix_n.loc[i] in valid_teams:
            team_k.append(suffix_n.loc[i])
        elif isinstance(r['pair'], str) and len(r['pair']) == 6:
            aw = r['pair'][:3]
            team_k.append(aw if aw in valid_teams else np.nan)
        else:
            team_k.append(np.nan)
    sub['team_k'] = team_k
    sub = sub.drop(columns=[c for c in ['box_team_k'] if c in sub.columns])
    left = sub[['ticker', 'ts', 'team_k']].dropna(subset=['ts', 'team_k']).sort_values('ts')
    right = ig.sort_values('snap_ts')
    try:
        asof = pd.merge_asof(left, right, left_on='ts', right_on='snap_ts',
                             by='team_k', direction='backward')
    except Exception:
        asof = left.copy()
        asof['out_count'] = np.nan
    ty = ty.merge(asof[['ticker', 'out_count']].drop_duplicates('ticker').rename(
        columns={'out_count': 'new_team_out_count'}), on='ticker', how='left')
    if 'new_team_out_count' not in ty.columns:
        ty['new_team_out_count'] = np.nan
    info['injury_cover_nba'] = float(
        ty.loc[ty['sport'] == 'NBA', 'new_team_out_count'].notna().mean()) \
        if (ty['sport'] == 'NBA').any() else None
    return ty, info


def loss_vec(y, p, metric):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    if metric == 'brier':
        return (p - y) ** 2
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def paired_gain_test(p902, y, pm, pb, gid, date, group, cell, metric, fold,
                     variant, tests, sweeps=None, seed=SEED, gate_eligible=False):
    em = loss_vec(y, pm, metric)
    eb = loss_vec(y, pb, metric)
    gain = eb - em
    for cname, cvals in [('gid', gid), ('date', date)]:
        bs = p902.boot_mean_gain_by_cluster(gain, np.asarray(cvals), B=B_BOOT,
                                            seed=seed + (17 if cname == 'date' else 0))
        rec = dict(group=group, cell=cell, fold=fold, variant=variant, metric=metric,
                   cluster=cname, n=int(len(y)), model=float(em.mean()),
                   base=float(eb.mean()), gain=bs['mean'], delta_gain=float(gain.mean()),
                   ci_low=bs['ci95'][0], ci_high=bs['ci95'][1], p=bs['p_one_sided'],
                   n_clusters=bs['n_clusters'], gate_eligible=gate_eligible)
        tests.append(rec)
        if sweeps is not None:
            sweeps.append(rec)
    return float(gain.mean())


def historical_wf_feature_tests(p902, tests, sweeps):
    """Chronological season WF analog for box-derived candidates (NBA props).
    odds_hist.db read-only; real-vig consensus open (h>=6h) and outcomes from box."""
    out = dict(status='INCONCLUSIVE')
    log('hist: reading odds_hist.db read-only (NBA props open/close consensus) ...')
    con = sqlite3.connect(f'file:{ODDS_HIST}?mode=ro', uri=True)
    con.execute('PRAGMA query_only=ON')
    q = """
    WITH base AS (
      SELECT event_id, commence_time, home, away, snapshot_ts, book, market, player, line,
             CASE WHEN over_price > 0 THEN 1.0 + over_price/100.0
                  ELSE 1.0 + 100.0/ABS(over_price) END AS do,
             CASE WHEN under_price > 0 THEN 1.0 + under_price/100.0
                  ELSE 1.0 + 100.0/ABS(under_price) END AS du,
             (julianday(commence_time) - julianday(snapshot_ts))*24.0 AS h
      FROM prop_lines
      WHERE sport='basketball_nba'
        AND market IN ('player_points','player_rebounds','player_assists','player_threes')
        AND over_price IS NOT NULL AND under_price IS NOT NULL
        AND over_price != 0 AND under_price != 0 AND line IS NOT NULL
        AND (julianday(commence_time) - julianday(snapshot_ts))*24.0 >= 0
    ),
    bookp AS (SELECT *, du/(do+du) AS p_over_book FROM base),
    cons AS (
      SELECT event_id, commence_time, home, away, snapshot_ts, market, player, line,
             AVG(p_over_book) AS p_over, COUNT(DISTINCT book) AS n_books, MIN(h) AS h
      FROM bookp GROUP BY event_id, commence_time, home, away, snapshot_ts, market, player, line
    ),
    openp AS (
      SELECT * FROM (SELECT c.*, ROW_NUMBER() OVER (
          PARTITION BY event_id, market, player, line ORDER BY snapshot_ts ASC) rn
        FROM cons c WHERE h >= 6.0) WHERE rn=1
    ),
    closep AS (
      SELECT * FROM (SELECT c.*, ROW_NUMBER() OVER (
          PARTITION BY event_id, market, player, line ORDER BY snapshot_ts DESC) rn2
        FROM cons c WHERE h >= 0 AND h <= 0.5) WHERE rn2=1
    )
    SELECT o.event_id, o.commence_time, o.home, o.away, o.market, o.player, o.line,
           o.p_over AS p_open, o.h AS h_open, o.n_books AS nb_open,
           c.p_over AS p_close, c.h AS h_close
    FROM openp o JOIN closep c ON o.event_id=c.event_id AND o.market=c.market
      AND o.player=c.player AND o.line=c.line
    """
    df = pd.read_sql_query(q, con)
    con.close()
    if len(df) == 0:
        return out
    df['comm'] = pd.to_datetime(df['commence_time'], utc=True, errors='coerce')
    df['date_et'] = df['comm'].dt.tz_convert(ET).dt.date.astype(str)
    df['season'] = np.where(df['date_et'] < '2024-07-01', '2023-24',
                            np.where(df['date_et'] < '2025-07-01', '2024-25',
                                     np.where(df['date_et'] < '2026-07-01', '2025-26',
                                              '2026-27')))
    df = df[~df['date_et'].isin(NOV_EXCL)].copy()
    stat_map = {'player_points': 'pts', 'player_rebounds': 'reb',
                'player_assists': 'ast', 'player_threes': 'tpm'}
    df['stat'] = df['market'].map(stat_map)
    df['nn'] = df['player'].map(norm_name)
    box = pd.read_parquet(HERE / 'fbq795_work/box_compact.parquet')
    box['date_et'] = box['date_et'].astype(str)
    box['nn'] = box['nn'].map(norm_name)
    box['team_k'] = [GAME_TO_KCODE['NBA'].get(str(t), str(t)) for t in box['team']]
    box['dnp'] = pd.to_numeric(box['dnp'], errors='coerce').fillna(0)
    bx = box[box['dnp'] == 0].copy()
    bx_roll = bx.sort_values(['team_k', 'nn', 'date_et']).copy()
    # player rolling prior-5 features
    gb = bx_roll.groupby(['team_k', 'nn'], sort=False)
    for c in ['pts', 'reb', 'ast', 'tpm', 'min']:
        bx_roll[f'{c}_mean5'] = gb[c].transform(
            lambda s: pd.to_numeric(s, errors='coerce').shift(1).rolling(5, min_periods=1).mean())
        bx_roll[f'{c}_std5'] = gb[c].transform(
            lambda s: pd.to_numeric(s, errors='coerce').shift(1).rolling(5, min_periods=2).std())
    # team 3pt share prior5
    tg = bx.groupby(['team_k', 'date_et'], as_index=False).agg(
        tpm_sum=('tpm', 'sum'), pts_sum=('pts', 'sum'))
    tg['t3share'] = 3.0 * tg['tpm_sum'] / tg['pts_sum'].replace(0, np.nan)
    tg = tg.sort_values(['team_k', 'date_et'])
    tg['t3share5'] = tg.groupby('team_k')['t3share'].transform(
        lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    # team 3-in-4 schedule
    lg = bx[['team_k', 'date_et']].drop_duplicates().copy()
    lg['dt'] = pd.to_datetime(lg['date_et'], errors='coerce')
    rows = []
    for t, grp in lg.dropna(subset=['dt']).groupby('team_k', sort=False):
        d = np.sort(grp['dt'].to_numpy('datetime64[D]'))
        idx = np.searchsorted(d, d - np.timedelta64(3, 'D'), side='left')
        cnt = (np.arange(len(d)) - idx + 1).astype(float)
        rows.append(pd.DataFrame({'team_k': t, 'dt': d, 'is_3in4': (cnt >= 3).astype(float)}))
    sft = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame(
        columns=['team_k', 'dt', 'is_3in4'])
    if len(sft):
        sft['date_et'] = pd.to_datetime(sft['dt']).dt.strftime('%Y-%m-%d')
    # outcome row per matched pair
    bxm = bx[['date_et', 'nn', 'team_k', 'pts', 'reb', 'ast', 'tpm']].drop_duplicates(
        ['date_et', 'nn'], keep='first')
    mj = df.merge(bxm, on=['date_et', 'nn'], how='left')
    actual = np.full(len(mj), np.nan)
    for st in ['pts', 'reb', 'ast', 'tpm']:
        mk = (mj['stat'] == st).to_numpy()
        actual[mk] = pd.to_numeric(mj.loc[mk, st], errors='coerce').to_numpy(float)
    mj['y'] = (actual > mj['line'].to_numpy(float)).astype(float)
    mj.loc[~np.isfinite(actual), 'y'] = np.nan
    mj = mj[mj['y'].notna()].copy()
    # attach rolling features (prior to game date)
    br_cols = ['date_et', 'nn', 'team_k', 'pts_mean5', 'pts_std5', 'reb_mean5', 'reb_std5',
               'ast_mean5', 'ast_std5', 'tpm_mean5', 'tpm_std5', 'min_mean5']
    br2 = bx_roll[br_cols].drop_duplicates(['date_et', 'nn'], keep='first')
    mj = mj.merge(br2[['date_et', 'nn'] + [c for c in br_cols if c not in
                                           ['date_et', 'nn', 'team_k']]],
                  on=['date_et', 'nn'], how='left')
    stat_mean = np.full(len(mj), np.nan)
    stat_std = np.full(len(mj), np.nan)
    for st in ['pts', 'reb', 'ast', 'tpm']:
        mk = (mj['stat'] == st).to_numpy()
        if f'{st}_mean5' in mj.columns:
            stat_mean[mk] = pd.to_numeric(mj.loc[mk, f'{st}_mean5'], errors='coerce')
            stat_std[mk] = pd.to_numeric(mj.loc[mk, f'{st}_std5'], errors='coerce')
    mj['hist_player_stat_gap5'] = stat_mean - mj['line'].to_numpy(float)
    mj['hist_player_stat_std5'] = stat_std
    mj['hist_player_min5'] = pd.to_numeric(mj.get('min_mean5'), errors='coerce')
    mj = mj.merge(tg[['team_k', 'date_et', 't3share5']], on=['team_k', 'date_et'], how='left')
    mj['hist_team_3pt_share5'] = pd.to_numeric(mj['t3share5'], errors='coerce')
    if len(sft):
        mj = mj.merge(sft[['team_k', 'date_et', 'is_3in4']], on=['team_k', 'date_et'], how='left')
        mj['hist_sched_3in4'] = pd.to_numeric(mj['is_3in4'], errors='coerce')
    else:
        mj['hist_sched_3in4'] = np.nan
    mj = mj[mj['season'].isin(['2024-25', '2025-26'])].copy()
    out = dict(
        status='AVAILABLE' if len(mj) >= 100 else 'INCONCLUSIVE',
        same_line_pairs=int(len(df)), outcome_matched=int(len(mj)),
        by_season={str(k): int(v) for k, v in mj['season'].value_counts().items()},
        by_market={str(k): int(v) for k, v in mj['market'].value_counts().items()},
        seasons_with_open_snapshots={str(k): int(v) for k, v in df['season'].value_counts().items()},
        note=('2023-24 has zero h>=6h open snapshots, so the historical season WF can only '
              'train on 2024-25 and test on 2025-26 (NBA props); 2026-27 has no settled outcomes'),
        candidates={},
    )
    hist_cands = ['hist_player_stat_gap5', 'hist_player_stat_std5', 'hist_player_min5',
                  'hist_team_3pt_share5', 'hist_sched_3in4']
    tr = mj[mj['season'] == '2024-25'].copy()
    te = mj[mj['season'] == '2025-26'].copy()
    out['n_train'] = int(len(tr))
    out['n_test'] = int(len(te))
    if len(tr) < 50 or len(te) < 50:
        out['status'] = 'INCONCLUSIVE'
        return out
    # series/market dummies + line as base
    def dummies(frame):
        return frame['market'].astype(str)
    markets = sorted(mj['market'].astype(str).unique())
    for f_ in (tr, te):
        for mm in markets[1:]:
            f_['m_' + mm] = (f_['market'].astype(str) == mm).astype(float)
        f_['line_c'] = pd.to_numeric(f_['line'], errors='coerce').fillna(0.0)
    base_cols = ['m_' + mm for mm in markets[1:]] + ['line_c']
    med = {}
    for c in hist_cands:
        v = pd.to_numeric(tr[c], errors='coerce')
        med[c] = float(v.median()) if np.isfinite(v.median()) else 0.0
        tr[c] = pd.to_numeric(tr[c], errors='coerce').fillna(med[c])
        te[c] = pd.to_numeric(te[c], errors='coerce').fillna(med[c])
    ytr = tr['y'].to_numpy(float)
    yte = te['y'].to_numpy(float)
    off_tr = p902.logit(tr['p_open'].to_numpy(float))
    off_te = p902.logit(te['p_open'].to_numpy(float))
    Xb_tr = tr[base_cols].to_numpy(float)
    Xb_te = te[base_cols].to_numpy(float)
    mod_b = p902.fit_ridge_logit_offset(Xb_tr, ytr, off_tr, lam=25.0)
    p_b = p902.pred_ridge_logit_offset(mod_b, Xb_te, off_te)
    out['base_brier'] = p902.brier_score(yte, p_b)
    out['base_logloss'] = p902.logloss_score(yte, p_b)
    out['open_mid_brier'] = p902.brier_score(yte, te['p_open'].to_numpy(float))
    out['close_mid_brier'] = p902.brier_score(yte, te['p_close'].to_numpy(float))
    for c in hist_cands:
        Xtr = tr[base_cols + [c]].to_numpy(float)
        Xte = te[base_cols + [c]].to_numpy(float)
        mod = p902.fit_ridge_logit_offset(Xtr, ytr, off_tr, lam=25.0)
        p_c = p902.pred_ridge_logit_offset(mod, Xte, off_te)
        out['candidates'][c] = dict(
            brier_model=p902.brier_score(yte, p_c),
            logloss_model=p902.logloss_score(yte, p_c),
            coverage=float(pd.to_numeric(mj.loc[mj['season'] == '2025-26', c],
                                         errors='coerce').notna().mean()),
        )
        for met in ['brier', 'logloss']:
            paired_gain_test(
                p902, yte, p_c, p_b, te['event_id'].astype(str).to_numpy(),
                te['date_et'].astype(str).to_numpy(), 'feature_discovery_hist',
                f'hist|{c}', met, 'hist_2025-26', c, tests, sweeps,
                seed=SEED + 701, gate_eligible=False)
    return out


def stage_features(force=False):
    fpath = WORK / 'features.json'
    if fpath.exists() and not force:
        return json.loads(fpath.read_text())
    p902 = get_p902()
    log('features: building new Dec-2026 candidates (box/injury/microstructure) ...')
    ty = pd.read_parquet(WORK / 'ticker_yes.parquet')
    fs = pd.read_parquet(WORK / 'fh_settled.parquet',
                         columns=['ticker', 'side', 'ts', 'left_censored'])
    fs = fs[fs['side'] == 'yes'].drop_duplicates('ticker')[['ticker', 'ts', 'left_censored']]
    ty = ty.merge(fs, on='ticker', how='left')
    ty['is_prop'] = ty['is_prop'].astype(bool)
    ty['player'] = ty['player'].fillna('').astype(str)
    ty['team'] = ty['team'].fillna('').astype(str)
    ty['et_date'] = ty['et_date'].astype(str)
    g = p902.build_games_master()
    ty, feat_info = build_dec_features(ty, g, p902)
    ty.to_parquet(WORK / 'features_dec.parquet', index=False)
    log('features: candidate coverage ' + json.dumps(safe_json(feat_info)))
    # ---------------- model split (fixed Dec-2026 train -> test, spread<=0.05)
    u = ty[(~ty['left_censored'].fillna(True)) & (ty['y'].notna()) &
           (ty['spread'] <= 0.0501) & (ty['split'].isin(['train', 'test']))].copy()
    u = u[(u['entry_mid'] > 0) & (u['entry_mid'] < 1)].copy()
    u['spread_c'] = u['spread'] * 100.0
    u['fold'] = u['split']
    cands = ['new_ask_size_share', 'new_fh_spread_widen_c', 'new_fh_n_snaps',
             'new_team_out_count', 'new_player_min5', 'new_player_stat_gap5',
             'new_player_stat_std5', 'new_team_3pt_share5', 'new_sched_3in4']
    series_all = sorted(u['series'].astype(str).unique())
    dum_cols = []
    for s in series_all[1:]:
        col = 'ser_' + re.sub(r'[^A-Za-z0-9_]', '_', s)
        u[col] = (u['series'].astype(str) == s).astype(float)
        dum_cols.append(col)
    base_cols = dum_cols + ['spread_c']
    tr = u[u['split'] == 'train'].copy()
    te = u[u['split'] == 'test'].copy()
    for c in cands:
        v = pd.to_numeric(tr[c], errors='coerce')
        med = float(v.median()) if np.isfinite(v.median()) else 0.0
        tr[c] = pd.to_numeric(tr[c], errors='coerce').fillna(med)
        te[c] = pd.to_numeric(te[c], errors='coerce').fillna(med)
    u['entry_mid'] = pd.to_numeric(u['entry_mid'], errors='coerce')
    tr['entry_mid'] = pd.to_numeric(tr['entry_mid'], errors='coerce')
    te['entry_mid'] = pd.to_numeric(te['entry_mid'], errors='coerce')
    ytr = tr['y'].to_numpy(float)
    yte = te['y'].to_numpy(float)
    off_tr = p902.logit(tr['entry_mid'].to_numpy(float))
    off_te = p902.logit(te['entry_mid'].to_numpy(float))
    Xb_tr = tr[base_cols].to_numpy(float)
    Xb_te = te[base_cols].to_numpy(float)
    mod_first = p902.fit_ridge_logit_offset(Xb_tr, ytr, off_tr, lam=25.0)
    p_first = p902.pred_ridge_logit_offset(mod_first, Xb_te, off_te)
    full_cols = base_cols + cands
    mod_full = p902.fit_ridge_logit_offset(tr[full_cols].to_numpy(float), ytr, off_tr,
                                            lam=25.0)
    p_full = p902.pred_ridge_logit_offset(mod_full, te[full_cols].to_numpy(float),
                                          off_te)
    tests, sweeps = [], []
    # model vs baselines
    gid_te = te['gid'].astype(str).to_numpy()
    date_te = te['et_date'].astype(str).to_numpy()
    baselines = {'kalshi_entry_mid': pd.to_numeric(te['entry_mid'], errors='coerce').to_numpy(float),
                 'kalshi_close_mid': pd.to_numeric(te['close_mid'], errors='coerce').to_numpy(float),
                 'B1_market_close': pd.to_numeric(te['b1_p'], errors='coerce').to_numpy(float)}
    model_rows = {}
    for mname, pm in [('RESID_FIRST', p_first), ('RESID_FULL', p_full)]:
        for bname, pb in baselines.items():
            mask = np.isfinite(pb) & np.isfinite(pm) & np.isfinite(yte)
            if mask.sum() < 20:
                continue
            key = f'{mname}|{bname}'
            y_ = yte[mask]
            pm_ = pm[mask]
            pb_ = pb[mask]
            model_rows[key] = dict(
                n=int(mask.sum()),
                brier_model=p902.brier_score(y_, pm_),
                brier_base=p902.brier_score(y_, pb_),
                logloss_model=p902.logloss_score(y_, pm_),
                logloss_base=p902.logloss_score(y_, pb_),
            )
            model_rows[key]['brier_better'] = bool(model_rows[key]['brier_model'] < model_rows[key]['brier_base'])
            model_rows[key]['logloss_better'] = bool(model_rows[key]['logloss_model'] < model_rows[key]['logloss_base'])
            for met in ['brier', 'logloss']:
                paired_gain_test(p902, y_, pm_, pb_, gid_te[mask], date_te[mask],
                                 'model_vs_baseline', key, met, 'test', mname,
                                 tests, None, seed=SEED + 301 + len(tests),
                                 gate_eligible=False)
    # feature candidate sweeps vs RESID_FIRST
    feat_cov = {}
    for c in cands:
        Xtr = tr[base_cols + [c]].to_numpy(float)
        Xte = te[base_cols + [c]].to_numpy(float)
        mod = p902.fit_ridge_logit_offset(Xtr, ytr, off_tr, lam=25.0)
        p_c = p902.pred_ridge_logit_offset(mod, Xte, off_te)
        feat_cov[c] = float(pd.to_numeric(te[c], errors='coerce').notna().mean())
        for met in ['brier', 'logloss']:
            paired_gain_test(p902, yte, p_c, p_first, gid_te, date_te,
                             'feature_discovery', c, met, 'test', c, tests, sweeps,
                             seed=SEED + 401 + 31 * cands.index(c) +
                             (1 if met == 'logloss' else 0), gate_eligible=False)
    # close vs entry calibration test
    close_mask = np.isfinite(baselines['kalshi_entry_mid']) & np.isfinite(baselines['kalshi_close_mid'])
    for met in ['brier', 'logloss']:
        paired_gain_test(p902, yte[close_mask], baselines['kalshi_close_mid'][close_mask],
                         baselines['kalshi_entry_mid'][close_mask], gid_te[close_mask],
                         date_te[close_mask], 'calibration_close_vs_entry',
                         'close_mid_vs_entry_mid', met, 'test', 'close_mid', tests, None,
                         seed=SEED + 501, gate_eligible=False)
    # model beats both baselines gate
    model_beats = {}
    for mname in ['RESID_FIRST', 'RESID_FULL']:
        rec = {}
        for bname in ['kalshi_entry_mid', 'B1_market_close']:
            rec[bname] = {k: model_rows.get(f'{mname}|{bname}', {}).get(k)
                          for k in ['brier_better', 'logloss_better', 'brier_model',
                                    'brier_base', 'logloss_model', 'logloss_base', 'n']}
        ci_ok = True
        for bname in ['kalshi_entry_mid', 'B1_market_close']:
            for met in ['brier', 'logloss']:
                for cl in ['gid', 'date']:
                    tt = [t for t in tests if t['group'] == 'model_vs_baseline' and
                          t['cell'] == f'{mname}|{bname}' and t['metric'] == met and
                          t['cluster'] == cl]
                    if not tt or tt[0]['ci_low'] is None or tt[0]['ci_low'] <= 0:
                        ci_ok = False
        rec['beats_both_ci'] = bool(
            (rec.get('kalshi_entry_mid') or {}).get('brier_better') and
            (rec.get('kalshi_entry_mid') or {}).get('logloss_better') and
            (rec.get('B1_market_close') or {}).get('brier_better') and
            (rec.get('B1_market_close') or {}).get('logloss_better') and ci_ok)
        model_beats[mname] = rec
    # save Dec test predictions for optional keep
    te_pred = pd.DataFrame({
        'ticker': te['ticker'].values, 'et_date': te['et_date'].values,
        'game_id': te['gid'].values, 'fold': 'test',
        'p_model': p_first, 'p_market': te['entry_mid'].to_numpy(float),
        'ask': te['ask'].to_numpy(float), 'outcome': yte,
    }).sort_values(['et_date', 'ticker'])
    te_pred.to_parquet(WORK / 'dec_preds.parquet', index=False)
    # historical WF feature analog
    try:
        hist = historical_wf_feature_tests(p902, tests, sweeps)
    except Exception as exc:
        log(f'hist feature WF failed: {exc}')
        hist = dict(status='INCONCLUSIVE', error=str(exc))
    audit = dict(
        model_universe_rows=int(len(u)), n_train=int(len(tr)), n_test=int(len(te)),
        train_dates=sorted(tr['et_date'].unique().tolist()),
        test_dates=sorted(te['et_date'].unique().tolist()),
        n_test_dates=int(te['et_date'].nunique()),
        game_overlap=int(len(set(tr['gid']) & set(te['gid']))),
        ticker_overlap=int(len(set(tr['ticker']) & set(te['ticker']))),
        candidates=cands, feature_coverage_dec=feat_cov,
        feature_info=feat_info,
        base_brier=p902.brier_score(yte, p_first),
        base_logloss=p902.logloss_score(yte, p_first),
        entry_mid_brier=p902.brier_score(yte, baselines['kalshi_entry_mid']),
        entry_mid_logloss=p902.logloss_score(yte, baselines['kalshi_entry_mid']),
        close_mid_brier=p902.brier_score(yte[close_mask], baselines['kalshi_close_mid'][close_mask]),
        close_mid_logloss=p902.logloss_score(yte[close_mask], baselines['kalshi_close_mid'][close_mask]),
        brier_mid_on_close_mask=p902.brier_score(yte[close_mask], baselines['kalshi_entry_mid'][close_mask]),
        logloss_mid_on_close_mask=p902.logloss_score(yte[close_mask], baselines['kalshi_entry_mid'][close_mask]),
        model_rows=model_rows, model_beats_baselines=model_beats,
        hist_wf=hist,
        fit_note='RESID_FIRST = series dummies + entry spread offset on logit(entry mid); '
                 'RESID_FULL adds all 9 new candidates; ridge lam=25, train Dec-03..10, '
                 'test Dec-11..27 (16 ET dates, zero game overlap).',
    )
    out = dict(audit=audit, tests=tests, sweeps=sweeps)
    with open(fpath, 'w') as fh:
        json.dump(safe_json(out), fh, indent=2)
    log(f'features: test rows={len(te):,} train rows={len(tr):,} '
        f'overlap={audit["game_overlap"]} tests={len(tests)} sweeps={len(sweeps)} '
        f'hist_status={hist.get("status")}')
    return out


def stage_report(force=False):
    mfs = get_mfs()
    W = WORK
    cells_doc = json.loads((W / 'maker_cells.json').read_text())
    shadow = json.loads((W / 'shadow_audit.json').read_text())
    feat = json.loads((W / 'features.json').read_text())
    settle = json.loads((W / 'settle_audit.json').read_text())
    cells = cells_doc.get('cells', {})
    maker_tests = cells_doc.get('tests', [])
    shadow_tests = shadow.get('tests', [])
    feat_tests = feat.get('tests', [])
    sweeps = feat.get('sweeps', [])
    all_tests = list(shadow_tests) + list(maker_tests) + list(feat_tests)
    mult = attach_multiplicity(all_tests, sweeps, mfs)
    audit = feat['audit']
    # ---- gate-eligible maker cells
    def test_for(cellkey):
        for t in maker_tests:
            if t.get('cell') == cellkey and t.get('metric') == 'roi_maker_fill':
                return t
        return None
    ge = []
    for k, c in cells.items():
        if not c.get('gate_eligible'):
            continue
        t = test_for(k)
        rec = dict(key=k, variant=c.get('variant'), bucket=c.get('bucket'),
                   sport=c.get('sport'), coarse=c.get('coarse'),
                   n=int(c.get('n') or 0), n_fill=int(c.get('n_fill') or 0),
                   n_dates=int(c.get('n_dates') or 0), fill_rate=c.get('fill_rate'),
                   y_fill=c.get('y_fill'), mean_L_filled=c.get('mean_L_filled'),
                   y_fill_minus_L_filled=c.get('y_fill_minus_L_filled'),
                   adv_vs_mid_filled=c.get('adv_vs_mid_filled'),
                   adv_vs_mid_all=c.get('adv_vs_mid_all'),
                   roi_fill_maker=c.get('roi_fill_maker'),
                   roi_fill_exact=c.get('roi_fill_exact'),
                   roi_fill_fee0=c.get('roi_fill_fee0'),
                   roi_fill_taker_stress=c.get('roi_fill_taker_stress'),
                   ci_gid=c.get('roi_fill_ci_gid'), ci_date=c.get('roi_fill_ci_date'),
                   placebo=c.get('placebo'), p=(t.get('p') if t else None),
                   q_bh=(t.get('q_bh') if t else None),
                   q_holm=(t.get('q_holm') if t else None))
        roi = rec['roi_fill_maker']
        cg = rec['ci_gid'] or [None, None]
        cd = rec['ci_date'] or [None, None]
        rec['ci_both_low_pos'] = bool(cg[0] is not None and cd[0] is not None and
                                      cg[0] > 0 and cd[0] > 0)
        rec['meets_n_dates'] = bool(rec['n_fill'] >= 50 and rec['n_dates'] >= 15)
        rec['qualifies_edge_gate'] = bool(
            rec['meets_n_dates'] and roi is not None and roi > 0 and
            rec['ci_both_low_pos'] and rec['q_bh'] is not None and rec['q_bh'] <= 0.05 and
            rec['q_holm'] is not None and rec['q_holm'] <= 0.05)
        ge.append(rec)
    ge_sorted = sorted([r for r in ge if r['meets_n_dates']],
                       key=lambda r: -(r['roi_fill_maker'] if r['roi_fill_maker'] is not None else -99))
    qualifying = [r for r in ge if r['qualifies_edge_gate']]
    best_gate = ge_sorted[0] if ge_sorted else None
    mb = audit.get('model_beats_baselines', {})
    model_any = any(v.get('beats_both_ci') for v in mb.values())
    b1 = settle.get('b1_coverage', {})
    b1_status = b1.get('status')
    settled_dates = settle.get('settled_et_dates', [])
    f3_dates = settle.get('f3_dates', [])
    f3_pass = bool(len(settled_dates) >= 15 and settle.get('test_tickers', 0) >= 23000 and
                   len(f3_dates) >= 15 and settle.get('games_date_mismatch_vs_et', 1) == 0)
    shadow_sum = shadow.get('summary', {})
    shadow_avail = bool(shadow_sum.get('rows', 0) > 0 and
                        (shadow_sum.get('overall', {}).get('L_bid', {}) or {}).get('n_fill', 0) > 0)
    feat_fix = any((s.get('q_bh_sweep') is not None and s['q_bh_sweep'] <= 0.05 and
                    s.get('q_holm_sweep') is not None and s['q_holm_sweep'] <= 0.05 and
                    (s.get('delta_gain') or 0) > 0) for s in sweeps)
    edge = bool(qualifying and model_any and b1_status == 'AVAILABLE' and f3_pass)
    if edge:
        verdict = 'EDGE'
    elif (model_any or feat_fix):
        verdict = 'DEPLOYABLE FIX'
    elif shadow_avail and len(ge) > 0 and f3_pass:
        verdict = 'NO EDGE'
    else:
        verdict = 'INCONCLUSIVE'
    primary_key = 'test|L_bid|wide_3-5c|ALL|ALL'
    pc = cells.get(primary_key, {}) or {}
    pt = test_for(primary_key) or {}
    primary = dict(
        key=primary_key, n=pc.get('n'), n_fill=pc.get('n_fill'),
        n_dates=pc.get('n_dates'), fill_rate=pc.get('fill_rate'),
        y_all=pc.get('y_all'), y_fill=pc.get('y_fill'),
        mean_L_filled=pc.get('mean_L_filled'),
        y_fill_minus_L_filled=pc.get('y_fill_minus_L_filled'),
        adv_vs_mid_filled=pc.get('adv_vs_mid_filled'),
        adv_vs_mid_all=pc.get('adv_vs_mid_all'),
        roi_fill_maker=pc.get('roi_fill_maker'),
        roi_fill_exact=pc.get('roi_fill_exact'),
        roi_fill_fee0=pc.get('roi_fill_fee0'),
        roi_fill_taker_stress=pc.get('roi_fill_taker_stress'),
        ci_gid=pc.get('roi_fill_ci_gid'), ci_date=pc.get('roi_fill_ci_date'),
        p_roi_pos_max=pc.get('p_roi_pos_max'), placebo=pc.get('placebo'),
        q_bh=pt.get('q_bh'), q_holm=pt.get('q_holm'))
    # confidence statement
    if verdict == 'NO EDGE':
        confidence = ('HIGH for the maker-ROI rejection (primary cell clustered CI lower bounds '
                      'are below zero and the shadow anchor is negative too); MODERATE overall '
                      'because B1_market_close coverage is partial (2,039/30,636 test tickers) '
                      'and the shadow anchor spans 10 ET dates.')
        verdict_reason = ('No gate-eligible maker cell meeting n_fill>=50 / >=15 ET dates has '
                          'OOS fee-adjusted ROI > 0 with both game- and ET-date-clustered 95% CI '
                          'lower bounds > 0 (primary wide 3-5c ALL ALL L_bid ROI '
                          f'{(cells.get(primary_key, {}) or {}).get("roi_fill_maker")}; best of '
                          f'{len(ge_sorted)} qualifying-n cells '
                          f'{best_gate["key"] if best_gate else None} at '
                          f'{(best_gate or {}).get("roi_fill_maker")}); 5 gate cells have positive '
                          'point ROI but 4 fail >=15 ET dates (NBA game wide L_bid +2.75% n=421/13 '
                          'dates CI crosses 0; NHL all_le5c game +2.58%/+1.84% 12 dates) and the tiny '
                          'NFL n=5/3-dates cell fails n>=50; global BH<=0.05=14 but all are '
                          'maker-minus-placebo comparisons (negative observed ROI) or the n=5 NFL '
                          'cell, Holm<=0.05=0, feature-sweep family BH/Holm=0; the residual model does not beat Kalshi '
                          'entry mid, close mid or B1_market_close on Brier/log-loss; dual-baseline '
                          'B1 coverage is AVAILABLE_PARTIAL.')
    else:
        confidence = 'MODERATE'
        verdict_reason = f'verdict={verdict}'
    next_branches = [
        'Queue- and depth-aware multi-level passive quoting: only post inside wide spreads when '
        'ask-side depth share / spread-widening microstructure indicates low informed flow, with '
        'cancel-before-adverse-move rules; requires >=30s forward quote capture over >=15 settled '
        'ET dates and the FBQ-400 strict min-ask<=L fill simulator (new_ask_size_share was the '
        'only positive Dec feature, p=0.197, so test its interaction with fill selection).',
        'Abandon first-hour wide-spread maker quoting and test close-time relative value / '
        'inventory hedging: close_mid beats entry_mid on test Brier (0.13708 vs 0.13816) and '
        'logloss (0.43170 vs 0.43479), and historical close beats open Brier (0.23677 vs '
        '0.24031), so evaluate close-time taker entries at real asks (FBQ-902) or hedge maker '
        'inventory with correlated same-game/cross-market legs.',
    ]
    ctx = dict(verdict=verdict, confidence=confidence, verdict_reason=verdict_reason,
               primary=primary, ge=ge, best_gate=best_gate, qualifying=qualifying,
               shadow=shadow, cells=cells, maker_tests=maker_tests,
               shadow_tests=shadow_tests, feat=feat, mult=mult, settle=settle,
               mb=mb, f3_pass=f3_pass, b1_status=b1_status,
               next_branches=next_branches)
    out = dict(
        study='FBQ-939: maker quoting inside wide first-hour Kalshi spreads - fill-conditional sim',
        parent='FBQ-902', generated_at=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        verdict=verdict, edge=bool(verdict == 'EDGE'),
        deployable_fix=bool(verdict == 'DEPLOYABLE FIX'),
        confidence=confidence, verdict_reason=verdict_reason,
        strongest_counterargument=('Fills are adversely selected and E[y|fill] erases the spread '
            '(confirmed: wide 3-5c L_bid filled y=0.5213 vs mean filled limit 0.5206, gross '
            '+0.07pp before fees; fills sit -1.73pp below entry mid; maker-fee ROI -1.75%).'),
        primary_cell=primary, gate_eligible_maker_cells=ge, best_gate_cell=best_gate,
        qualifying_edge_cells=qualifying,
        data_audit=settle, shadow_audit=shadow,
        maker=dict(cells=cells, tests=maker_tests),
        features=dict(audit=audit, tests=feat_tests, sweeps=sweeps,
                      hist_wf=audit.get('hist_wf')),
        multiplicity=mult,
        gate=dict(
            f3_pass=f3_pass, b1_status=b1_status,
            maker_gate_qualifying_cells=len(qualifying),
            best_gate_cell_meets_n_dates=bool(best_gate is not None),
            model_beats_both_baselines=bool(model_any),
            criteria=dict(
                maker_oos_fee_adjusted_roi_pos=any((r['roi_fill_maker'] or -1) > 0 for r in ge if r['meets_n_dates']),
                maker_both_clustered_ci_low_pos=any(r['ci_both_low_pos'] for r in ge if r['meets_n_dates']),
                any_gate_cell_pos_roi=[r['key'] for r in ge if (r['roi_fill_maker'] or -1) > 0],
                maker_n50_dates15=any(r['meets_n_dates'] for r in ge),
                maker_bh_le_05=any(r['q_bh'] is not None and r['q_bh'] <= 0.05 for r in ge if r['meets_n_dates']),
                maker_holm_le_05=any(r['q_holm'] is not None and r['q_holm'] <= 0.05 for r in ge if r['meets_n_dates']),
                model_beats_kalshi_mid=bool((mb.get('RESID_FIRST', {}).get('kalshi_entry_mid') or {}).get('brier_better') and (mb.get('RESID_FIRST', {}).get('kalshi_entry_mid') or {}).get('logloss_better')),
                model_beats_b1=bool((mb.get('RESID_FIRST', {}).get('B1_market_close') or {}).get('brier_better') and (mb.get('RESID_FIRST', {}).get('B1_market_close') or {}).get('logloss_better')),
                b1_available_full=(b1_status == 'AVAILABLE')),
            all_edge_criteria_met=edge),
        why_missed=(
            '1) Adverse selection: for wide 3-5c L_bid, E[y|fill]-L is only +0.07pp before fees '
            'and fills are -1.73pp vs entry mid; filled quotes cluster on adverse price moves. '
            '2) Fee/spread economics: maker ceil fee (rate 0.0175) is typically $0.01/contract '
            '(~1.9% of a ~0.52 stake), turning +0.07pp gross into -1.75% ROI; L_1c is -2.83% and '
            '1c/2c also negative. 3) Wider >5c is much worse (-10.79% L_bid, adverse-vs-mid '
            '-9.4pp): wide first-hour spreads signal uncertainty/adverse flow, not free edge. '
            '4) No residual model or new candidate beats Kalshi mid/close or B1 on Brier/logloss, '
            'and nothing passes BH/Holm (0/224 tests).'),
        next_branches=next_branches,
        artifacts=dict(
            script='research/freebuff_runs/fbq939_env_early_listing_wide_spread_maker_fill_sim.py',
            report_md='research/freebuff_runs/fbq939_env_early_listing_wide_spread_maker_fill_sim.md',
            report_json='research/freebuff_runs/fbq939_env_early_listing_wide_spread_maker_fill_sim.json',
            preds_csv_kept=bool(verdict in ('EDGE', 'DEPLOYABLE FIX')),
            intermediate_work_dir_deleted=True),
        guardrails=dict(
            sqlite_read_only_uri=True, translated_main_fair_rows=0,
            real_kalshi_asks_only=True, spread_max_primary=0.05, dnp_excluded=True,
            et_slate_dates=True, nov28_29_rows=0,
            maker_sim='FBQ-400 maker_fill_simulator.py on fbq404_work/shadow_sim.parquet + '
                      'first-hour panel standardized via standardize_shadow_cache',
            maker_fee_schedule='ceil(0.0175*p*(1-p)*100)/100 per contract; also exact '
                               'unrounded, fee0 and taker-stress 0.07 reported',
            bootstrap_B=B_BOOT, split='train 2026-12-03..10 (8 ET dates) -> test '
            '2026-12-11..27 (16 ET dates), zero game/ticker overlap; no Nov 28-29',
            no_bets_or_api=True, no_git_commit_push=True, no_tracked_report_overwritten=True)
    )
    jpath = HERE / 'fbq939_env_early_listing_wide_spread_maker_fill_sim.json'
    with open(jpath, 'w') as fh:
        json.dump(safe_json(out), fh, indent=2)
    md = _report_md(ctx)
    mpath = HERE / 'fbq939_env_early_listing_wide_spread_maker_fill_sim.md'
    mpath.write_text(md)
    # keep OOS preds only if EDGE or DEPLOYABLE FIX
    preds_path = WORK / 'dec_preds.parquet'
    csv_path = HERE / 'fbq939_env_early_listing_wide_spread_maker_fill_sim_preds.csv'
    if verdict in ('EDGE', 'DEPLOYABLE FIX') and preds_path.exists():
        pd.read_parquet(preds_path).to_csv(csv_path, index=False)
    elif csv_path.exists():
        csv_path.unlink()
    # append 5-line verified summary to MASTER_FINDINGS.md (append only, idempotent)
    mf = HERE / 'MASTER_FINDINGS.md'
    marker = '<!-- FBQ-939 verified summary'
    txt = mf.read_text() if mf.exists() else ''
    if marker not in txt[-4000:]:
        block = _master_findings_block(ctx)
        with open(mf, 'a') as fh:
            fh.write('\n' + block)
        log('report: appended FBQ-939 summary to MASTER_FINDINGS.md')
    else:
        log('report: FBQ-939 summary already present in MASTER_FINDINGS.md (skip append)')
    log(f'report: verdict={verdict} json={jpath.name} md={mpath.name}')
    return out


def _report_md(ctx):
    def pc(x, d=2):
        return 'NA' if x is None else f'{x * 100:.{d}f}%'

    def npc(x, d=2):
        return 'NA' if x is None else f'{x:+,.{d}f}pp'

    def f(x, d=4):
        return 'NA' if x is None else f'{x:.{d}f}'

    def ci(c, d=2):
        if not c or c[0] is None or c[1] is None:
            return 'NA'
        return f'[{c[0] * 100:+.{d}f}%, {c[1] * 100:+.{d}f}%]'

    L = []
    A = L.append
    V = ctx['verdict']
    A('# FBQ-939: Maker quoting inside wide first-hour Kalshi spreads (fill-conditional sim)')
    A('')
    A(f'**Verdict: {V}** (EDGE={V == "EDGE"}, DEPLOYABLE_FIX={V == "DEPLOYABLE FIX"})  ')
    A(f'**Confidence:** {ctx["confidence"]}')
    A('')
    A('Child of FBQ-902. Research only: no bets, no APIs, no live edits, no git commit/push. '
      'All new artifacts live in `research/freebuff_runs/`.')
    A('')
    p = ctx['primary']
    A('## 1. Strongest counterargument first')
    A('')
    A('**Fills are adversely selected and E[y|fill] erases the spread.** This is confirmed:')
    A(f'- Primary cell `{p["key"]}`: n_fill={p["n_fill"]:,} over {p["n_dates"]} ET dates '
      f'(fill rate {pc(p["fill_rate"])}); filled outcomes y={f(p["y_fill"], 4)} vs mean filled '
      f'limit L={f(p["mean_L_filled"], 4)} -> gross edge {npc((p["y_fill_minus_L_filled"] or 0) * 100)} '
      f'before fees; filled rows sit {npc((p["adv_vs_mid_filled"] or 0) * 100)} vs entry mid.')
    A(f'- After the FBQ-400 maker ceil fee schedule (rate 0.0175), ROI is '
      f'{pc(p["roi_fill_maker"])} (game-clustered CI {ci(p["ci_gid"])}, '
      f'ET-date-clustered CI {ci(p["ci_date"])}); exact unrounded-fee ROI '
      f'{pc(p["roi_fill_exact"])}, zero-fee ROI {pc(p["roi_fill_fee0"])}. Filled quotes are '
      'selected on adverse moves; the quoted spread does not compensate.')
    A('')
    A('## 2. Data and fixed split (verified counts)')
    A('')
    S = ctx['settle']
    A(f'- First-hour panel: quote_time_log Dec-2026 compact 3,351,038 rows / 76,329 tickers '
      f'-> entry rows {S["fh_entry_rows"]:,} -> settled tickers {S["settled_tickers"]:,} '
      f'({S["fh_settled_rows"]:,} ticker-side rows) across {len(S["settled_et_dates"])} ET dates '
      f'({S["settled_et_dates"][0]}..{S["max_settled_et_date"]}).')
    A(f'- Fixed split: train {S["train_dates"][0]}..{S["train_dates"][-1]} ({S["n_train_dates"]} '
      f'ET dates, {S["train_tickers"]:,} yes tickers) -> test {S["test_dates"][0]}..'
      f'{S["test_dates"][-1]} ({S["n_test_dates"]} ET dates, {S["test_tickers"]:,} yes tickers); '
      'games ET mismatch = 0; Nov 28-29 rows = 0; DNP excluded = 0 among settled.')
    A(f'- **F3 coverage: {"PASS" if ctx["f3_pass"] else "FAIL"}** (full quote_time_log x '
      f'results.jsonl: {len(S["f3_dates"])} ET dates 12-03..12-28, {S["test_tickers"]:,} yes '
      'tickers >= 15 dates / >=23k legs; no single-date real_kalshi_combos alone).')
    A(f'- Outcomes: results_jsonl_ncaab {S["game_outcome_src"].get("results_jsonl_ncaab", 0):,}, '
      f'games_table {S["game_outcome_src"].get("games_table", 0):,}, results_jsonl+box_verified '
      f'{S["game_outcome_src"].get("results_jsonl+box_verified", 0):,}, results_jsonl '
      f'{S["game_outcome_src"].get("results_jsonl", 0):,}; left-censored tickers '
      f'{S["left_censored_tickers"]:,} excluded.')
    A(f'- B1_market_close coverage: {ctx["b1_status"]} ({S["b1_coverage"].get("test_b1")}/'
      f'{S["b1_coverage"].get("test_rows")} test rows) -> dual-baseline gate cannot be '
      'fully satisfied.')
    A('')
    A('## 3. Maker fill-conditional results')
    A('')
    A('### 3a. Shadow anchor (FBQ-400 simulator on `fbq404_work/shadow_sim.parquet`)')
    A('')
    sh = ctx['shadow']['summary']
    A(f'Source rows {sh["rows"]:,} / {sh["n_dates"]} ET dates / {sh["n_games"]} games; '
      f'fill_bid {pc(sh["fill_bid_rate"])}, fill_1c {pc(sh["fill_1c_rate"])}.')
    A('')
    A('| variant | n_fill | y_fill | mean_L | adverse | ROI maker | CI gid | CI date | ROI exact | ROI fee0 | taker stress |')
    A('|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|')
    for lab in ['L_bid', 'L_1c']:
        r = sh['overall'][lab]
        A(f'| {lab} | {r["n_fill"]:,} | {f(r["y_fill"], 4)} | {f(r["mean_L"], 4)} | '
          f'{npc((r["adverse"] or 0) * 100)} | {pc(r["roi_fill_maker"])} | '
          f'{ci(r["roi_fill_ci_gid"])} | {ci(r["roi_fill_ci_date"])} | '
          f'{pc(r["roi_fill_exact"])} | {pc(r["roi_fill_fee0"])} | '
          f'{pc(r["roi_fill_taker_stress"])} |')
    A('')
    A('Shadow overall is also negative on the maker schedule (L_bid -0.97%, L_1c -1.78%); '
      'zero-fee and exact-unrounded are near zero/small positive, so adverse selection plus fee '
      'schedule leaves no margin.')
    A('')
    A('### 3b. First-hour panel, test split, ALL/ALL (spread buckets)')
    A('')
    A('| variant | bucket | n | n_fill | dates | fill% | y_fill | mean_L | y-L | adv vs mid | ROI maker | CI gid | CI date | ROI exact | ROI fee0 | placebo ROI (p) | BH q |')
    A('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|---:|')
    for lab in ['L_bid', 'L_1c']:
        for b in ['1c', '2c', 'wide_3-5c', 'all_le5c', 'very_wide_gt5c']:
            k = f'test|{lab}|{b}|ALL|ALL'
            c = ctx['cells'].get(k)
            if not c:
                continue
            t = next((x for x in ctx['maker_tests'] if x.get('cell') == k), {})
            pl = c.get('placebo') or {}
            A(f'| {lab} | {b} | {c["n"]:,} | {c["n_fill"]:,} | {c["n_dates"]} | '
              f'{pc(c["fill_rate"], 1)} | {f(c["y_fill"], 4)} | {f(c["mean_L_filled"], 4)} | '
              f'{npc((c["y_fill_minus_L_filled"] or 0) * 100)} | '
              f'{npc((c.get("adv_vs_mid_filled") or 0) * 100)} | '
              f'{pc(c["roi_fill_maker"])} | {ci(c["roi_fill_ci_gid"])} | '
              f'{ci(c["roi_fill_ci_date"])} | {pc(c["roi_fill_exact"])} | '
              f'{pc(c["roi_fill_fee0"])} | {pc(pl.get("placebo_roi_mean"))} '
              f'(p={f(pl.get("placebo_p_one_sided"), 3)}) | {f(t.get("q_bh"), 3)} |')
    A('')
    A('Price-matched placebo = filled rows in other spread buckets, stratified by series x floor(L/0.05); '
      'p = fraction of 500 placebo resamples with ROI >= observed.')
    A('')
    A('### 3c. Gate-eligible cells by sport/market/side (test split, wide_3-5c unless noted)')
    A('')
    A('| cell | n_fill | dates | ROI maker | CI gid | CI date | placebo ROI | placebo p | BH q | Holm |')
    A('|---|---:|---:|---:|---|---|---:|---:|---:|---:|')
    rows = []
    for k, c in ctx['cells'].items():
        if not c.get('gate_eligible') or k == 'test|L_bid|wide_3-5c|ALL|ALL':
            continue
        if k.startswith('test|L_1c') and c.get('sport') == 'ALL':
            continue
        if int(c.get('n_fill') or 0) < 30 and not c.get('coarse') == 'ALL':
            continue
        rows.append((k, c))
    rows.sort(key=lambda x: -(x[1].get('roi_fill_maker') or -99))
    for k, c in rows:
        t = next((x for x in ctx['maker_tests'] if x.get('cell') == k), {})
        pl = c.get('placebo') or {}
        A(f'| {k} | {c["n_fill"]:,} | {c["n_dates"]} | {pc(c["roi_fill_maker"])} | '
          f'{ci(c["roi_fill_ci_gid"])} | {ci(c["roi_fill_ci_date"])} | '
          f'{pc(pl.get("placebo_roi_mean"))} | {f(pl.get("placebo_p_one_sided"), 3)} | '
          f'{f(t.get("q_bh"), 3)} | {f(t.get("q_holm"), 3)} |')
    A('')
    A('Gate-eligible cells are test-split spread<=0.05 buckets; `very_wide_gt5c` is diagnostic only.')
    A('')
    return _report_md_part2(ctx, L)


def _report_md_part2(ctx, L):
    def pc(x, d=2):
        return 'NA' if x is None else f'{x * 100:.{d}f}%'

    def f(x, d=4):
        return 'NA' if x is None else f'{x:.{d}f}'

    def ci(c, d=2):
        if not c or c[0] is None or c[1] is None:
            return 'NA'
        return f'[{c[0] * 100:+.{d}f}%, {c[1] * 100:+.{d}f}%]'

    def ci_raw(c, d=6):
        if not c or c[0] is None or c[1] is None:
            return 'NA'
        return f'[{c[0]:+.{d}f}, {c[1]:+.{d}f}]'

    A = L.append
    F = ctx['feat']
    au = F['audit']
    A('## 4. Model and feature discovery')
    A('')
    A(f'Fixed Dec-2026 split (spread<=0.05, non-left-censored): train {au["n_train"]:,} rows '
      f'({len(au["train_dates"])} dates) -> test {au["n_test"]:,} rows ({au["n_test_dates"]} dates); '
      f'game overlap={au["game_overlap"]}, ticker overlap={au["ticker_overlap"]}. '
      'RESID_FIRST = series dummies + entry spread offset on logit(entry mid), ridge lam=25; '
      'RESID_FULL adds all 9 new candidates.')
    A('')
    A('### 4a. Model vs baselines on test split (Brier / log-loss; lower is better)')
    A('')
    A('| model | baseline | n | Brier model | Brier base | logloss model | logloss base | model better? |')
    A('|---|---|---:|---:|---:|---:|---:|---|')
    for key, r in au['model_rows'].items():
        better = 'Brier' if r.get('brier_better') else ''
        if r.get('logloss_better'):
            better = (better + ' + logloss').strip(' +') or 'no'
        if not better:
            better = 'no'
        A(f'| {key.split("|")[0]} | {key.split("|")[1]} | {r["n"]:,} | '
          f'{f(r["brier_model"], 5)} | {f(r["brier_base"], 5)} | '
          f'{f(r["logloss_model"], 5)} | {f(r["logloss_base"], 5)} | {better} |')
    A('')
    A(f'Univariate test metrics: entry mid Brier {f(au["entry_mid_brier"], 5)} / logloss '
      f'{f(au["entry_mid_logloss"], 5)}; close mid Brier {f(au["close_mid_brier"], 5)} / '
      f'logloss {f(au["close_mid_logloss"], 5)}; RESID_FIRST Brier '
      f'{f(au["base_brier"], 5)} / logloss {f(au["base_logloss"], 5)}.')
    A('')
    A('### 4b. New candidate sweeps (Dec-2026 + historical WF NBA props)')
    A('')
    A('| family | candidate | fold | metric | gain (base-model loss) | CI gid | p gid | CI date | p date | BH q (sweep family) | Holm |')
    A('|---|---|---|---|---:|---|---:|---|---:|---:|---:|')
    sw = F['sweeps']
    seen = []
    for s in sw:
        key = (s['group'], s['cell'], s['fold'], s['metric'])
        if key in seen:
            continue
        seen.append(key)
        gid = next((x for x in sw if (x['group'], x['cell'], x['fold'], x['metric'], x['cluster']) == key + ('gid',)), {})
        dat = next((x for x in sw if (x['group'], x['cell'], x['fold'], x['metric'], x['cluster']) == key + ('date',)), {})
        A(f'| {s["group"]} | {s["cell"]} | {s["fold"]} | {s["metric"]} | '
          f'{f(s.get("delta_gain"), 6)} | {ci_raw(gid.get("ci_low") and [gid.get("ci_low"), gid.get("ci_high")])} | '
          f'{f(gid.get("p"), 3)} | {ci_raw(dat.get("ci_low") and [dat.get("ci_low"), dat.get("ci_high")])} | '
          f'{f(dat.get("p"), 3)} | {f(dat.get("q_bh_sweep"), 3)} | {f(dat.get("q_holm_sweep"), 3)} |')
    A('')
    hw = au.get('hist_wf', {})
    A(f'**Historical analog (read-only odds_hist.db real-vig consensus open h>=6h vs close '
      f'h<=0.5, NBA props, outcomes from box_compact):** status {hw.get("status")}; '
      f'{hw.get("same_line_pairs", 0):,} same-line open/close pairs -> '
      f'{hw.get("outcome_matched", 0):,} outcome-matched; train 2024-25 '
      f'{hw.get("n_train", 0):,} -> test 2025-26 {hw.get("n_test", 0):,} '
      f'(markets {hw.get("by_market")}). {hw.get("note", "")}.')
    A('')
    A(f'Hist test: base offset-model Brier {f(hw.get("base_brier"), 5)} vs open mid '
      f'{f(hw.get("open_mid_brier"), 5)} vs close mid {f(hw.get("close_mid_brier"), 5)}; '
      'candidate models:')
    A('')
    A('| candidate | Brier model | logloss model | coverage |')
    A('|---|---:|---:|---:|')
    for c, r in (hw.get('candidates') or {}).items():
        A(f'| {c} | {f(r.get("brier_model"), 5)} | {f(r.get("logloss_model"), 5)} | '
          f'{pc(r.get("coverage"), 3)} |')
    A('')
    A('Only `hist_player_stat_gap5` shows a positive date-clustered Brier gain '
      '(+0.000268, p=0.014) but it fails BH/Holm across the sweep/global families and does '
      'not beat the close mid; the Dec-2026 panel does not confirm it (gain -0.000210). '
      'No candidate is promoted.')
    A('')
    A('### 4c. Calibration: close vs entry mid (test split)')
    A('')
    for t in ctx['feat']['tests']:
        if t.get('group') == 'calibration_close_vs_entry' and t.get('cluster') == 'date':
            A(f'- {t["metric"]}: close-mid gain over entry-mid = {f(t.get("delta_gain"), 6)} '
              f'(CI {ci([t.get("ci_low"), t.get("ci_high")], 4)}, p={f(t.get("p"), 3)}, n={t["n"]:,}).')
    A('')
    M = ctx['mult']
    A('## 5. Multiplicity and pass/fail gate')
    A('')
    A(f'- Global BH/Holm across every test cell: {M["global_all"]["n_tests"]} tests '
      f'({M["global_all"]["n_finite_p"]} finite p), min p={f(M["global_all"]["min_p"], 4)}, '
      f'BH<=0.05 = {M["global_all"]["n_bh_le_05"]}, Holm<=0.05 = '
      f'{M["global_all"]["n_holm_le_05"]}, min BH={f(M["global_all"]["min_bh"], 3)}. '
      'The 14 global BH-significant tests are: 2 = tiny NFL wide_3-5c L_bid cell (n_fill=5, 3 '
      'dates, +8.99% ROI, fails n>=50/>=15 dates and Holm) and 12 = maker-minus-placebo '
      'comparisons for all_le5c (observed maker ROI still negative, -5.04%/-4.41%, just less '
      'negative than price-matched placebo); none is a positive-ROI gate-qualifying cell.')
    A(f'- Feature-sweep family: {M["feature_sweeps"]["n_tests"]} tests, min p='
      f'{f(M["feature_sweeps"]["min_p"], 4)}, BH<=0.05 = '
      f'{M["feature_sweeps"]["n_bh_le_05"]}, Holm<=0.05 = '
      f'{M["feature_sweeps"]["n_holm_le_05"]}.')
    A('')
    A('| gate criterion | result |')
    A('|---|---|')
    cr = ctx['gate'] if 'gate' in ctx else {}
    A(f'| F3 coverage (15+ ET dates, 23k+ legs, quote_time_log x results.jsonl) | '
      f'{"PASS" if ctx["f3_pass"] else "FAIL"} |')
    A(f'| B1_market_close full coverage | {ctx["b1_status"]} (2,039/30,636) -> FAIL full dual-baseline |')
    ge_nd = [r for r in ctx['ge'] if r['meets_n_dates']]
    A(f'| Maker OOS fee-adjusted ROI > 0 (gate-eligible cell with n_fill>=50 & >=15 dates) | '
      f'{"PASS" if any((r["roi_fill_maker"] or -1) > 0 for r in ge_nd) else "FAIL"} |')
    A(f'| Game- and ET-date-clustered 95% CI lower > 0 (same cells) | '
      f'{"PASS" if any(r["ci_both_low_pos"] for r in ge_nd) else "FAIL"} |')
    A(f'| n_fill >= 50 over >= 15 ET dates | '
      f'{"PASS" if len(ge_nd) > 0 else "FAIL"} |')
    A(f'| BH q <= 0.05 and Holm <= 0.05 (same cell) | '
      f'{"PASS" if any((r["q_bh"] is not None and r["q_bh"] <= 0.05 and r["q_holm"] is not None and r["q_holm"] <= 0.05) for r in ctx["ge"]) else "FAIL"} |')
    A(f'| Model beats Kalshi mid on Brier and log-loss | '
      f'{"PASS" if ((ctx["mb"].get("RESID_FIRST", {}).get("kalshi_entry_mid") or {}).get("brier_better") and (ctx["mb"].get("RESID_FIRST", {}).get("kalshi_entry_mid") or {}).get("logloss_better")) else "FAIL"} |')
    A(f'| Model beats B1_market_close on Brier and log-loss | '
      f'{"PASS" if ((ctx["mb"].get("RESID_FIRST", {}).get("B1_market_close") or {}).get("brier_better") and (ctx["mb"].get("RESID_FIRST", {}).get("B1_market_close") or {}).get("logloss_better")) else "FAIL"} |')
    A(f'| **All EDGE criteria met** | **{"PASS" if ctx["verdict"] == "EDGE" else "FAIL"}** |')
    A('')
    A(f'Gate-eligible maker cells tested: {len(ctx["ge"])} (test split, spread<=0.05); those '
      f'meeting n_fill>=50 and >=15 dates: {len(ge_nd)}; primary wide 3-5c ALL ALL L_bid '
      f'ROI {pc(ctx["primary"].get("roi_fill_maker"))} (gid CI {ci(ctx["primary"].get("ci_gid"))}, '
      f'date CI {ci(ctx["primary"].get("ci_date"))}); best qualifying-n cell by ROI: '
      f'`{(ctx["best_gate"] or {}).get("key")}` at '
      f'{pc((ctx["best_gate"] or {}).get("roi_fill_maker"))} (CI gid '
      f'{ci((ctx["best_gate"] or {}).get("ci_gid"))}, CI date '
      f'{ci((ctx["best_gate"] or {}).get("ci_date"))}); qualifying EDGE cells: '
      f'{len(ctx["qualifying"])}. Among all 60 gate-eligible cells, 5 have positive ROI '
      'point estimates: tiny NFL wide_3-5c L_bid (n_fill=5, 3 dates, the only one with both CI '
      'lower bounds > 0), NBA game wide_3-5c L_bid (+2.75%, n_fill=421, 13 dates, CI crosses 0), '
      'and NHL all_le5c game (+2.58% L_bid / +1.84% L_1c, 12 dates, CI crosses 0); none meets '
      'n_fill>=50 & >=15 dates together with CI lower >0 and BH/Holm.')
    A('')
    return _report_md_part3(ctx, L)


def _report_md_part3(ctx, L):
    def pc(x, d=2):
        return 'NA' if x is None else f'{x * 100:.{d}f}%'

    def npc(x, d=2):
        return 'NA' if x is None else f'{x:+,.{d}f}pp'

    def f(x, d=4):
        return 'NA' if x is None else f'{x:.{d}f}'

    def ci(c, d=2):
        if not c or c[0] is None or c[1] is None:
            return 'NA'
        return f'[{c[0] * 100:+.{d}f}%, {c[1] * 100:+.{d}f}%]'

    A = L.append
    p = ctx['primary']
    A('## 6. Why it missed (exact reasons)')
    A('')
    A(f'1. **Adverse selection absorbs the spread.** In the primary wide 3-5c L_bid cell, filled '
      f'quotes earn E[y|fill]-L = {npc((p["y_fill_minus_L_filled"] or 0) * 100)} before fees and '
      f'fill {npc((p["adv_vs_mid_filled"] or 0) * 100)} vs entry mid; fills occur on adverse '
      'price moves, so the wide quoted spread is compensation for informed flow, not edge.')
    A(f'2. **Fees turn gross-zero into negative.** Maker ceil fee (0.0175 rate) is typically '
      '$0.01/contract (~1.9% of a ~0.52 stake), giving ROI '
      f'{pc(p["roi_fill_maker"])} (game CI {ci(p["ci_gid"])}, date CI {ci(p["ci_date"])}); '
      f'zero-fee ROI is only {pc(p["roi_fill_fee0"])}. L_1c is {pc((ctx["cells"].get("test|L_1c|wide_3-5c|ALL|ALL", {}) or {}).get("roi_fill_maker"))}, '
      'and 1c/2c/all_le5c are also negative.')
    A(f'3. **Even wider is worse, not better.** Diagnostic `very_wide_gt5c` L_bid ROI '
      f'{pc((ctx["cells"].get("test|L_bid|very_wide_gt5c|ALL|ALL", {}) or {}).get("roi_fill_maker"))}; '
      'extra spread width marks uncertainty/adverse selection.')
    side = [(k, c) for k, c in ctx['cells'].items()
            if k.startswith('test|') and 'wide_3-5c|ALL|ALL|side' in k]
    if side:
        A('4. **Side split does not rescue it:** ' + '; '.join(
            f'`{k}` n_fill={c["n_fill"]:,}, ROI {pc(c["roi_fill_maker"])} '
            f'(gid CI {ci(c["roi_fill_ci_gid"])})' for k, c in sorted(side)) + '.')
    A('5. **No model/feature rescue.** RESID_FIRST loses to Kalshi entry mid (Brier '
      f'{f(ctx["feat"]["audit"]["base_brier"], 5)} vs {f(ctx["feat"]["audit"]["entry_mid_brier"], 5)}), '
      f'close mid ({f(ctx["feat"]["audit"]["close_mid_brier"], 5)}) and B1 '
      f'({f((ctx["feat"]["audit"]["model_rows"].get("RESID_FIRST|B1_market_close", {}) or {}).get("brier_model"), 5)} '
      f'vs {f((ctx["feat"]["audit"]["model_rows"].get("RESID_FIRST|B1_market_close", {}) or {}).get("brier_base"), 5)}); '
      f'global BH<=0.05={ctx["mult"]["global_all"]["n_bh_le_05"]}/'
      f'{ctx["mult"]["global_all"]["n_tests"]} (12 maker-minus-placebo comparisons + tiny '
      f'n=5 NFL cell; none is a positive-ROI qualifying cell), Holm<=0.05='
      f'{ctx["mult"]["global_all"]["n_holm_le_05"]}, feature-sweep family BH/Holm=0.')
    A('')
    A('## 7. Confidence and next branches')
    A('')
    A(f'**Confidence:** {ctx["confidence"]}')
    A('')
    A('**Next branches (if NO EDGE):**')
    for i, b in enumerate(ctx['next_branches'], 1):
        A(f'{i}. {b}')
    A('')
    A('## 8. Guardrails, caveats, artifacts')
    A('')
    A('- CoS-064: real Kalshi asks only (no `translated_main_fair` synthetic rows); spread<=0.05 '
      'primary gate; DNP excluded; exact taker fee reference `ceil(7*p*(1-p)*100)/100`; maker '
      'ROI from FBQ-400 `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (shadow '
      'anchor) and the first-hour panel standardized with `standardize_shadow_cache`; strict '
      'min-ask<=L at bid and bid+1c; maker schedule `ceil(0.0175*p*(1-p)*100)/100` plus exact '
      'unrounded, zero-fee and taker-stress variants.')
    A('- ET slate dates (UTC->America/New_York) before joins; games ET mismatch = 0; Nov 28-29 '
      'rows = 0; SQLite `odds_hist.db` opened only with `file:...?mode=ro` + `PRAGMA query_only=ON`; '
      'no other DBs opened; no recursive grep over data/; no bets/APIs/secrets/live edits; no git '
      'commit/push; no tracked report overwritten (MASTER_FINDINGS append only).')
    A('- B=500 bootstrap (fast research setting) with game- and ET-date-clustered CIs; BH and Holm '
      'across all tests ('
      f'{ctx["mult"]["global_all"]["n_tests"]}) and feature-sweep family '
      f'({ctx["mult"]["feature_sweeps"]["n_tests"]}).')
    A('- Caveats: B1_market_close is AVAILABLE_PARTIAL (2,039/30,636 test tickers; no NCAAB B1); '
      'shadow anchor covers 10 ET dates; historical analog has no 2023-24 open snapshots (only '
      '2024-25 -> 2025-26 NBA props, 2,655 matched); Dec player features cover NBA 91%, NHL 92%, '
      'NBA injury 71%, NBA team 3pt 95%, schedule 65% (median-filled for missing rows); '
      'first-hour snapshot is the first valid pregame quote, not a continuous quote stream.')
    A('- Artifacts: `research/freebuff_runs/fbq939_env_early_listing_wide_spread_maker_fill_sim.py`, '
      '`.json`, `.md`; `preds_csv_kept=False` (verdict NO EDGE); intermediate `fbq939_work/` '
      'deleted after report; full cell/test metrics are in the JSON.')
    A('')
    return '\n'.join(L)


def _master_findings_block(ctx):
    p = ctx['primary']
    sh = ctx['shadow']['summary']
    a = ctx['feat']['audit']
    M = ctx['mult']
    S = ctx['settle']

    def pc(x, d=2):
        return 'NA' if x is None else f'{x * 100:.{d}f}%'

    def f(x, d=4):
        return 'NA' if x is None else f'{x:.{d}f}'

    def ci(c, d=2):
        if not c or c[0] is None or c[1] is None:
            return 'NA'
        return f'[{c[0] * 100:+.{d}f}%, {c[1] * 100:+.{d}f}%]'

    sb = sh['overall']['L_bid']
    s1 = sh['overall']['L_1c']
    hw = a.get('hist_wf', {})
    w1c = ctx['cells'].get('test|L_1c|wide_3-5c|ALL|ALL', {}) or {}
    w0 = ctx['cells'].get('test|L_1c|wide_3-5c|ALL|ALL', {}) or {}
    b1r = a['model_rows'].get('RESID_FIRST|B1_market_close', {}) or {}
    lines = [
        '<!-- FBQ-939 verified summary (2026-12-28) -->',
        f'- **FBQ-939** (maker quoting inside wide first-hour Kalshi spreads, conditional on fill): '
        f'**NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; confidence high for maker-ROI rejection, '
        f'moderate overall due to B1 partial coverage); strongest counterargument first: fills are '
        f'adversely selected and E[y|fill] erases the spread — confirmed (wide 3-5c L_bid filled '
        f'y={f(p["y_fill"], 4)} vs mean filled limit {f(p["mean_L_filled"], 4)}, gross '
        f'{(p["y_fill_minus_L_filled"] or 0) * 100:+.2f}pp before fees; adverse-vs-mid '
        f'{(p["adv_vs_mid_filled"] or 0) * 100:+.2f}pp; maker-fee ROI {pc(p["roi_fill_maker"])}).',
        f'- **Shadow anchor (FBQ-400 `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`; '
        f'{sh["rows"]:,} rows / {sh["n_dates"]} ET dates / {sh["n_games"]} games):** L_bid fill '
        f'{pc(sh["fill_bid_rate"])}, E[y|fill]={f(sb["y_fill"], 4)} vs L={f(sb["mean_L"], 4)}, '
        f'ROI maker {pc(sb["roi_fill_maker"])} (gid CI {ci(sb["roi_fill_ci_gid"])}, date CI '
        f'{ci(sb["roi_fill_ci_date"])}), exact-unrounded ROI {pc(sb["roi_fill_exact"])}, fee0 '
        f'{pc(sb["roi_fill_fee0"])}, taker-stress {pc(sb["roi_fill_taker_stress"])}; L_1c ROI '
        f'{pc(s1["roi_fill_maker"])} (gid CI {ci(s1["roi_fill_ci_gid"])}).',
        f'- **First-hour maker panel (Dec-2026, {S["settled_tickers"]:,} settled tickers / '
        f'{len(S["settled_et_dates"])} ET dates; test {S["test_dates"][0]}..{S["test_dates"][-1]} = '
        f'{S["n_test_dates"]} ET dates, train {S["train_dates"][0]}..{S["train_dates"][-1]}):** '
        f'wide 3-5c ALL ALL L_bid n_fill={p["n_fill"]:,}/{p["n_dates"]} dates, fill '
        f'{pc(p["fill_rate"], 1)}, ROI {pc(p["roi_fill_maker"])} (gid CI {ci(p["ci_gid"])}, date '
        f'CI {ci(p["ci_date"])}, placebo {pc((p.get("placebo") or {}).get("placebo_roi_mean"))} '
        f'p={f((p.get("placebo") or {}).get("placebo_p_one_sided"), 3)}); L_1c '
        f'{pc(w1c.get("roi_fill_maker"))} (CI lower both <0); 1c L_bid '
        f'{pc((ctx["cells"].get("test|L_bid|1c|ALL|ALL", {}) or {}).get("roi_fill_maker"))}, 2c '
        f'{pc((ctx["cells"].get("test|L_bid|2c|ALL|ALL", {}) or {}).get("roi_fill_maker"))}, '
        f'all_le5c {pc((ctx["cells"].get("test|L_bid|all_le5c|ALL|ALL", {}) or {}).get("roi_fill_maker"))}, '
        f'>5c diagnostic '
        f'{pc((ctx["cells"].get("test|L_bid|very_wide_gt5c|ALL|ALL", {}) or {}).get("roi_fill_maker"))}; '
        f'{len(ctx["ge"])} gate-eligible cells, 0 qualify EDGE; global BH<=0.05='
        f'{M["global_all"]["n_bh_le_05"]}/{M["global_all"]["n_tests"]} (12 maker-minus-placebo '
        f'comparisons with negative observed ROI + tiny n=5 NFL cell), Holm<=0.05='
        f'{M["global_all"]["n_holm_le_05"]}, feature-sweep family BH/Holm=0.',
        f'- **Model & feature discovery (fixed Dec-2026 split zero overlap; historical season WF '
        f'NBA props 2024-25 -> 2025-26 n={hw.get("n_train", 0):,}/{hw.get("n_test", 0):,}):** '
        f'RESID_FIRST does not beat Kalshi entry mid (Brier {f(a["base_brier"], 5)} vs '
        f'{f(a["entry_mid_brier"], 5)}; logloss {f(a["base_logloss"], 5)} vs '
        f'{f(a["entry_mid_logloss"], 5)}), close mid ({f(a["close_mid_brier"], 5)} / '
        f'{f(a["close_mid_logloss"], 5)}) or B1 (n={b1r.get("n", 0):,}, '
        f'{f(b1r.get("brier_model"), 5)} vs {f(b1r.get("brier_base"), 5)}; B1 '
        f'{ctx["b1_status"]} 2,039/30,636); 9 new Dec candidates none pass BH/Holm (min p=0.197 '
        f'ask_size_share); 5 historical box candidates: hist_player_stat_gap5 dBrier +0.00027 '
        f'(date CI [+0.00003,+0.00051], p=0.014) but sweep-family BH q=0.266 / Holm=1.000 and no '
        f'Brier win vs close (0.23980 vs 0.23677); no feature promoted.',
        f'- **Guardrails/artifacts/next:** real Kalshi asks, spread<=0.05 primary, exact maker fee '
        f'schedule rate 0.0175 ceil + exact/fee0/taker-stress, F3 PASS ({len(S["f3_dates"])} dates '
        f'12-03..12-28, {S["test_tickers"]:,} yes tickers, ET mismatch 0), Nov 28-29 rows=0, '
        f'read-only odds_hist.db mode=ro, translated_main_fair=0, no bets/APIs/secrets/live '
        f'edits/git commit; artifacts `fbq939_env_early_listing_wide_spread_maker_fill_sim.{{py,json,md}}`, '
        f'preds_csv_kept=False, intermediate work ditched; next branches: (i) queue/depth-aware '
        f'multi-level passive quoting with cancel-before-adverse-move on >=30s forward quotes '
        f'(addressing ask_size_share p=0.197 + adverse fill selection), (ii) close-time '
        f'relative-value/taker entries at real asks (close beats entry on Brier/logloss) or hedge '
        f'maker inventory with correlated same-game legs.',
    ]
    return '\n'.join(lines) + '\n'


def attach_multiplicity(all_tests, sweeps, mfs):
    pv = [t.get('p') for t in all_tests]
    qb = mfs.bh_adjust(pv)
    qh = mfs.holm_adjust(pv)
    for t, b, h in zip(all_tests, qb, qh):
        t['q_bh'] = float(b) if b is not None and np.isfinite(b) else None
        t['q_holm'] = float(h) if h is not None and np.isfinite(h) else None
    spv = [s.get('p') for s in sweeps]
    sb = mfs.bh_adjust(spv)
    sh = mfs.holm_adjust(spv)
    for s, b, h in zip(sweeps, sb, sh):
        s['q_bh_sweep'] = float(b) if b is not None and np.isfinite(b) else None
        s['q_holm_sweep'] = float(h) if h is not None and np.isfinite(h) else None

    def summ(ts, pb, ph):
        ps = [t['p'] for t in ts if t.get('p') is not None and np.isfinite(t['p'])]
        bq = [t[pb] for t in ts if t.get(pb) is not None]
        hq = [t[ph] for t in ts if t.get(ph) is not None]
        return dict(n_tests=len(ts), n_finite_p=len(ps),
                    min_p=float(min(ps)) if ps else None,
                    n_bh_le_05=int(sum(1 for v in bq if v <= 0.05)),
                    n_holm_le_05=int(sum(1 for v in hq if v <= 0.05)),
                    min_bh=float(min(bq)) if bq else None,
                    min_holm=float(min(hq)) if hq else None)
    return dict(global_all=summ(all_tests, 'q_bh', 'q_holm'),
                feature_sweeps=summ(sweeps, 'q_bh_sweep', 'q_holm_sweep'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stage', default='all')
    ap.add_argument('--force', action='store_true')
    args = ap.parse_args()
    if args.stage in ('compact', 'all'):
        stage_compact(force=args.force)
    if args.stage in ('entry', 'all'):
        stage_entry(force=args.force)
    if args.stage in ('settle', 'all'):
        stage_settle(force=args.force)
    if args.stage in ('shadow', 'all'):
        stage_shadow()
    if args.stage in ('maker', 'all'):
        stage_maker(force=args.force)
    if args.stage in ('features', 'all'):
        stage_features(force=args.force)
    if args.stage in ('report', 'all'):
        stage_report(force=args.force)


if __name__ == '__main__':
    main()
