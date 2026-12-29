#!/usr/bin/env python3
"""FBQ-015: Pace, game-total, and blowout-margin correlation regimes (NBA/NHL/NFL).

Read-only inputs (no writes outside research/freebuff_runs/):
  data/odds_hist.db  (sqlite URI mode=ro only; player prop best prices)
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fs_nhl_dataset.parquet
  research/freebuff_runs/fs_nhl_contracts_features.parquet
  research/freebuff_runs/fs_nfl_dataset.parquet
  research/freebuff_runs/fs_nfl_contracts_features.parquet
  research/freebuff_runs/corr_legs.parquet (checked for schema only)

Outputs:
  fbq015_legs.parquet
  fbq015_pair_stats.csv
  fbq015_stack_stats.csv
  fbq015_walkforward.csv
  fbq015_pace_blowout_corr.json
"""
import itertools
import json
import math
import os
import re
import sqlite3
import time
import unicodedata
import zlib

import numpy as np
import pandas as pd

OUT = '/workspace/master-betting/research/freebuff_runs'
DB_PATH = '/workspace/master-betting/data/odds_hist.db'
SEED = 20261216
B_BOOT_PAIR = 400
B_BOOT_STACK = 800
SEASONS = ['2023-24', '2024-25', '2025-26']


def stable_hash(obj):
    """Process-independent integer hash for reproducible bootstrap seeds."""
    return zlib.crc32(repr(obj).encode('utf-8')) & 0xFFFFFFFF


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def norm_name(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z ]', ' ', s)
    toks = [t for t in s.split() if t not in ('jr', 'sr', 'ii', 'iii', 'iv', 'v')]
    return ''.join(toks)


def am2prob(x):
    x = np.asarray(x, dtype=float)
    out = np.empty_like(x)
    pos = x > 0
    out[pos] = 100.0 / (x[pos] + 100.0)
    out[~pos] = (-x[~pos]) / ((-x[~pos]) + 100.0)
    return out


def fee_kalshi(p):
    """Kalshi-style rounded-up fee in dollars per $1 contract: ceil(7*p*(1-p))/100."""
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.where((p <= 0) | (p >= 1), 0.0, np.ceil(7.0 * p * (1.0 - p)) / 100.0)


def fee_cont(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return 0.07 * p * (1.0 - p)


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    order = np.argsort(pv)
    m = len(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    ranked = np.clip(ranked, 0, 1)
    out = np.empty(m)
    out[order] = ranked
    q[ok] = out
    return q


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    order = np.argsort(pv)
    m = len(pv)
    ranked = pv[order] * (m - np.arange(1, m + 1) + 1)
    ranked = np.maximum.accumulate(ranked)
    ranked = np.clip(ranked, 0, 1)
    out = np.empty(m)
    out[order] = ranked
    q[ok] = out
    return q


def p_two_sided_boot(draws, threshold=0.0):
    a = np.asarray(draws, dtype=float)
    a = a[np.isfinite(a)]
    if len(a) == 0:
        return np.nan
    return float(min(1.0, 2.0 * min((np.sum(a <= threshold) + 1) / (len(a) + 1),
                                    (np.sum(a >= threshold) + 1) / (len(a) + 1))))


# ---------------------------------------------------------------------------
# Odds history best prices (strictly read-only)
# ---------------------------------------------------------------------------
def load_odds_best():
    con = sqlite3.connect(f'file:{DB_PATH}?mode=ro', uri=True)
    frames = []
    for sp, short in [('basketball_nba', 'NBA'), ('americanfootball_nfl', 'NFL'),
                      ('icehockey_nhl', 'NHL')]:
        q = """SELECT event_id, commence_time, snapshot_ts, book, market, player, line,
                      over_price, under_price
               FROM prop_lines
               WHERE sport=? AND snapshot_ts <= commence_time
                 AND over_price IS NOT NULL AND under_price IS NOT NULL"""
        d = pd.read_sql_query(q, con, params=[sp])
        d['sport'] = short
        frames.append(d)
        log('odds_hist read', sp, len(d))
    con.close()
    d = pd.concat(frames, ignore_index=True)
    d['po'] = am2prob(d['over_price'].values)
    d['pu'] = am2prob(d['under_price'].values)
    d = d.sort_values('snapshot_ts')
    last = d.groupby(['sport', 'event_id', 'market', 'player', 'line', 'book'], as_index=False).last()
    agg = last.groupby(['sport', 'event_id', 'market', 'player', 'line'], as_index=False).agg(
        best_po=('po', 'min'), best_pu=('pu', 'min'),
        cons_po=('po', 'median'), cons_pu=('pu', 'median'),
        nbooks=('book', 'nunique'), commence=('commence_time', 'first'))
    agg['date'] = (pd.to_datetime(agg['commence'], utc=True) - pd.Timedelta(hours=12)).dt.strftime('%Y-%m-%d')
    agg['player_norm'] = agg['player'].map(norm_name)
    log('odds_hist aggregated lines', len(agg), agg.groupby('sport').size().to_dict())
    return agg


# ---------------------------------------------------------------------------
# Leg construction
# ---------------------------------------------------------------------------
def add_side_rows(base, sport):
    """base has one row per prop; return YES+NO leg rows."""
    yes = base.copy()
    yes['side'] = 'YES'
    no = base.copy()
    no['side'] = 'NO'
    out = pd.concat([yes, no], ignore_index=True)
    return out


def build_nba_legs(odds_agg):
    d = pd.read_parquet(f'{OUT}/fs_nba_base.parquet')
    d = d[d['season'].isin(SEASONS)].copy()
    d['date'] = d['date_et'].astype(str)
    d['gid'] = d['gid'].astype(str)
    d['event_id'] = d['event_id'].astype(str)
    d['pid'] = d['pid'].astype(str)
    d['player_key'] = d['player'].astype(str).str.lower().str.strip()
    mk = {'player_points': 'points', 'player_rebounds': 'rebounds',
          'player_assists': 'assists', 'player_threes': 'threes'}
    d['market'] = d['market'].map(mk).fillna(d['market'].astype(str))
    d['team'] = d['team'].astype(str)
    d['opp'] = d['opp'].astype(str)
    d['is_home'] = (d['h'].astype(str) == d['team']).astype(int)
    d['is_starter'] = (d['starter_pf'] == 1).astype(int)
    d['line'] = pd.to_numeric(d['line'], errors='coerce')
    d['actual'] = pd.to_numeric(d['actual'], errors='coerce')
    d = d[d['line'].notna() & d['actual'].notna()].copy()
    # no ties on half lines
    d['hit_yes'] = (d['actual'] > d['line']).astype(int)
    d['hit_no'] = (d['actual'] < d['line']).astype(int)
    d['fair_yes'] = pd.to_numeric(d['nv_over'], errors='coerce')
    d['ask_yes'] = pd.to_numeric(d['po'], errors='coerce')
    d['ask_no'] = pd.to_numeric(d['pu'], errors='coerce')
    d['best_yes'] = pd.to_numeric(d['best_po'], errors='coerce')
    d['best_no'] = pd.to_numeric(d['best_pu'], errors='coerce')
    # fill missing best with consensus ask
    d['best_yes'] = d['best_yes'].fillna(d['ask_yes'])
    d['best_no'] = d['best_no'].fillna(d['ask_no'])
    d['fair_no'] = 1.0 - d['fair_yes']
    # game-level fields
    g = d.groupby('gid').agg(
        season=('season', 'first'), date=('date', 'first'),
        spread_proxy_home=('spread_proxy_home', 'first'),
        pace_game=('pace_game', 'first'),
        home_team=('h', 'first'), away_team=('a', 'first'),
    ).reset_index()
    g['abs_spread'] = g['spread_proxy_home'].abs()
    g['total_proxy'] = g['pace_game']
    g['favorite_team'] = np.where(g['spread_proxy_home'] >= 0, g['home_team'], g['away_team'])
    # per-season total proxy deciles (top/bottom 10%) using pregame pace only
    g['high_total'] = False
    g['low_total'] = False
    for s, x in g.groupby('season'):
        hi = x['total_proxy'].quantile(0.9)
        lo = x['total_proxy'].quantile(0.1)
        g.loc[x.index, 'high_total'] = x['total_proxy'] >= hi
        g.loc[x.index, 'low_total'] = x['total_proxy'] <= lo
    g['blowout_spread'] = g['abs_spread'] >= 10.0
    g['tight_spread'] = g['abs_spread'] <= 3.0
    d = d.merge(g[['gid', 'abs_spread', 'total_proxy', 'favorite_team',
                   'high_total', 'low_total', 'blowout_spread', 'tight_spread']],
                on='gid', how='left', validate='many_to_one')
    d['is_favorite_team'] = (d['team'] == d['favorite_team']).astype(int)
    d['margin_actual'] = pd.to_numeric(d.get('margin_actual'), errors='coerce')
    # Build side-specific rows
    common = ['season', 'date', 'gid', 'event_id', 'pid', 'player_key', 'market', 'line',
              'team', 'opp', 'is_home', 'is_starter', 'is_favorite_team', 'abs_spread',
              'total_proxy', 'margin_actual', 'blowout_spread', 'tight_spread',
              'high_total', 'low_total']
    yes = d[common].copy()
    yes['side'] = 'YES'; yes['hit'] = d['hit_yes'].values
    yes['fair'] = d['fair_yes'].values; yes['ask'] = d['ask_yes'].values; yes['best'] = d['best_yes'].values
    no = d[common].copy()
    no['side'] = 'NO'; no['hit'] = d['hit_no'].values
    no['fair'] = d['fair_no'].values; no['ask'] = d['ask_no'].values; no['best'] = d['best_no'].values
    yes['sport'] = 'NBA'; no['sport'] = 'NBA'
    out = pd.concat([yes, no], ignore_index=True)
    # odds_hist coverage check for NBA
    o = odds_agg[odds_agg.sport == 'NBA'][['event_id', 'market', 'player_norm', 'line', 'best_po']].rename(
        columns={'event_id': 'event_id_o', 'market': 'market_o', 'line': 'line_o'})
    out['player_norm'] = out['player_key'].map(norm_name)
    mk_back = {'points': 'player_points', 'rebounds': 'player_rebounds',
               'assists': 'player_assists', 'threes': 'player_threes'}
    out['market_full'] = out['market'].map(mk_back)
    chk = out[out.side == 'YES'].merge(
        o, left_on=['event_id', 'market_full', 'player_norm', 'line'],
        right_on=['event_id_o', 'market_o', 'player_norm', 'line_o'], how='left')
    odds_cov = float(chk['best_po'].notna().mean())
    out = out.drop(columns=['player_norm', 'market_full'])
    meta = dict(nba_odds_hist_match_yes=odds_cov, nba_game_lines='proxy: spread_proxy_home from strictly prior team ratings; total proxy=pace_game (pregame prior pace)')
    return out, meta


def match_odds_contract(legs, odds_agg, sport_short):
    o = odds_agg[odds_agg.sport == sport_short].copy()
    # resolve duplicate normalized keys by max nbooks
    o = o.sort_values('nbooks', ascending=False).drop_duplicates(
        ['date', 'player_norm', 'market', 'line'])
    o = o[['date', 'player_norm', 'market', 'line', 'best_po', 'best_pu',
           'cons_po', 'cons_pu', 'nbooks']].rename(
        columns={'date': 'date_o', 'market': 'market_o', 'line': 'line_o'})
    legs['date_s'] = legs['date'].astype(str)
    legs['player_norm'] = legs['player_key'].map(norm_name)
    m = legs.merge(o, left_on=['date_s', 'player_norm', 'market', 'line'],
                   right_on=['date_o', 'player_norm', 'market_o', 'line_o'], how='left')
    cov = float(m['best_po'].notna().mean())
    return m, cov


def add_total_regimes(g):
    g['high_total'] = False
    g['low_total'] = False
    for s, x in g.groupby('season'):
        hi = x['total_proxy'].quantile(0.9)
        lo = x['total_proxy'].quantile(0.1)
        g.loc[x.index, 'high_total'] = x['total_proxy'] >= hi
        g.loc[x.index, 'low_total'] = x['total_proxy'] <= lo
    return g


def build_nfl_legs(odds_agg):
    d = pd.read_parquet(f'{OUT}/fs_nfl_contracts_features.parquet')
    d = d[d['modal'] == True].copy()
    d = d[d['nfl_season'].isin([2023, 2024, 2025])].copy()
    d['season'] = d['nfl_season'].map({2023: '2023-24', 2024: '2024-25', 2025: '2025-26'})
    d['date'] = pd.to_datetime(d['date']).dt.strftime('%Y-%m-%d')
    d['gid'] = d['gid'].astype(str)
    d['event_id'] = d['event_id'].astype(str)
    d['pid'] = d['pid'].astype(str)
    d['player_key'] = d['player'].astype(str).str.lower().str.strip()
    d['market'] = d['market'].astype(str)
    d['line'] = pd.to_numeric(d['line'], errors='coerce')
    d['actual'] = pd.to_numeric(d['actual'], errors='coerce')
    d['y'] = pd.to_numeric(d['y'], errors='coerce')
    d = d[d['line'].notna() & d['actual'].notna() & d['y'].notna()].copy()
    d['hit_yes'] = (d['y'] > 0.5).astype(int)
    # integrity check
    calc = (d['actual'] > d['line']).astype(int)
    y_match = float((calc == d['hit_yes']).mean())
    d['hit_no'] = 1 - d['hit_yes']
    d['home_team'] = d['home_team'].astype(str)
    d['away_team'] = d['away_team'].astype(str)
    d['is_home'] = (d['home_flag'] > 0.5).astype(int)
    d['team'] = np.where(d['is_home'] == 1, d['home_team'], d['away_team'])
    d['opp'] = np.where(d['is_home'] == 1, d['away_team'], d['home_team'])
    skill = (d['is_qb'] + d['is_rb'] + d['is_wr'] + d['is_te']) > 0
    d['is_starter'] = (skill & (d['snap_pct_ewm5'] >= 0.5)).astype(int)
    # prices
    over_dec = pd.to_numeric(d['over_decimal'], errors='coerce')
    under_dec = pd.to_numeric(d['under_decimal'], errors='coerce')
    d = d[over_dec.notna() & under_dec.notna() & (over_dec > 1) & (under_dec > 1)].copy()
    over_dec = pd.to_numeric(d['over_decimal'], errors='coerce').values
    under_dec = pd.to_numeric(d['under_decimal'], errors='coerce').values
    qo = 1.0 / over_dec
    qu = 1.0 / under_dec
    fo = qo / (qo + qu)
    fu = qu / (qo + qu)
    d['fair_yes'] = fo; d['fair_no'] = fu
    d['ask_yes'] = qo; d['ask_no'] = qu
    # game lines
    d['spread_line'] = pd.to_numeric(d['spread_line'], errors='coerce')
    d['total_line'] = pd.to_numeric(d['total_line'], errors='coerce')
    d['abs_spread'] = d['spread_line'].abs()
    d['total_proxy'] = d['total_line']
    d['favorite_team'] = np.where(d['spread_line'] <= 0, d['home_team'], d['away_team'])
    d['is_favorite_team'] = (d['team'] == d['favorite_team']).astype(int)
    d['blowout_spread'] = d['abs_spread'] >= 7.0
    d['tight_spread'] = d['abs_spread'] <= 3.0
    # match odds_hist best prices
    d = d.reset_index(drop=True)
    d, cov = match_odds_contract(d, odds_agg, 'NFL')
    d['best_yes'] = d['best_po'].fillna(d['ask_yes'])
    d['best_no'] = d['best_pu'].fillna(d['ask_no'])
    # per-season total deciles on unique games in modal universe
    g = d[['gid', 'season', 'total_proxy']].drop_duplicates('gid').copy()
    g = add_total_regimes(g)
    d = d.merge(g[['gid', 'high_total', 'low_total']], on='gid', how='left', validate='many_to_one')
    d['margin_actual'] = np.nan
    common = ['season', 'date', 'gid', 'event_id', 'pid', 'player_key', 'market', 'line',
              'team', 'opp', 'is_home', 'is_starter', 'is_favorite_team', 'abs_spread',
              'total_proxy', 'margin_actual', 'blowout_spread', 'tight_spread',
              'high_total', 'low_total']
    yes = d[common].copy(); yes['side'] = 'YES'; yes['sport'] = 'NFL'
    yes['hit'] = d['hit_yes'].values; yes['fair'] = d['fair_yes'].values
    yes['ask'] = d['ask_yes'].values; yes['best'] = d['best_yes'].values
    no = d[common].copy(); no['side'] = 'NO'; no['sport'] = 'NFL'
    no['hit'] = d['hit_no'].values; no['fair'] = d['fair_no'].values
    no['ask'] = d['ask_no'].values; no['best'] = d['best_no'].values
    out = pd.concat([yes, no], ignore_index=True)
    meta = dict(nfl_odds_hist_match=cov, nfl_y_vs_actual_match=y_match)
    return out, meta


def build_nhl_legs(odds_agg):
    d = pd.read_parquet(f'{OUT}/fs_nhl_contracts_features.parquet')
    d = d[d['season'].isin(SEASONS)].copy()
    med = d.groupby(['gid', 'pid', 'stat'])['line'].transform('median')
    d['alt_dist_main'] = (d['line'] - med).abs()
    d = d[d['alt_dist_main'] < 1e-9].copy()
    d['gid'] = d['gid'].astype(str)
    d['event_id'] = d['event_id'].astype(str)
    d['pid'] = d['pid'].astype(str)
    d['date'] = pd.to_datetime(d['date']).dt.strftime('%Y-%m-%d')
    d['player_key'] = d['player'].astype(str).str.lower().str.strip()
    d['market'] = d['market'].astype(str)
    d['line'] = pd.to_numeric(d['line'], errors='coerce')
    d['actual'] = pd.to_numeric(d['actual'], errors='coerce')
    d['y'] = pd.to_numeric(d['y'], errors='coerce')
    d = d[d['line'].notna() & d['actual'].notna() & d['y'].notna()].copy()
    d['hit_yes'] = (d['y'] > 0.5).astype(int)
    calc = (d['actual'] > d['line']).astype(int)
    y_match = float((calc == d['hit_yes']).mean())
    d['hit_no'] = 1 - d['hit_yes']
    # team/opp/starter from fs_nhl_dataset
    nd = pd.read_parquet(f'{OUT}/fs_nhl_dataset.parquet',
                         columns=['gid', 'pid', 'team', 'opp', 'pos', 'pos_D', 'home',
                                  'toi_prior', 'close_p_ml', 'close_tot', 'date', 'season'])
    nd['gid'] = nd['gid'].astype(str); nd['pid'] = nd['pid'].astype(str)
    nd = nd[nd['season'].isin(SEASONS)].copy()
    nd['pos_D'] = (nd['pos'] == 'D').astype(int)
    nd['rank'] = nd.groupby(['gid', 'team', 'pos_D'])['toi_prior'].rank(ascending=False, method='first')
    nd['is_starter_nhl'] = np.where(nd['pos_D'] == 1, nd['rank'] <= 4, nd['rank'] <= 6).astype(int)
    # GAME-LEVEL close_p_ml / home team
    gg = nd.groupby('gid').agg(
        close_p_ml=('close_p_ml', 'first'), close_tot=('close_tot', 'first'),
        season=('season', 'first'), date=('date', 'first'),
    ).reset_index()
    hm = nd[nd['home'] == 1].drop_duplicates('gid')[['gid', 'team']].rename(columns={'team': 'home_team'})
    gg = gg.merge(hm, on='gid', how='left')
    gg['fav_prob'] = np.maximum(gg['close_p_ml'], 1 - gg['close_p_ml'])
    gg['blowout_spread'] = gg['fav_prob'] >= 0.62
    gg['tight_spread'] = gg['fav_prob'] <= 0.55
    gg['total_proxy'] = gg['close_tot']
    gg = add_total_regimes(gg)
    ndm = nd[['gid', 'pid', 'team', 'opp', 'is_starter_nhl']].drop_duplicates(['gid', 'pid'])
    d = d.merge(ndm, on=['gid', 'pid'], how='left', validate='many_to_one')
    d['is_home'] = pd.to_numeric(d['home'], errors='coerce').fillna(0).astype(int)
    d['is_starter'] = d['is_starter_nhl'].fillna(0).astype(int)
    d = d.merge(gg[['gid', 'fav_prob', 'blowout_spread', 'tight_spread', 'high_total', 'low_total',
                    'total_proxy', 'home_team', 'close_p_ml']].rename(columns={'close_p_ml': 'close_p_ml_g'}),
                on='gid', how='left', validate='many_to_one')
    away_team = np.where(d['team'] == d['home_team'], d['opp'], d['team'])
    d['favorite_team'] = np.where(d['close_p_ml_g'] >= 0.5, d['home_team'], away_team)
    d['is_favorite_team'] = (d['team'] == d['favorite_team']).astype(int)
    d['abs_spread'] = d['fav_prob']  # proxy record
    # prices
    over_dec = pd.to_numeric(d['over_decimal'], errors='coerce')
    under_dec = pd.to_numeric(d['under_decimal'], errors='coerce')
    d = d[over_dec.notna() & under_dec.notna() & (over_dec > 1) & (under_dec > 1)].copy()
    over_dec = pd.to_numeric(d['over_decimal'], errors='coerce').values
    under_dec = pd.to_numeric(d['under_decimal'], errors='coerce').values
    qo = 1.0 / over_dec; qu = 1.0 / under_dec
    fo = qo / (qo + qu); fu = qu / (qo + qu)
    d['fair_yes'] = fo; d['fair_no'] = fu
    d['ask_yes'] = qo; d['ask_no'] = qu
    d = d.reset_index(drop=True)
    d, cov = match_odds_contract(d, odds_agg, 'NHL')
    d['best_yes'] = d['best_po'].fillna(d['ask_yes'])
    d['best_no'] = d['best_pu'].fillna(d['ask_no'])
    d['margin_actual'] = np.nan
    common = ['season', 'date', 'gid', 'event_id', 'pid', 'player_key', 'market', 'line',
              'team', 'opp', 'is_home', 'is_starter', 'is_favorite_team', 'abs_spread',
              'total_proxy', 'margin_actual', 'blowout_spread', 'tight_spread',
              'high_total', 'low_total']
    yes = d[common].copy(); yes['side'] = 'YES'; yes['sport'] = 'NHL'
    yes['hit'] = d['hit_yes'].values; yes['fair'] = d['fair_yes'].values
    yes['ask'] = d['ask_yes'].values; yes['best'] = d['best_yes'].values
    no = d[common].copy(); no['side'] = 'NO'; no['sport'] = 'NHL'
    no['hit'] = d['hit_no'].values; no['fair'] = d['fair_no'].values
    no['ask'] = d['ask_no'].values; no['best'] = d['best_no'].values
    out = pd.concat([yes, no], ignore_index=True)
    meta = dict(nhl_odds_hist_match=cov, nhl_y_vs_actual_match=y_match,
                nhl_spread_note='no pregame puck-line spread in allowed derived files; favorite strength proxy = max(close_p_ml, 1-close_p_ml), strong>=0.62, tight<=0.55',
                nhl_total_note='closing total is discrete (5.5/6.0/6.5); top/bottom decile quantile rules collapse to 6.5 / 5.5 tiers')
    return out, meta


# ---------------------------------------------------------------------------
# Pair statistics
# ---------------------------------------------------------------------------
PAIR_COLS = ['n', 'sh1', 'sh2', 'sh12', 'sf1', 'sf2', 'sf12', 'sb12', 'sa12',
             'sh1f2', 'sf1h2', 'sf1sq', 'sf2sq', 'sh1f1', 'sh2f2']


def zero_pair():
    return {c: 0.0 for c in PAIR_COLS}


def add_pair_sums(dst, src):
    for c in PAIR_COLS:
        dst[c] += src[c]


def pair_from_arrays(h1, h2, f1, f2, b1, b2, a1, a2):
    d = zero_pair()
    n = len(h1)
    if n == 0:
        return d
    d['n'] = float(n)
    d['sh1'] = float(np.sum(h1)); d['sh2'] = float(np.sum(h2))
    d['sh12'] = float(np.sum(h1 * h2))
    d['sf1'] = float(np.sum(f1)); d['sf2'] = float(np.sum(f2))
    d['sf12'] = float(np.sum(f1 * f2))
    d['sb12'] = float(np.sum(b1 * b2)); d['sa12'] = float(np.sum(a1 * a2))
    d['sh1f2'] = float(np.sum(h1 * f2)); d['sf1h2'] = float(np.sum(f1 * h2))
    d['sf1sq'] = float(np.sum(f1 * f1)); d['sf2sq'] = float(np.sum(f2 * f2))
    d['sh1f1'] = float(np.sum(h1 * f1)); d['sh2f2'] = float(np.sum(h2 * f2))
    return d


def same_side_pairs(legs, side):
    """legs arrays dict for side; return pair sums for unordered distinct-player pairs."""
    n = len(legs['h'])
    if n < 2:
        return zero_pair()
    iu = np.triu_indices(n, 1)
    mask = legs['pid'][iu[0]] != legs['pid'][iu[1]]
    i0 = iu[0][mask]; i1 = iu[1][mask]
    if len(i0) == 0:
        return zero_pair()
    return pair_from_arrays(legs['h'][i0], legs['h'][i1],
                            legs['f'][i0], legs['f'][i1],
                            legs['b'][i0], legs['b'][i1],
                            legs['a'][i0], legs['a'][i1])


def cross_pairs(A, B, same_team=False):
    nA, nB = len(A['h']), len(B['h'])
    if nA == 0 or nB == 0:
        return zero_pair()
    mask = np.ones((nA, nB), dtype=bool)
    if same_team:
        mask &= (A['pid'][:, None] != B['pid'][None, :])
    ii, jj = np.nonzero(mask)
    if len(ii) == 0:
        return zero_pair()
    return pair_from_arrays(A['h'][ii], B['h'][jj],
                            A['f'][ii], B['f'][jj],
                            A['b'][ii], B['b'][jj],
                            A['a'][ii], B['a'][jj])


def build_pair_game_rows(legs):
    """Return DataFrame with one row per game x pairtype x side_combo."""
    rows = []
    legs = legs.copy()
    legs['gid'] = legs['gid'].astype(str)
    for (sport, gid), g in legs.groupby(['sport', 'gid'], sort=False):
        gs = g[g['is_starter'] == 1]
        if len(gs) == 0:
            continue
        meta = g.iloc[0]
        season = str(meta['season']); date = str(meta['date'])
        blow = bool(meta['blowout_spread']); tight = bool(meta['tight_spread'])
        hi = bool(meta['high_total']); lo = bool(meta['low_total'])
        teams = sorted(gs['team'].astype(str).unique())
        # build per-team side arrays
        team_arrays = {}
        for tm in teams:
            sub = gs[gs['team'].astype(str) == tm]
            arrs = {}
            for side in ['YES', 'NO']:
                x = sub[sub['side'] == side]
                arrs[side] = dict(
                    h=x['hit'].to_numpy(float), f=x['fair'].to_numpy(float),
                    b=x['best'].to_numpy(float), a=x['ask'].to_numpy(float),
                    pid=x['pid'].astype(str).to_numpy())
            team_arrays[tm] = arrs
        # same team pooled, favorite-only, dog-only
        acc_same = {c: zero_pair() for c in ['no_no', 'yes_yes', 'mixed']}
        acc_fav = {c: zero_pair() for c in ['no_no', 'yes_yes', 'mixed']}
        acc_dog = {c: zero_pair() for c in ['no_no', 'yes_yes', 'mixed']}
        for tm in teams:
            arrs = team_arrays[tm]
            d_no = same_side_pairs(arrs['NO'], 'NO')
            d_yes = same_side_pairs(arrs['YES'], 'YES')
            d_mix = cross_pairs(arrs['YES'], arrs['NO'], same_team=True)
            for key, d in [('no_no', d_no), ('yes_yes', d_yes), ('mixed', d_mix)]:
                add_pair_sums(acc_same[key], d)
            isfav = bool(gs.loc[gs['team'].astype(str) == tm, 'is_favorite_team'].iloc[0] == 1)
            if isfav:
                for key, d in [('no_no', d_no), ('yes_yes', d_yes), ('mixed', d_mix)]:
                    add_pair_sums(acc_fav[key], d)
            else:
                for key, d in [('no_no', d_no), ('yes_yes', d_yes), ('mixed', d_mix)]:
                    add_pair_sums(acc_dog[key], d)
        # opponent pairs if 2 teams
        acc_opp = {c: zero_pair() for c in ['no_no', 'yes_yes', 'mixed']}
        if len(teams) >= 2:
            A = team_arrays[teams[0]]; B = team_arrays[teams[1]]
            acc_opp['no_no'] = cross_pairs(A['NO'], B['NO'], same_team=False)
            acc_opp['yes_yes'] = cross_pairs(A['YES'], B['YES'], same_team=False)
            m1 = cross_pairs(A['YES'], B['NO'], same_team=False)
            m2 = cross_pairs(A['NO'], B['YES'], same_team=False)
            d = zero_pair(); add_pair_sums(d, m1); add_pair_sums(d, m2)
            acc_opp['mixed'] = d
        rec_base = dict(sport=sport, gid=gid, season=season, date=date,
                        blowout_spread=blow, tight_spread=tight,
                        high_total=hi, low_total=lo)
        for pairtype, acc in [('same_team_starter', acc_same),
                              ('same_team_starter_fav', acc_fav),
                              ('same_team_starter_dog', acc_dog),
                              ('opponent_starter', acc_opp)]:
            for combo in ['no_no', 'yes_yes', 'mixed']:
                if acc[combo]['n'] > 0:
                    row = dict(rec_base); row['pairtype'] = pairtype; row['side_combo'] = combo
                    row.update(acc[combo])
                    rows.append(row)
    return pd.DataFrame(rows)


def pair_metrics_vec(mat):
    n = mat[:, 0]
    out = {}
    safe = n > 0
    inv = np.where(safe, 1.0 / np.where(safe, n, 1.0), np.nan)
    sh1 = mat[:, 1]; sh2 = mat[:, 2]; sh12 = mat[:, 3]
    sf1 = mat[:, 4]; sf2 = mat[:, 5]; sf12 = mat[:, 6]
    sb12 = mat[:, 7]; sa12 = mat[:, 8]
    sh1f2 = mat[:, 9]; sf1h2 = mat[:, 10]; sf1sq = mat[:, 11]; sf2sq = mat[:, 12]
    sh1f1 = mat[:, 13]; sh2f2 = mat[:, 14]
    h1 = sh1 * inv; h2 = sh2 * inv; joint = sh12 * inv
    f1 = sf1 * inv; f2 = sf2 * inv; fair_joint = sf12 * inv
    out['hit1'] = h1; out['hit2'] = h2; out['joint'] = joint
    out['fair_joint'] = fair_joint
    out['indep'] = h1 * h2
    out['lift'] = np.where(out['indep'] > 0, joint / out['indep'], np.nan)
    out['lift_vs_fair'] = np.where(fair_joint > 0, joint / fair_joint, np.nan)
    out['edge_vs_fair_pp'] = 100.0 * (joint - fair_joint)
    out['edge_vs_best_pp'] = 100.0 * (joint - sb12 * inv)
    out['edge_vs_ask_pp'] = 100.0 * (joint - sa12 * inv)
    den_phi = np.sqrt(np.maximum(h1 * (1 - h1) * h2 * (1 - h2), 1e-12))
    out['outcome_phi'] = (joint - h1 * h2) / den_phi
    e1 = h1 - f1; e2 = h2 - f2
    Ee1e2 = (sh12 - sh1f2 - sf1h2 + sf12) * inv
    cov = Ee1e2 - e1 * e2
    Ee1sq = (sh1 - 2 * sh1f1 + sf1sq) * inv
    Ee2sq = (sh2 - 2 * sh2f2 + sf2sq) * inv
    v1 = Ee1sq - e1 * e1
    v2 = Ee2sq - e2 * e2
    out['resid_corr'] = np.where((v1 > 0) & (v2 > 0), cov / np.sqrt(v1 * v2), np.nan)
    out['n'] = n
    return out


def summarize_pair_rows(df, group_cols, B=B_BOOT_PAIR, seed=SEED):
    out_rows = []
    for key, x in df.groupby(group_cols, sort=False):
        if not isinstance(key, tuple):
            key = (key,)
        total = x[PAIR_COLS].sum().to_numpy(float).reshape(1, -1)
        point = pair_metrics_vec(total)
        if point['n'][0] <= 0:
            continue
        cl = x.groupby('gid', sort=False)[PAIR_COLS].sum()
        C = len(cl)
        boot_ci = {}
        pvals = {}
        if C >= 2:
            S = cl.to_numpy(float)
            rng = np.random.default_rng(seed + stable_hash(tuple(map(str, key))) % 100000)
            W = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(float)
            BS = W @ S
            bm = pair_metrics_vec(BS)
            for m in ['lift_vs_fair', 'edge_vs_fair_pp', 'resid_corr', 'outcome_phi']:
                a = bm[m]
                a = a[np.isfinite(a)]
                if len(a) >= 20:
                    boot_ci[m] = (float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5)))
                else:
                    boot_ci[m] = (np.nan, np.nan)
            pvals['p_corr'] = p_two_sided_boot(bm['resid_corr'], 0.0)
            pvals['p_cal'] = p_two_sided_boot(bm['edge_vs_fair_pp'], 0.0)
        else:
            for m in ['lift_vs_fair', 'edge_vs_fair_pp', 'resid_corr', 'outcome_phi']:
                boot_ci[m] = (np.nan, np.nan)
            pvals['p_corr'] = np.nan; pvals['p_cal'] = np.nan
        row = {c: key[i] for i, c in enumerate(group_cols)}
        row.update(dict(
            n_pairs=int(point['n'][0]), n_games=int(x['gid'].nunique()),
            n_dates=int(x['date'].nunique()),
            hit1=float(point['hit1'][0]), hit2=float(point['hit2'][0]),
            joint=float(point['joint'][0]), indep=float(point['indep'][0]),
            fair_joint=float(point['fair_joint'][0]),
            lift=float(point['lift'][0]) if np.isfinite(point['lift'][0]) else np.nan,
            lift_vs_fair=float(point['lift_vs_fair'][0]) if np.isfinite(point['lift_vs_fair'][0]) else np.nan,
            lift_vs_fair_lo=boot_ci['lift_vs_fair'][0],
            lift_vs_fair_hi=boot_ci['lift_vs_fair'][1],
            edge_vs_fair_pp=float(point['edge_vs_fair_pp'][0]),
            edge_vs_fair_lo=boot_ci['edge_vs_fair_pp'][0],
            edge_vs_fair_hi=boot_ci['edge_vs_fair_pp'][1],
            edge_vs_best_pp=float(point['edge_vs_best_pp'][0]),
            edge_vs_ask_pp=float(point['edge_vs_ask_pp'][0]),
            resid_corr=float(point['resid_corr'][0]) if np.isfinite(point['resid_corr'][0]) else np.nan,
            resid_corr_lo=boot_ci['resid_corr'][0],
            resid_corr_hi=boot_ci['resid_corr'][1],
            outcome_phi=float(point['outcome_phi'][0]) if np.isfinite(point['outcome_phi'][0]) else np.nan,
            outcome_phi_lo=boot_ci['outcome_phi'][0],
            outcome_phi_hi=boot_ci['outcome_phi'][1],
            p_corr=pvals['p_corr'], p_cal=pvals['p_cal'],
        ))
        out_rows.append(row)
    return pd.DataFrame(out_rows)


def pair_regime_contrast(pair_rows, sport, pairtype, side_combo, regA, regB, B=B_BOOT_PAIR, seed=SEED):
    """Game-clustered bootstrap contrast of pair metrics between two regimes (disjoint games)."""
    reg_masks = {
        'blowout_spread': pair_rows['blowout_spread'].astype(bool).values,
        'tight_spread': pair_rows['tight_spread'].astype(bool).values,
        'high_total': pair_rows['high_total'].astype(bool).values,
        'low_total': pair_rows['low_total'].astype(bool).values,
        'tight_hightotal': (pair_rows['tight_spread'].astype(bool) & pair_rows['high_total'].astype(bool)).values,
    }
    base = pair_rows[(pair_rows.sport == sport) & (pair_rows.pairtype == pairtype) &
                     (pair_rows.side_combo == side_combo)].copy()
    a = base[reg_masks[regA][base.index]]
    b = base[reg_masks[regB][base.index]]
    if len(a) == 0 or len(b) == 0:
        return None
    ka = a.groupby('gid')[PAIR_COLS].sum()
    kb = b.groupby('gid')[PAIR_COLS].sum()
    # games are disjoint regimes by construction for blowout vs tight
    gids = sorted(set(ka.index) | set(kb.index))
    C = len(gids)
    SA = np.zeros((C, len(PAIR_COLS)))
    SB = np.zeros((C, len(PAIR_COLS)))
    gmap = {g: i for i, g in enumerate(gids)}
    for g, row in ka.iterrows():
        SA[gmap[g], :] = row[PAIR_COLS].to_numpy(float)
    for g, row in kb.iterrows():
        SB[gmap[g], :] = row[PAIR_COLS].to_numpy(float)
    ma = pair_metrics_vec(SA.sum(axis=0, keepdims=True))
    mb = pair_metrics_vec(SB.sum(axis=0, keepdims=True))
    rng = np.random.default_rng(seed + stable_hash((sport, pairtype, side_combo, regA, regB)) % 99991)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(float)
    WA = pair_metrics_vec(W @ SA)
    WB = pair_metrics_vec(W @ SB)
    out = dict(sport=sport, pairtype=pairtype, side_combo=side_combo,
               regime_a=regA, regime_b=regB,
               n_pairs_a=int(ma['n'][0]), games_a=int(len(ka)),
               n_pairs_b=int(mb['n'][0]), games_b=int(len(kb)))
    for metric in ['lift_vs_fair', 'edge_vs_fair_pp', 'resid_corr']:
        da = ma[metric][0]; db = mb[metric][0]
        diff = da - db
        draws = WA[metric] - WB[metric]
        draws = draws[np.isfinite(draws)]
        if len(draws) >= 20:
            lo, hi = np.percentile(draws, [2.5, 97.5])
            pv = p_two_sided_boot(draws, 0.0)
        else:
            lo = hi = pv = np.nan
        out[f'{metric}_a'] = float(da) if np.isfinite(da) else None
        out[f'{metric}_b'] = float(db) if np.isfinite(db) else None
        out[f'{metric}_diff'] = float(diff) if np.isfinite(diff) else None
        out[f'{metric}_diff_lo'] = float(lo) if np.isfinite(lo) else None
        out[f'{metric}_diff_hi'] = float(hi) if np.isfinite(hi) else None
        out[f'{metric}_diff_p'] = float(pv) if np.isfinite(pv) else None
    return out


def pair_regime_table(pair_rows):
    """Pooled and per-season pair summaries for each regime flag."""
    outs = []
    regimes = {
        'all': np.ones(len(pair_rows), dtype=bool),
        'blowout_spread': pair_rows['blowout_spread'].astype(bool).values,
        'tight_spread': pair_rows['tight_spread'].astype(bool).values,
        'high_total': pair_rows['high_total'].astype(bool).values,
        'low_total': pair_rows['low_total'].astype(bool).values,
        'tight_hightotal': (pair_rows['tight_spread'].astype(bool) & pair_rows['high_total'].astype(bool)).values,
    }
    for reg, mask in regimes.items():
        sub = pair_rows[mask]
        if len(sub) == 0:
            continue
        sub = sub.copy()
        sub['regime'] = reg
        res = summarize_pair_rows(sub, ['sport', 'regime', 'pairtype', 'side_combo'])
        res['season_scope'] = 'pooled'
        outs.append(res)
        # per season for regime cells (walk-forward sign check)
        for s in SEASONS:
            ss = sub[sub['season'] == s]
            if len(ss) == 0:
                continue
            ss = ss.copy(); ss['regime'] = reg
            rs = summarize_pair_rows(ss, ['sport', 'regime', 'pairtype', 'side_combo'])
            rs['season_scope'] = s
            outs.append(rs)
    return pd.concat(outs, ignore_index=True)


# ---------------------------------------------------------------------------
# Stack statistics
# ---------------------------------------------------------------------------
STACK_COLS = ['n', 'sum_hit', 'sum_fair', 'sum_best', 'sum_ask', 'sum_fee_round',
              'sum_best2', 'sum_fair2', 'sum_hit_fair', 'sum_fee_cont']


def elem_sym(vals, k):
    vals = np.asarray(vals, dtype=float)
    if len(vals) < k:
        return 0.0
    if k == 2:
        s = vals.sum()
        return float((s * s - np.sum(vals * vals)) / 2.0)
    if k == 3:
        s = vals.sum()
        s2 = np.sum(vals * vals)
        s3 = np.sum(vals ** 3)
        return float((s ** 3 - 3.0 * s * s2 + 2.0 * s3) / 6.0)
    raise ValueError(k)


def player_moments(df_legs):
    """Group legs by pid -> sums of n,h,f,b,a,b^2,f^2,h*f per player."""
    rows = []
    for pid, x in df_legs.groupby('pid', sort=False):
        h = x['hit'].to_numpy(float); f = x['fair'].to_numpy(float)
        b = x['best'].to_numpy(float); a = x['ask'].to_numpy(float)
        rows.append(dict(pid=pid, n=float(len(x)), sh=h.sum(), sf=f.sum(), sb=b.sum(),
                         sa=a.sum(), sb2=(b * b).sum(), sf2=(f * f).sum(), shf=(h * f).sum()))
    return pd.DataFrame(rows)


def elem_stack_from_players(pm, k):
    if len(pm) < k:
        return dict.fromkeys(STACK_COLS, 0.0)
    d = {}
    d['n'] = elem_sym(pm['n'].values, k)
    d['sum_hit'] = elem_sym(pm['sh'].values, k)
    d['sum_fair'] = elem_sym(pm['sf'].values, k)
    d['sum_best'] = elem_sym(pm['sb'].values, k)
    d['sum_ask'] = elem_sym(pm['sa'].values, k)
    d['sum_best2'] = elem_sym(pm['sb2'].values, k)
    d['sum_fair2'] = elem_sym(pm['sf2'].values, k)
    d['sum_hit_fair'] = elem_sym(pm['shf'].values, k)
    d['sum_fee_round'] = np.nan
    d['sum_fee_cont'] = 0.07 * (d['sum_best'] - d['sum_best2'])
    return d


def elem_cross_team_stack(pm_all, pm_t1, pm_t2, k):
    def diff(col):
        return elem_sym(pm_all[col].values, k) - elem_sym(pm_t1[col].values, k) - elem_sym(pm_t2[col].values, k)
    d = {}
    for col in ['n', 'sh', 'sf', 'sb', 'sa', 'sb2', 'sf2', 'shf']:
        val = diff(col)
        if col == 'n': d['n'] = val
        elif col == 'sh': d['sum_hit'] = val
        elif col == 'sf': d['sum_fair'] = val
        elif col == 'sb': d['sum_best'] = val
        elif col == 'sa': d['sum_ask'] = val
        elif col == 'sb2': d['sum_best2'] = val
        elif col == 'sf2': d['sum_fair2'] = val
        elif col == 'shf': d['sum_hit_fair'] = val
    d['sum_fee_round'] = np.nan
    d['sum_fee_cont'] = 0.07 * (d['sum_best'] - d['sum_best2'])
    return d


def build_elem_stack_game_rows(legs):
    """Elementary-symmetric game rows for all regimes/families/k (continuous fee)."""
    rows = []
    legs = legs.copy()
    for (sport, gid), g in legs.groupby(['sport', 'gid'], sort=False):
        gs = g[g['is_starter'] == 1]
        if len(gs) == 0:
            continue
        meta = g.iloc[0]
        season = str(meta['season']); date = str(meta['date'])
        teams = sorted(gs['team'].astype(str).unique())
        # same team NO
        for tm in teams:
            sub = gs[(gs['team'].astype(str) == tm) & (gs['side'] == 'NO')]
            if len(sub) == 0:
                continue
            pm = player_moments(sub)
            for k in [2, 3]:
                d = elem_stack_from_players(pm, k)
                if d['n'] > 0:
                    row = dict(sport=sport, family='same_team_NO', k=k, gid=gid,
                               season=season, date=date, team=tm,
                               blowout_spread=bool(meta['blowout_spread']),
                               tight_spread=bool(meta['tight_spread']),
                               high_total=bool(meta['high_total']),
                               low_total=bool(meta['low_total']))
                    row.update(d); row['fee_method'] = 'continuous'
                    rows.append(row)
        # cross-team YES
        if len(teams) >= 2:
            sub = gs[gs['side'] == 'YES']
            if len(sub) > 0:
                pm_all = player_moments(sub)
                pms = {}
                for tm in teams[:2]:
                    s2 = sub[sub['team'].astype(str) == tm]
                    pms[tm] = player_moments(s2) if len(s2) else pd.DataFrame(
                        columns=['pid', 'n', 'sh', 'sf', 'sb', 'sa', 'sb2', 'sf2', 'shf'])
                for k in [2, 3]:
                    d = elem_cross_team_stack(pm_all, pms[teams[0]], pms[teams[1]], k)
                    if d['n'] > 0:
                        row = dict(sport=sport, family='cross_team_YES', k=k, gid=gid,
                                   season=season, date=date, team='CROSS',
                                   blowout_spread=bool(meta['blowout_spread']),
                                   tight_spread=bool(meta['tight_spread']),
                                   high_total=bool(meta['high_total']),
                                   low_total=bool(meta['low_total']))
                        row.update(d); row['fee_method'] = 'continuous'
                        rows.append(row)
    return pd.DataFrame(rows)


def enumerate_exact_stacks(legs, family, regime_mask_fn, k, seed=SEED):
    """Exact stack enumeration for primary cells; returns stack-level DataFrame and game-level sums."""
    stack_rows = []
    legs = legs.copy()
    for (sport, gid), g in legs.groupby(['sport', 'gid'], sort=False):
        meta = g.iloc[0]
        if not regime_mask_fn(meta):
            continue
        gs = g[g['is_starter'] == 1]
        if len(gs) == 0:
            continue
        season = str(meta['season']); date = str(meta['date'])
        teams = sorted(gs['team'].astype(str).unique())
        if family == 'same_team_NO':
            if len(teams) < 1:
                continue
            for tm in teams:
                sub = gs[(gs['team'].astype(str) == tm) & (gs['side'] == 'NO')]
                n = len(sub)
                if n < k:
                    continue
                h = sub['hit'].to_numpy(float); f = sub['fair'].to_numpy(float)
                b = sub['best'].to_numpy(float); a = sub['ask'].to_numpy(float)
                pid = sub['pid'].astype(str).to_numpy()
                if k == 2:
                    iu = np.triu_indices(n, 1)
                    mask = pid[iu[0]] != pid[iu[1]]
                    ii = np.column_stack([iu[0][mask], iu[1][mask]])
                else:
                    comb = np.array(list(itertools.combinations(range(n), k)), dtype=int)
                    if len(comb) == 0:
                        continue
                    p0 = pid[comb[:, 0]]; p1 = pid[comb[:, 1]]; p2 = pid[comb[:, 2]]
                    mask = (p0 != p1) & (p0 != p2) & (p1 != p2)
                    ii = comb[mask]
                if len(ii) == 0:
                    continue
                hit = np.prod(h[ii], axis=1)
                fp = np.prod(f[ii], axis=1)
                bp = np.prod(b[ii], axis=1)
                ap = np.prod(a[ii], axis=1)
                fr = fee_kalshi(bp)
                fc = fee_cont(bp)
                df = pd.DataFrame(dict(
                    sport=sport, family=family, regime='blowout_spread', k=k,
                    gid=gid, season=season, date=date, team=tm,
                    hit=hit.astype(float), fair_prod=fp, best_prod=bp, ask_prod=ap,
                    fee_round=fr, fee_cont=fc))
                stack_rows.append(df)
        else:  # cross_team_YES
            if len(teams) < 2:
                continue
            sub = gs[gs['side'] == 'YES']
            n = len(sub)
            if n < k:
                continue
            h = sub['hit'].to_numpy(float); f = sub['fair'].to_numpy(float)
            b = sub['best'].to_numpy(float); a = sub['ask'].to_numpy(float)
            pid = sub['pid'].astype(str).to_numpy()
            tmv = sub['team'].astype(str).to_numpy()
            if k == 2:
                iu = np.triu_indices(n, 1)
                mask = (pid[iu[0]] != pid[iu[1]]) & (tmv[iu[0]] != tmv[iu[1]])
                ii = np.column_stack([iu[0][mask], iu[1][mask]])
            else:
                comb = np.array(list(itertools.combinations(range(n), k)), dtype=int)
                if len(comb) == 0:
                    continue
                p0 = pid[comb[:, 0]]; p1 = pid[comb[:, 1]]; p2 = pid[comb[:, 2]]
                t0 = tmv[comb[:, 0]]; t1 = tmv[comb[:, 1]]; t2 = tmv[comb[:, 2]]
                mask = ((p0 != p1) & (p0 != p2) & (p1 != p2) &
                        ((t0 != t1) | (t0 != t2) | (t1 != t2)))
                ii = comb[mask]
            if len(ii) == 0:
                continue
            hit = np.prod(h[ii], axis=1)
            fp = np.prod(f[ii], axis=1)
            bp = np.prod(b[ii], axis=1)
            ap = np.prod(a[ii], axis=1)
            fr = fee_kalshi(bp)
            fc = fee_cont(bp)
            df = pd.DataFrame(dict(
                sport=sport, family=family, regime='tight_hightotal', k=k,
                gid=gid, season=season, date=date, team='CROSS',
                hit=hit.astype(float), fair_prod=fp, best_prod=bp, ask_prod=ap,
                fee_round=fr, fee_cont=fc))
            stack_rows.append(df)
    if not stack_rows:
        return pd.DataFrame(), pd.DataFrame()
    stacks = pd.concat(stack_rows, ignore_index=True)
    return stacks, exact_to_game_rows(stacks)


def exact_to_game_rows(stacks):
    if len(stacks) == 0:
        return pd.DataFrame()
    stacks = stacks.copy()
    stacks['sum_hit'] = stacks['hit']
    stacks['sum_fair'] = stacks['fair_prod']
    stacks['sum_best'] = stacks['best_prod']
    stacks['sum_ask'] = stacks['ask_prod']
    stacks['sum_fee_round'] = stacks['fee_round']
    stacks['sum_best2'] = stacks['best_prod'] ** 2
    stacks['sum_fair2'] = stacks['fair_prod'] ** 2
    stacks['sum_hit_fair'] = stacks['hit'] * stacks['fair_prod']
    stacks['sum_fee_cont'] = stacks['fee_cont']
    stacks['n'] = 1.0
    g = stacks.groupby(['sport', 'family', 'regime', 'k', 'gid', 'season', 'date'],
                       as_index=False).agg(
        n=('n', 'sum'), sum_hit=('sum_hit', 'sum'),
        sum_fair=('sum_fair', 'sum'), sum_best=('sum_best', 'sum'),
        sum_ask=('sum_ask', 'sum'), sum_fee_round=('sum_fee_round', 'sum'),
        sum_best2=('sum_best2', 'sum'), sum_fair2=('sum_fair2', 'sum'),
        sum_hit_fair=('sum_hit_fair', 'sum'), sum_fee_cont=('sum_fee_cont', 'sum'))
    g['fee_method'] = 'kalshi_ceil'
    return g


def stack_metrics_vec(mat):
    n = mat[:, 0]
    inv = np.where(n > 0, 1.0 / np.where(n > 0, n, 1.0), np.nan)
    sh = mat[:, 1]; sf = mat[:, 2]; sb = mat[:, 3]; sa = mat[:, 4]
    sfr = mat[:, 5]; sb2 = mat[:, 6]; sf2 = mat[:, 7]; shf = mat[:, 8]; sfc = mat[:, 9]
    obs = sh * inv; fair = sf * inv; best = sb * inv; ask = sa * inv
    fee_round = sfr * inv
    fee_cont_v = sfc * inv
    # if rounded fee unavailable, fallback continuous
    fee_use = np.where(np.isfinite(fee_round), fee_round, fee_cont_v)
    price_sum = np.where(sb > 0, sb, np.nan)
    profit_round_sum = sh - sb - np.where(np.isfinite(sfr), sfr, sfc)
    out = dict(
        n=n, observed=obs, fair=fair, best=best, ask=ask,
        fair_joint=fair, best_price=best, ask_price=ask,
        fee_mean=fee_use, fee_round_mean=fee_round, fee_cont_mean=fee_cont_v,
        cal_edge_pp=100.0 * (obs - fair),
        lift_vs_fair=np.where(fair > 0, obs / fair, np.nan),
        edge_vs_best_pp=100.0 * (obs - best),
        profit_mean=profit_round_sum * inv,
        roi=np.where(price_sum > 0, profit_round_sum / np.where(price_sum > 0, price_sum, np.nan), np.nan),
        brier_fair=(sh - 2.0 * shf + sf2) * inv,
    )
    return out


def summarize_stack_game_rows(gdf, group_cols, B=B_BOOT_STACK, seed=SEED, fee_method=None):
    out = []
    for key, x in gdf.groupby(group_cols, sort=False):
        if not isinstance(key, tuple):
            key = (key,)
        mats = x[STACK_COLS].to_numpy(float)
        total = np.nansum(mats, axis=0).reshape(1, -1)
        # preserve NaNs in fee_round if none
        if np.all(np.isnan(x['sum_fee_round'].to_numpy(float))):
            total[0, 5] = np.nan
        point = stack_metrics_vec(total)
        if point['n'][0] <= 0:
            continue
        cl = x.groupby('gid', sort=False)[STACK_COLS].sum()
        C = len(cl)
        # rebuild rounded fee nan aware: if fee_round absent use fee_cont
        has_round = not np.all(np.isnan(x['sum_fee_round'].to_numpy(float)))
        if has_round:
            cl = cl.copy()
            cl['sum_fee_round'] = cl['sum_fee_round'].fillna(0.0)
        S = cl[STACK_COLS].to_numpy(float).copy()
        if not has_round:
            S[:, 5] = np.nan
        ci = {}
        pvals = {}
        if C >= 2:
            rng = np.random.default_rng(seed + stable_hash(tuple(map(str, key))) % 100000)
            W = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(float)
            BS = W @ S
            if has_round:
                bm = stack_metrics_vec(BS)
            else:
                # temporary replace nan with cont for metric use
                BS2 = BS.copy(); BS2[:, 5] = BS2[:, 9]
                bm = stack_metrics_vec(BS2)
            for m in ['cal_edge_pp', 'lift_vs_fair', 'roi', 'profit_mean', 'brier_fair']:
                a = bm[m]
                a = a[np.isfinite(a)]
                ci[m] = (float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))) if len(a) >= 20 else (np.nan, np.nan)
            pvals['p_cal'] = p_two_sided_boot(bm['cal_edge_pp'], 0.0)
            pvals['p_roi'] = p_two_sided_boot(bm['profit_mean'], 0.0)
        else:
            for m in ['cal_edge_pp', 'lift_vs_fair', 'roi', 'profit_mean', 'brier_fair']:
                ci[m] = (np.nan, np.nan)
            pvals['p_cal'] = np.nan; pvals['p_roi'] = np.nan
        row = {c: key[i] for i, c in enumerate(group_cols)}
        row.update(dict(
            n_stacks=int(point['n'][0]), n_games=int(x['gid'].nunique()),
            n_dates=int(x['date'].nunique()),
            observed_hit=float(point['observed'][0]),
            fair_prod=float(point['fair'][0]),
            best_price=float(point['best'][0]),
            ask_price=float(point['ask'][0]),
            cal_edge_vs_fair_pp=float(point['cal_edge_pp'][0]),
            cal_edge_vs_fair_lo=ci['cal_edge_pp'][0], cal_edge_vs_fair_hi=ci['cal_edge_pp'][1],
            lift_vs_fair=float(point['lift_vs_fair'][0]) if np.isfinite(point['lift_vs_fair'][0]) else np.nan,
            lift_vs_fair_lo=ci['lift_vs_fair'][0], lift_vs_fair_hi=ci['lift_vs_fair'][1],
            edge_vs_best_pp=float(point['edge_vs_best_pp'][0]),
            fee_round_mean=float(point['fee_round_mean'][0]) if np.isfinite(point['fee_round_mean'][0]) else np.nan,
            fee_cont_mean=float(point['fee_cont_mean'][0]),
            profit_best_mean=float(point['profit_mean'][0]),
            roi_best=float(point['roi'][0]) if np.isfinite(point['roi'][0]) else np.nan,
            roi_best_lo=ci['roi'][0], roi_best_hi=ci['roi'][1],
            roi_best_pct=100.0 * float(point['roi'][0]) if np.isfinite(point['roi'][0]) else np.nan,
            profit_p_cal=pvals['p_cal'], roi_p=pvals['p_roi'],
            brier_fair=float(point['brier_fair'][0]),
            fee_method=fee_method or ('kalshi_ceil' if has_round else 'continuous'),
        ))
        out.append(row)
    return pd.DataFrame(out)


def stack_regime_table(elem_rows):
    """Aggregate elementary game rows across regimes and seasons for controls."""
    outs = []
    regimes = {
        'all': np.ones(len(elem_rows), dtype=bool),
        'blowout_spread': elem_rows['blowout_spread'].astype(bool).values,
        'tight_spread': elem_rows['tight_spread'].astype(bool).values,
        'high_total': elem_rows['high_total'].astype(bool).values,
        'low_total': elem_rows['low_total'].astype(bool).values,
        'tight_hightotal': (elem_rows['tight_spread'].astype(bool) & elem_rows['high_total'].astype(bool)).values,
    }
    for reg, mask in regimes.items():
        sub = elem_rows[mask]
        if len(sub) == 0:
            continue
        x = summarize_stack_game_rows(sub, ['sport', 'family', 'k'], fee_method='continuous')
        if len(x) == 0:
            continue
        x['regime'] = reg; x['season_scope'] = 'pooled'; x['primary_exact'] = False
        outs.append(x)
        for s in SEASONS:
            ss = sub[sub['season'] == s]
            if len(ss) == 0:
                continue
            xs = summarize_stack_game_rows(ss, ['sport', 'family', 'k'], fee_method='continuous')
            if len(xs) == 0:
                continue
            xs['regime'] = reg; xs['season_scope'] = s; xs['primary_exact'] = False
            outs.append(xs)
    return pd.concat(outs, ignore_index=True)


def exact_stack_summaries(exact_game, stacks):
    outs = []
    x = summarize_stack_game_rows(exact_game, ['sport', 'family', 'regime', 'k'], fee_method='kalshi_ceil')
    x['season_scope'] = 'pooled'; x['primary_exact'] = True
    outs.append(x)
    for s in SEASONS:
        xs = summarize_stack_game_rows(exact_game[exact_game['season'] == s],
                                       ['sport', 'family', 'regime', 'k'], fee_method='kalshi_ceil')
        if len(xs) == 0:
            continue
        xs['season_scope'] = s; xs['primary_exact'] = True
        outs.append(xs)
    return pd.concat(outs, ignore_index=True)


def walkforward_calibration(stacks):
    """Chronological OOS calibration for exact primary stacks: fair baseline vs regime multiplier."""
    rows = []
    if len(stacks) == 0:
        return pd.DataFrame()
    for (sport, family, k), g in stacks.groupby(['sport', 'family', 'k']):
        for test_season in SEASONS:
            te = g[g['season'] == test_season]
            if len(te) == 0:
                continue
            tr = g[g['season'] < test_season]
            # first season has no prior fit: evaluate baseline only
            base_p = np.clip(te['fair_prod'].to_numpy(float), 1e-6, 1 - 1e-6)
            y = te['hit'].to_numpy(float)
            if len(tr) > 0:
                m = float(tr['hit'].sum() / max(tr['fair_prod'].sum(), 1e-12))
                m = float(np.clip(m, 0.25, 4.0))
                mod_p = np.clip(base_p * m, 1e-6, 1 - 1e-6)
                fitted = True
            else:
                m = 1.0
                mod_p = base_p
                fitted = False
            ll_base = -(y * np.log(base_p) + (1 - y) * np.log(1 - base_p))
            ll_mod = -(y * np.log(mod_p) + (1 - y) * np.log(1 - mod_p))
            br_base = (y - base_p) ** 2
            br_mod = (y - mod_p) ** 2
            # game-cluster paired bootstrap differences (model - base)
            tmp = pd.DataFrame(dict(gid=te['gid'].values, dll=ll_mod - ll_base, dbr=br_mod - br_base))
            cl = tmp.groupby('gid', as_index=False).agg(dll=('dll', 'sum'), dbr=('dbr', 'sum'), n=('dll', 'size'))
            C = len(cl)
            if C >= 2 and fitted:
                S = cl[['dll', 'dbr', 'n']].to_numpy(float)
                rng = np.random.default_rng(SEED + 77 + stable_hash((sport, family, int(k), test_season)) % 99991)
                W = rng.multinomial(C, np.full(C, 1.0 / C), size=B_BOOT_STACK).astype(float)
                BS = W @ S
                dll_b = BS[:, 0] / BS[:, 2]
                dbr_b = BS[:, 1] / BS[:, 2]
                dll_lo, dll_hi = np.percentile(dll_b, [2.5, 97.5])
                dbr_lo, dbr_hi = np.percentile(dbr_b, [2.5, 97.5])
                p_dll = p_two_sided_boot(dll_b, 0.0)
                p_dbr = p_two_sided_boot(dbr_b, 0.0)
                dll_est, dbr_est = float(ll_mod.mean() - ll_base.mean()), float(br_mod.mean() - br_base.mean())
            else:
                dll_est = dbr_est = np.nan
                dll_lo = dll_hi = dbr_lo = dbr_hi = np.nan
                p_dll = p_dbr = np.nan
            rows.append(dict(
                sport=sport, family=family, k=int(k), test_season=test_season,
                fitted_on=('none' if not fitted else ('2023-24' if test_season == '2024-25' else '2023-24+2024-25')),
                n_stacks=int(len(te)), n_games=int(te['gid'].nunique()),
                observed_hit=float(y.mean()), fair_prod=float(base_p.mean()),
                lift_multiplier=m,
                model_pred=float(mod_p.mean()),
                brier_base=float(br_base.mean()), brier_model=float(br_mod.mean()),
                logloss_base=float(ll_base.mean()), logloss_model=float(ll_mod.mean()),
                brier_diff_model_minus_base=dbr_est, brier_diff_lo=dbr_lo, brier_diff_hi=dbr_hi,
                brier_diff_p=p_dbr,
                logloss_diff_model_minus_base=dll_est, logloss_diff_lo=dll_lo,
                logloss_diff_hi=dll_hi, logloss_diff_p=p_dll,
                calibration_gap_pp=100.0 * float(y.mean() - base_p.mean()),
            ))
    return pd.DataFrame(rows)


def main():
    t0 = time.time()
    log('loading odds_hist best prices (read-only)')
    odds_agg = load_odds_best()

    log('building NBA legs')
    nba_legs, nba_meta = build_nba_legs(odds_agg)
    log('building NFL legs')
    nfl_legs, nfl_meta = build_nfl_legs(odds_agg)
    log('building NHL legs')
    nhl_legs, nhl_meta = build_nhl_legs(odds_agg)

    legs = pd.concat([nba_legs, nfl_legs, nhl_legs], ignore_index=True)
    legs['gid'] = legs['gid'].astype(str)
    legs['pid'] = legs['pid'].astype(str)
    legs['team'] = legs['team'].astype(str)
    legs['opp'] = legs['opp'].astype(str)
    for c in ['hit', 'is_starter', 'is_home', 'is_favorite_team',
              'blowout_spread', 'tight_spread', 'high_total', 'low_total']:
        legs[c] = legs[c].astype(int if legs[c].dtype == bool else legs[c].dtype)
    legs.to_parquet(f'{OUT}/fbq015_legs.parquet', index=False)
    log('legs saved', legs.shape, legs.groupby('sport').size().to_dict())

    # Game/regime metadata
    game_meta = {}
    for sp, x in legs.groupby('sport'):
        gm = x.groupby('gid').agg(
            season=('season', 'first'), date=('date', 'first'),
            abs_spread=('abs_spread', 'first'), total_proxy=('total_proxy', 'first'),
            blowout_spread=('blowout_spread', 'first'), tight_spread=('tight_spread', 'first'),
            high_total=('high_total', 'first'), low_total=('low_total', 'first'),
        ).reset_index()
        game_meta[sp] = gm

    # Pair analysis
    log('building pair game rows')
    pair_game = build_pair_game_rows(legs)
    log('pair game rows', pair_game.shape)
    pair_stats = pair_regime_table(pair_game)
    pair_stats.to_csv(f'{OUT}/fbq015_pair_stats.csv', index=False)
    log('pair stats rows', pair_stats.shape)

    # Elementary stack game rows (controls + cross-check)
    log('building elementary stack rows')
    elem = build_elem_stack_game_rows(legs)
    log('elem stack rows', elem.shape)
    ctrl_stats = stack_regime_table(elem)

    # Exact primary stacks (loop over k)
    exact_parts = []
    exact_game_parts = []
    for k in [2, 3]:
        log('  exact same_team_NO blowout k=', k)
        sk, gk = enumerate_exact_stacks(legs, 'same_team_NO', lambda m: bool(m['blowout_spread']), k=k)
        exact_parts.append(sk); exact_game_parts.append(gk)
        log('  exact cross_team_YES tight_hightotal k=', k)
        sk, gk = enumerate_exact_stacks(
            legs, 'cross_team_YES',
            lambda m: bool(m['tight_spread'] and m['high_total']), k=k)
        exact_parts.append(sk); exact_game_parts.append(gk)
    stacks_exact = pd.concat([x for x in exact_parts if len(x)], ignore_index=True)
    game_exact = pd.concat([x for x in exact_game_parts if len(x)], ignore_index=True)
    log('exact stacks', stacks_exact.shape, 'game rows', game_exact.shape)

    exact_stats = exact_stack_summaries(game_exact, stacks_exact)
    # Combine stack stats: exact primary rows + elementary controls (drop duplicate elementary rows for primary exact regimes to avoid confusion)
    stack_stats = pd.concat([exact_stats, ctrl_stats], ignore_index=True)
    # mark duplicates: exact primary is preferred; drop elementary rows for same primary key
    if len(exact_stats) > 0:
        keys = set(zip(exact_stats['sport'], exact_stats['family'], exact_stats['regime'],
                       exact_stats['k'], exact_stats['season_scope']))
        mask_dup = stack_stats.apply(lambda r: (r['sport'], r['family'], r['regime'], r['k'], r['season_scope']) in keys
                                     and not bool(r['primary_exact']), axis=1)
        stack_stats = stack_stats[~mask_dup].copy()
    stack_stats.to_csv(f'{OUT}/fbq015_stack_stats.csv', index=False)
    log('stack stats rows', stack_stats.shape)

    # Walk-forward conditional calibration
    log('walk-forward calibration')
    wf = walkforward_calibration(stacks_exact)
    wf.to_csv(f'{OUT}/fbq015_walkforward.csv', index=False)
    log('wf rows', wf.shape)

    # Multiplicity adjustments over primary pair + primary stack tests
    primary_tests = []
    # pair tests: pooled only, regime != all
    pp = pair_stats[(pair_stats['season_scope'] == 'pooled') & (pair_stats['regime'] != 'all')].copy()
    for _, r in pp.iterrows():
        primary_tests.append(dict(test_type='pair_resid_corr', sport=r['sport'], regime=r['regime'],
                                  pairtype=r['pairtype'], side_combo=r['side_combo'], k=np.nan,
                                  scope='pooled', metric='resid_corr', estimate=r['resid_corr'],
                                  p_value=r['p_corr']))
        primary_tests.append(dict(test_type='pair_cal_vs_fair', sport=r['sport'], regime=r['regime'],
                                  pairtype=r['pairtype'], side_combo=r['side_combo'], k=np.nan,
                                  scope='pooled', metric='lift_vs_fair', estimate=r['lift_vs_fair'],
                                  p_value=r['p_cal']))
    ps = exact_stats[exact_stats['primary_exact'] == True].copy()
    for _, r in ps.iterrows():
        primary_tests.append(dict(test_type='stack_cal_vs_fair', sport=r['sport'], regime=r['regime'],
                                  pairtype=r['family'], side_combo='', k=int(r['k']),
                                  scope=r['season_scope'], metric='cal_edge_vs_fair_pp',
                                  estimate=r['cal_edge_vs_fair_pp'], p_value=r['profit_p_cal']))
        primary_tests.append(dict(test_type='stack_roi', sport=r['sport'], regime=r['regime'],
                                  pairtype=r['family'], side_combo='', k=int(r['k']),
                                  scope=r['season_scope'], metric='roi_best_pct',
                                  estimate=r['roi_best_pct'], p_value=r['roi_p']))
    # add walk-forward calibration model tests (fitted test seasons only)
    if len(wf) > 0:
        for _, r in wf[wf['fitted_on'] != 'none'].iterrows():
            primary_tests.append(dict(test_type='walkforward_brier', sport=r['sport'], regime='blowout_spread' if r['family'] == 'same_team_NO' else 'tight_hightotal',
                                      pairtype=r['family'], side_combo='', k=int(r['k']),
                                      scope=r['test_season'], metric='brier_diff_model_minus_base',
                                      estimate=r['brier_diff_model_minus_base'], p_value=r['brier_diff_p']))
            primary_tests.append(dict(test_type='walkforward_logloss', sport=r['sport'], regime='blowout_spread' if r['family'] == 'same_team_NO' else 'tight_hightotal',
                                      pairtype=r['family'], side_combo='', k=int(r['k']),
                                      scope=r['test_season'], metric='logloss_diff_model_minus_base',
                                      estimate=r['logloss_diff_model_minus_base'], p_value=r['logloss_diff_p']))
    pt = pd.DataFrame(primary_tests)
    pt['q_bh'] = np.nan; pt['q_holm'] = np.nan
    ok = pt['p_value'].notna()
    pt.loc[ok, 'q_bh'] = bh_adjust(pt.loc[ok, 'p_value'].to_numpy())
    pt.loc[ok, 'q_holm'] = holm_adjust(pt.loc[ok, 'p_value'].to_numpy())
    pt.to_csv(f'{OUT}/fbq015_multiplicity.csv', index=False)

    # blowout-vs-tight contrasts for key pair cells
    contrasts = []
    for sp in ['NBA', 'NFL', 'NHL']:
        for ptype in ['same_team_starter', 'same_team_starter_fav', 'opponent_starter']:
            c = pair_regime_contrast(pair_game, sp, ptype, 'no_no', 'blowout_spread', 'tight_spread')
            if c is not None:
                contrasts.append(c)

    # Regime/game counts metadata
    regime_counts = {}
    for sp, gm in game_meta.items():
        regime_counts[sp] = dict(
            games=int(len(gm)),
            by_season={s: int((gm['season'] == s).sum()) for s in SEASONS},
            blowout_spread_games=int(gm['blowout_spread'].sum()),
            tight_spread_games=int(gm['tight_spread'].sum()),
            high_total_games=int(gm['high_total'].sum()),
            low_total_games=int(gm['low_total'].sum()),
            tight_hightotal_games=int((gm['tight_spread'] & gm['high_total']).sum()),
            high_total_share=float(gm['high_total'].mean()),
            low_total_share=float(gm['low_total'].mean()),
        )

    # Top-line JSON metrics
    def clean_records(df, cols=None, n=200):
        if df is None or len(df) == 0:
            return []
        d = df[cols] if cols else df
        d = d.replace({np.nan: None, np.inf: None, -np.inf: None})
        return json.loads(d.head(n).to_json(orient='records'))

    # Key slices for reporting
    key_pair_cols = ['sport', 'regime', 'pairtype', 'side_combo', 'season_scope', 'n_pairs', 'n_games',
                     'hit1', 'hit2', 'joint', 'fair_joint', 'lift', 'lift_vs_fair',
                     'lift_vs_fair_lo', 'lift_vs_fair_hi', 'edge_vs_fair_pp',
                     'edge_vs_fair_lo', 'edge_vs_fair_hi', 'resid_corr', 'resid_corr_lo',
                     'resid_corr_hi', 'outcome_phi', 'p_corr', 'p_cal']
    key_stack_cols = ['sport', 'family', 'regime', 'k', 'season_scope', 'primary_exact',
                      'n_stacks', 'n_games', 'observed_hit', 'fair_prod', 'best_price',
                      'cal_edge_vs_fair_pp', 'cal_edge_vs_fair_lo', 'cal_edge_vs_fair_hi',
                      'lift_vs_fair', 'lift_vs_fair_lo', 'lift_vs_fair_hi',
                      'edge_vs_best_pp', 'fee_round_mean', 'fee_cont_mean',
                      'profit_best_mean', 'roi_best', 'roi_best_lo', 'roi_best_hi',
                      'roi_best_pct', 'profit_p_cal', 'roi_p', 'fee_method']

    metrics = dict(
        study='FBQ-015 pace/game-total/blowout correlation regimes (NBA/NHL/NFL)',
        generated=time.strftime('%Y-%m-%d %H:%M:%S'),
        data_sources=dict(
            odds_hist_db='data/odds_hist.db?mode=ro (prop_lines/events; player prop best prices)',
            nba='fs_nba_base.parquet (main lines; team/starter; pregame spread_proxy_home; pace_game; margin_actual)',
            nfl='fs_nfl_contracts_features.parquet modal lines + fs_nfl_dataset.parquet + odds_hist best prices',
            nhl='fs_nhl_contracts_features.parquet main lines + fs_nhl_dataset.parquet + odds_hist best prices',
            corr_legs='checked: only 2026-27 partial (Oct-Dec 2026) and no pregame spread/total columns; not used for regime bucketing',
            odds_hist_game_lines_note='odds_hist.prop_lines contains player props only (no game spread/total markets); NBA regimes use pregame strictly-prior proxies; NHL spread uses closing-moneyline strength proxy; NFL uses actual pregame spread_line/total_line.'
        ),
        method=dict(
            bootstrap='game-clustered percentile bootstrap',
            B_pair=B_BOOT_PAIR, B_stack=B_BOOT_STACK,
            fee='Kalshi rounded-up ceil(7*p*(1-p))/100 per $1 contract for exact primary stacks; continuous 0.07*p*(1-p) for elementary control stacks',
            roi='profit_best = hit_stack - product(best leg prices) - fee; roi_best = profit_best / product(best leg prices)',
            best_price='NBA fs_nba_base best_po/best_pu; NFL/NHL odds_hist.db latest pregame snapshot per book then min implied prob across books, fallback to contract book price',
            walkforward='fixed regimes/families; per-season 2023-24 -> 2024-25 -> 2025-26; conditional multiplier fit on prior season(s) only',
            multiplicity='Benjamini-Hochberg and Holm across all primary pair and stack test p-values',
            starter_defs=dict(
                NBA='starter_pf==1 (pregame/lineup starter flag in fs_nba_base)',
                NFL='skill position (QB/RB/WR/TE) with prior snap_pct_ewm5 >= 0.50',
                NHL='top-6 forwards / top-4 defensemen by strictly prior TOI per team-game'),
            regime_defs=dict(
                NBA='blowout |spread_proxy_home|>=10; tight <=3; high/low total proxy = top/bottom decile of pregame pace_game per season (no market game total in allowed sources)',
                NFL='blowout |spread_line|>=7; tight <=3; high/low total_line top/bottom decile per season',
                NHL='blowout favorite close_p_ml>=0.62; tight <=0.55 (proxy; no puck-line spread in allowed sources); high/low close_tot top/bottom decile per season (discrete 5.5/6.0/6.5 totals -> tier collapse)'),
        ),
        metadata=dict(nba=nba_meta, nfl=nfl_meta, nhl=nhl_meta, regime_counts=regime_counts,
                      leg_rows={s: int((legs['sport'] == s).sum()) for s in ['NBA', 'NFL', 'NHL']},
                      exact_stacks=int(len(stacks_exact)),
                      exact_stacks_by_cell={f"{k[0]}|{k[1]}|{k[2]}|{k[3]}": int(len(v)) for k, v in stacks_exact.groupby(['sport', 'family', 'regime', 'k'])},
                      multiplicity_n=int(len(pt)),
                      multiplicity_bh_q05=int(((pt['q_bh'] <= 0.05)).sum()),
                      multiplicity_holm_q05=int(((pt['q_holm'] <= 0.05)).sum())),
        key_pair_cells=clean_records(pair_stats[pair_stats['season_scope'] == 'pooled'], key_pair_cols, n=500),
        key_stack_cells=clean_records(stack_stats, key_stack_cols, n=500),
        walkforward=clean_records(wf, n=200),
        regime_contrasts_blowout_minus_tight=contrasts,
        multiplicity_top=clean_records(pt.sort_values('p_value'), n=100),
    )
    with open(f'{OUT}/fbq015_pace_blowout_corr.json', 'w') as f:
        json.dump(metrics, f, indent=2, default=str)
    log('wrote JSON; elapsed', round(time.time() - t0, 1), 's')
    print('\n=== Pair key (pooled, selected) ===')
    print(pair_stats[(pair_stats.season_scope == 'pooled') &
                     (pair_stats.regime.isin(['blowout_spread', 'tight_spread', 'high_total', 'low_total'])) &
                     (pair_stats.side_combo.isin(['no_no', 'yes_yes', 'mixed'])) &
                     (pair_stats.pairtype.isin(['same_team_starter', 'same_team_starter_fav', 'same_team_starter_dog', 'opponent_starter']))][
        ['sport', 'regime', 'pairtype', 'side_combo', 'n_pairs', 'n_games', 'resid_corr',
         'lift_vs_fair', 'edge_vs_fair_pp', 'p_corr', 'p_cal']].to_string(index=False, max_rows=200))
    print('\n=== Stack primary exact ===')
    print(stack_stats[stack_stats.primary_exact == True][
        ['sport', 'family', 'regime', 'k', 'season_scope', 'n_stacks', 'n_games', 'observed_hit',
         'fair_prod', 'best_price', 'cal_edge_vs_fair_pp', 'roi_best_pct', 'roi_best_lo',
         'roi_best_hi', 'profit_p_cal', 'roi_p']].to_string(index=False))


if __name__ == '__main__':
    main()
