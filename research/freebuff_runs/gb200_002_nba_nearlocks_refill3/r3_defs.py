#!/usr/bin/env python3
"""GB200-002 R3 (refill pass 3) — shared NBA-only definitions.

Loads only derived research extract:
  research/gb200_zero_miss/inputs/real_distinct_legs.parquet
Never opens SQLite or any live/production file.
"""
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
INP = ROOT / 'research/gb200_zero_miss/inputs'
NUMCOLS = ['price', 'model_p', 'cal_p', 'lead_h', 'rest_days', 'abs_spread',
           'base_l5_min', 'base_l10_min', 'base_season_min', 'base_n',
           'base_start_rate_l10', 'base_dnp_l5', 'proj_min_logged',
           'n_tickets', 'hit', 'is_holdout']


def eq(a, b, tol=1e-6):
    return (a - b).abs() <= tol


def load_nba():
    d = pd.read_parquet(INP / 'real_distinct_legs.parquet')
    nba = d[d['sport'] == 'nba'].copy().reset_index(drop=True)
    for c in NUMCOLS:
        nba[c] = pd.to_numeric(nba[c], errors='coerce')
    nba['price'] = pd.to_numeric(nba['price'], errors='coerce')
    nba['hit'] = pd.to_numeric(nba['hit'], errors='coerce')
    nba['is_holdout'] = pd.to_numeric(nba['is_holdout'], errors='coerce')
    # ---- R3 NEW derived context features (pregame-only columns; context from
    # ticket / game / player membership in this NBA extract, computed across
    # all NBA dates because tickets and games never span discovery and holdout).
    nba['_p'] = nba['price'].fillna(0.0)
    nba['_hi'] = (nba['_p'] >= 0.95).astype(int)

    # ticket-level features
    nba['ticket_size'] = nba.groupby('ticket')['market_ticker'].transform('size')
    nba['ticket_hi_sum'] = nba.groupby('ticket')['_hi'].transform('sum')
    nba['ticket_hi_other'] = nba['ticket_hi_sum'] - nba['_hi']
    nba['ticket_pmin'] = nba.groupby('ticket')['_p'].transform('min')
    nba['ticket_pmax'] = nba.groupby('ticket')['_p'].transform('max')
    nba['ticket_all_high'] = nba['ticket_pmin'] >= 0.95
    nba['ticket_is_max_price'] = (nba['_p'] >= nba['ticket_pmax'] - 1e-9)
    nba['ticket_is_min_price'] = (nba['_p'] <= nba['ticket_pmin'] + 1e-9)
    nba['ticket_yes_share'] = nba.groupby('ticket')['side'].transform(
        lambda s: (s == 'yes').mean())
    nba['ticket_game_count'] = nba.groupby('ticket')['game_key'].transform('nunique')
    nba['ticket_mtype2_count'] = nba.groupby('ticket')['mtype2'].transform('nunique')
    # max/min of OTHER legs in the same ticket
    other_max, other_min = {}, {}
    for tix, g in nba.groupby('ticket'):
        vals = g['_p'].to_numpy(float)
        if len(vals) <= 1:
            for idx in g.index:
                other_max[idx] = np.nan
                other_min[idx] = np.nan
            continue
        order = np.argsort(vals)
        for pos, idx in enumerate(g.index.to_numpy()):
            v = vals[pos]
            rest = np.delete(vals, pos)
            other_max[idx] = rest.max() if len(rest) else np.nan
            other_min[idx] = rest.min() if len(rest) else np.nan
    nba['ticket_other_max'] = pd.Series(other_max)
    nba['ticket_other_min'] = pd.Series(other_min)
    # same ticket contains the same market ticker on the other side (hedge/duplicate)
    key = nba['ticket'].astype(str) + '|' + nba['market_ticker'].astype(str)
    nba['_mkt_side_count'] = nba.groupby(key)['side'].transform('size')
    nba['ticket_has_same_market_other_side'] = nba['_mkt_side_count'] > 1

    # game-level features
    nba['game_hi_sum'] = nba.groupby('game_key')['_hi'].transform('sum')
    nba['game_hi_other'] = nba['game_hi_sum'] - nba['_hi']
    nba['game_pmax'] = nba.groupby('game_key')['_p'].transform('max')
    nba['leg_is_game_max_price'] = (nba['_p'] >= nba['game_pmax'] - 1e-9)
    nba['price_minus_game_max'] = nba['_p'] - nba['game_pmax']
    props = nba['mtype'].astype(str).str.startswith('prop_')
    nba['_ph'] = nba['_hi'] * props.astype(int)
    nba['game_props_hi_sum'] = nba.groupby('game_key')['_ph'].transform('sum')
    nba['game_props_hi_other'] = nba['game_props_hi_sum'] - nba['_ph']
    # player-level features (same game + player; blank for non-player rows)
    has_pl = nba['player'].notna() & (nba['player'].astype(str).str.strip() != '')
    nba['_pl_key'] = np.where(has_pl, nba['game_key'].astype(str) + '|' + nba['player'].astype(str), '')
    pl_sz = nba[nba['_pl_key'] != ''].groupby('_pl_key')['market_ticker'].transform('size')
    nba['same_player_legs'] = 0.0
    nba.loc[nba['_pl_key'] != '', 'same_player_legs'] = pl_sz
    pl_hi = nba[nba['_pl_key'] != ''].groupby('_pl_key')['_hi'].transform('sum')
    nba['_pl_hi_sum'] = 0.0
    nba.loc[nba['_pl_key'] != '', '_pl_hi_sum'] = pl_hi
    nba['same_player_hi_other'] = np.where(nba['_pl_key'] != '', nba['_pl_hi_sum'] - nba['_hi'], 0)
    # team-level high-price legs in same game
    team_has = nba['subject_team'].notna()
    nba['_tm_key'] = np.where(team_has, nba['game_key'].astype(str) + '|' + nba['subject_team'].astype(str), '')
    tm_hi = nba[nba['_tm_key'] != ''].groupby('_tm_key')['_hi'].transform('sum')
    nba['_tm_hi_sum'] = 0.0
    nba.loc[nba['_tm_key'] != '', '_tm_hi_sum'] = tm_hi
    nba['same_team_hi_other'] = np.where(nba['_tm_key'] != '', nba['_tm_hi_sum'] - nba['_hi'], 0)

    # recent-minutes trend features (pregame base columns)
    nba['l5_minus_l10'] = nba['base_l5_min'] - nba['base_l10_min']
    nba['l10_minus_season'] = nba['base_l10_min'] - nba['base_season_min']
    return nba


def split_disc_hold(nba):
    disc = nba[nba['is_holdout'] == 0].copy().reset_index(drop=True)
    hold = nba[nba['is_holdout'] == 1].copy().reset_index(drop=True)
    return disc, hold


# ---------------- prior atom definitions (R1 old + R2 old/new, exact names) --------
def base_atoms(df):
    p = df['price']
    a = {}
    # old 54 (R1)
    a['price>=0.90'] = p >= 0.90
    a['price>=0.95'] = p >= 0.95
    a['price>=0.96'] = p >= 0.96
    a['price>=0.97'] = p >= 0.97
    a['price>=0.98'] = p >= 0.98
    a['price>=0.99'] = p >= 0.99
    a['price_band[0.95,0.97)'] = (p >= 0.95) & (p < 0.97)
    a['price_band[0.97,0.98)'] = (p >= 0.97) & (p < 0.98)
    a['price_band[0.98,0.99)'] = (p >= 0.98) & (p < 0.99)
    a['price_band[0.99,1.0]'] = p >= 0.99
    a['mtype=prop_reb'] = df['mtype'] == 'prop_reb'
    a['mtype=prop_ast'] = df['mtype'] == 'prop_ast'
    a['mtype=prop_3pt'] = df['mtype'] == 'prop_3pt'
    a['mtype=prop_pts'] = df['mtype'] == 'prop_pts'
    a['mtype=spread'] = df['mtype'] == 'spread'
    a['mtype=team_total'] = df['mtype'] == 'team_total'
    a['mtype=total'] = df['mtype'] == 'total'
    a['mtype=props'] = df['mtype'].astype(str).str.startswith('prop_')
    a['mtype=game_lines'] = df['mtype'].isin(['spread', 'total', 'team_total', 'moneyline'])
    a['side=yes'] = df['side'] == 'yes'
    a['side=no'] = df['side'] == 'no'
    a['prot=True'] = df['prot'].astype(bool)
    a['prot=False'] = ~df['prot'].astype(bool)
    a['live=False'] = ~df['live'].astype(bool)
    a['live=True'] = df['live'].astype(bool)
    a['b2b=False'] = df['b2b'] == False  # noqa: E712
    a['b2b=True'] = df['b2b'] == True  # noqa: E712
    a['opp_b2b=True'] = df['opp_b2b'] == True  # noqa: E712
    a['rest_days>=2'] = df['rest_days'] >= 2
    a['rest_days==1'] = df['rest_days'] == 1
    a['home_away=home'] = df['home_away'] == 'home'
    a['home_away=away'] = df['home_away'] == 'away'
    a['abs_spread>=7'] = df['abs_spread'] >= 7
    a['abs_spread>=10'] = df['abs_spread'] >= 10
    a['base_start_rate_l10>=0.8'] = df['base_start_rate_l10'] >= 0.8
    a['base_start_rate_l10==1'] = df['base_start_rate_l10'] == 1
    a['base_start_rate_l10<0.8'] = df['base_start_rate_l10'] < 0.8
    a['base_l5_min>=28'] = df['base_l5_min'] >= 28
    a['base_l5_min<25'] = df['base_l5_min'] < 25
    a['lead_h>=1'] = df['lead_h'] >= 1
    a['lead_h[0,2]'] = (df['lead_h'] >= 0) & (df['lead_h'] <= 2)
    a['lead_h>4'] = df['lead_h'] > 4
    a['period=full'] = df['period'] == 'full'
    a['model_p>=0.90'] = df['model_p'] >= 0.90
    a['model_p>=0.95'] = df['model_p'] >= 0.95
    a['model_p>=0.97'] = df['model_p'] >= 0.97
    a['model_p>=0.98'] = df['model_p'] >= 0.98
    a['model_p>=price'] = df['model_p'] >= df['price']
    a['model_p-price>=0.03'] = (df['model_p'] - df['price']) >= 0.03
    a['cal_p>=0.90'] = df['cal_p'] >= 0.90
    a['cal_p>=0.95'] = df['cal_p'] >= 0.95
    a['cal_p>=0.96'] = df['cal_p'] >= 0.96
    a['cal_p>=0.97'] = df['cal_p'] >= 0.97
    a['cal_p>=0.98'] = df['cal_p'] >= 0.98
    a['cal_p>=price'] = df['cal_p'] >= df['price']
    # R2 new atoms
    a['price>=0.975'] = p >= 0.975
    a['price>=0.985'] = p >= 0.985
    a['price==0.97'] = eq(p, 0.97)
    a['price==0.98'] = eq(p, 0.98)
    a['price==0.99'] = eq(p, 0.99)
    a['price==1.0'] = p >= 0.999
    a['price_band[0.95,0.96)'] = (p >= 0.95) & (p < 0.96)
    a['price_band[0.96,0.97)'] = (p >= 0.96) & (p < 0.97)
    a['price_band[0.96,0.98)'] = (p >= 0.96) & (p < 0.98)
    a['price_band[0.96,0.99)'] = (p >= 0.96) & (p < 0.99)
    a['price_band[0.97,0.99)'] = (p >= 0.97) & (p < 0.99)
    a['price_band[0.975,0.985)'] = (p >= 0.975) & (p < 0.985)
    a['price_band[0.98,1.0]'] = p >= 0.98
    for t in ['prop_reb', 'prop_ast', 'prop_3pt', 'prop_pts', 'spread', 'team_total',
              'total', 'prop_pra', 'prop_stl', 'prop_blk', 'prop_2d', 'alt_spread', 'moneyline']:
        a[f'mtype2={t}'] = df['mtype2'] == t
    a['mtype2=prop_other'] = df['mtype2'].isin(['prop_pra', 'prop_stl', 'prop_blk', 'prop_2d'])
    a['mtype2=game_lines'] = df['mtype2'].isin(['spread', 'alt_spread', 'total', 'team_total', 'moneyline'])
    a['period=period'] = df['period'] == 'period'
    a['base_start_rate_l10>=0.9'] = df['base_start_rate_l10'] >= 0.9
    a['base_start_rate_l10>=0.99'] = df['base_start_rate_l10'] >= 0.99
    a['base_start_rate_l10==0'] = df['base_start_rate_l10'] == 0
    a['base_l5_min>=30'] = df['base_l5_min'] >= 30
    a['base_l5_min>=32'] = df['base_l5_min'] >= 32
    a['base_l5_min<=24'] = df['base_l5_min'] <= 24
    a['base_l5_min<=22'] = df['base_l5_min'] <= 22
    a['base_dnp_l5==0'] = df['base_dnp_l5'] == 0
    a['base_dnp_l5>=1'] = df['base_dnp_l5'] >= 1
    a['base_n>=15'] = df['base_n'] >= 15
    a['base_n>=25'] = df['base_n'] >= 25
    a['abs_spread>=3'] = df['abs_spread'] >= 3
    a['abs_spread>=5'] = df['abs_spread'] >= 5
    a['abs_spread<5'] = df['abs_spread'] < 5
    a['abs_spread<3'] = df['abs_spread'] < 3
    a['rest_days>=3'] = df['rest_days'] >= 3
    a['rest_days<=1'] = df['rest_days'] <= 1
    a['rest_days==2'] = df['rest_days'] == 2
    a['n_tickets>=2'] = df['n_tickets'] >= 2
    a['n_tickets>=3'] = df['n_tickets'] >= 3
    a['n_tickets>=5'] = df['n_tickets'] >= 5
    a['n_tickets==1'] = df['n_tickets'] == 1
    a['lead_h>=2'] = df['lead_h'] >= 2
    a['lead_h>=6'] = df['lead_h'] >= 6
    a['lead_h<0'] = df['lead_h'] < 0
    a['lead_h_band[0,1)'] = (df['lead_h'] >= 0) & (df['lead_h'] < 1)
    a['model_p>=0.96'] = df['model_p'] >= 0.96
    a['model_p>=0.99'] = df['model_p'] >= 0.99
    a['model_p_notna'] = df['model_p'].notna()
    a['model_p-price>=0.05'] = (df['model_p'] - df['price']) >= 0.05
    a['model_p-price>=0.10'] = (df['model_p'] - df['price']) >= 0.10
    a['model_p-price<0'] = (df['model_p'] - df['price']) < 0
    a['cal_p>=0.99'] = df['cal_p'] >= 0.99
    a['cal_p_notna'] = df['cal_p'].notna()
    a['cal_p-model_p>=0.03'] = (df['cal_p'] - df['model_p']) >= 0.03
    return {k: v.fillna(False).to_numpy(bool) for k, v in a.items()}


# ---------------- R3 new atoms ----------------
def r3_atoms(df):
    p = df['price']
    a = {}
    # ---- ticket / game / player context (NEW in GB200-002 lane)
    a['ticket_size==1'] = df['ticket_size'] == 1
    a['ticket_size==2'] = df['ticket_size'] == 2
    a['ticket_size>=2'] = df['ticket_size'] >= 2
    a['ticket_size>=3'] = df['ticket_size'] >= 3
    a['ticket_size>=5'] = df['ticket_size'] >= 5
    a['ticket_size>=10'] = df['ticket_size'] >= 10
    a['ticket_other_highprice>=1'] = df['ticket_hi_other'] >= 1
    a['ticket_other_highprice>=2'] = df['ticket_hi_other'] >= 2
    a['ticket_other_highprice==0'] = df['ticket_hi_other'] == 0
    a['ticket_all_high'] = df['ticket_all_high']
    a['ticket_is_max_price'] = df['ticket_is_max_price']
    a['ticket_is_unique_max'] = df['ticket_is_max_price'] & (
        df.groupby('ticket')['price'].transform(lambda s: (s == s.max()).sum()) == 1)
    a['ticket_is_min_price'] = df['ticket_is_min_price']
    a['ticket_other_max_ge95'] = df['ticket_other_max'] >= 0.95
    a['ticket_other_max_lt95'] = df['ticket_other_max'] < 0.95
    a['ticket_other_min_ge90'] = df['ticket_other_min'] >= 0.90
    a['ticket_yes_share>=0.8'] = df['ticket_yes_share'] >= 0.8
    a['ticket_yes_share<=0.5'] = df['ticket_yes_share'] <= 0.5
    a['ticket_has_same_market_other_side'] = df['ticket_has_same_market_other_side']
    a['ticket_game_count==1'] = df['ticket_game_count'] == 1
    a['ticket_game_count>=2'] = df['ticket_game_count'] >= 2
    a['ticket_mtype2_count==1'] = df['ticket_mtype2_count'] == 1
    a['ticket_mtype2_count>=2'] = df['ticket_mtype2_count'] >= 2
    a['game_hi_other>=1'] = df['game_hi_other'] >= 1
    a['game_hi_other>=3'] = df['game_hi_other'] >= 3
    a['game_hi_other==0'] = df['game_hi_other'] == 0
    a['game_props_hi_other>=1'] = df['game_props_hi_other'] >= 1
    a['leg_is_game_max_price'] = df['leg_is_game_max_price']
    a['price_below_game_max'] = df['price_minus_game_max'] < -1e-9
    a['price_below_game_max_ge0.02'] = df['price_minus_game_max'] <= -0.02
    a['same_player_legs>=2'] = df['same_player_legs'] >= 2
    a['same_player_hi_other>=1'] = df['same_player_hi_other'] >= 1
    a['same_team_hi_other>=1'] = df['same_team_hi_other'] >= 1
    # ---- model / calibration structure (NEW granular bands & agreement atoms)
    a['both_models_notna'] = df['model_p'].notna() & df['cal_p'].notna()
    a['model_p_band[0.90,0.95)'] = (df['model_p'] >= 0.90) & (df['model_p'] < 0.95)
    a['model_p_band[0.95,0.97)'] = (df['model_p'] >= 0.95) & (df['model_p'] < 0.97)
    a['model_p_band[0.97,0.98)'] = (df['model_p'] >= 0.97) & (df['model_p'] < 0.98)
    a['model_p_band[0.98,0.99)'] = (df['model_p'] >= 0.98) & (df['model_p'] < 0.99)
    a['model_p_band[0.99,1.0]'] = df['model_p'] >= 0.99
    a['cal_p_band[0.85,0.90)'] = (df['cal_p'] >= 0.85) & (df['cal_p'] < 0.90)
    a['cal_p_band[0.90,0.95)'] = (df['cal_p'] >= 0.90) & (df['cal_p'] < 0.95)
    a['cal_p_band[0.95,0.97)'] = (df['cal_p'] >= 0.95) & (df['cal_p'] < 0.97)
    a['cal_p_band[0.97,0.98)'] = (df['cal_p'] >= 0.97) & (df['cal_p'] < 0.98)
    a['cal_p_band[0.98,0.99)'] = (df['cal_p'] >= 0.98) & (df['cal_p'] < 0.99)
    a['cal_p_band[0.99,1.0]'] = df['cal_p'] >= 0.99
    a['model_p>=price'] = df['model_p'] >= df['price']
    a['cal_p>=price'] = df['cal_p'] >= df['price']
    a['both_models>=price'] = (df['model_p'] >= df['price']) & (df['cal_p'] >= df['price'])
    a['model_above_price_ge0.02'] = (df['model_p'] - df['price']) >= 0.02
    a['model_below_price_ge0.02'] = (df['model_p'] - df['price']) <= -0.02
    a['model_minus_cal>=0.02'] = (df['model_p'] - df['cal_p']) >= 0.02
    a['cal_minus_model>=0.02'] = (df['cal_p'] - df['model_p']) >= 0.02
    a['abs_model_cal<=0.02'] = (df['model_p'] - df['cal_p']).abs() <= 0.02
    a['both_models>=0.95'] = (df['model_p'] >= 0.95) & (df['cal_p'] >= 0.95)
    a['both_models>=0.97'] = (df['model_p'] >= 0.97) & (df['cal_p'] >= 0.97)
    a['model_ge_price_or_cal_ge_price'] = (df['model_p'] >= df['price']) | (df['cal_p'] >= df['price'])
    # composite confirmation scores (count of independent confirmations at price>=0.95)
    c_price = p >= 0.95
    c_mod = df['model_p'] >= 0.95
    c_cal = df['cal_p'] >= 0.95
    c_sit = (df['base_dnp_l5'] == 0) & (df['base_l5_min'] >= 25) & (df['base_start_rate_l10'] >= 0.8)
    a['confirm_score>=2'] = (c_price.astype(int) + c_mod.astype(int) + c_cal.astype(int) + c_sit.astype(int)) >= 2
    a['confirm_score>=3'] = (c_price.astype(int) + c_mod.astype(int) + c_cal.astype(int) + c_sit.astype(int)) >= 3
    a['confirm_score==4'] = c_price & c_mod & c_cal & c_sit
    a['price_ge95_and_model_ge95'] = c_price & c_mod
    a['price_ge95_and_model_ge_price'] = c_price & (df['model_p'] >= df['price'])
    a['price_ge95_and_both_models_ge_price'] = c_price & (df['model_p'] >= df['price']) & (df['cal_p'] >= df['price'])
    # ---- new price ticks / boundaries (exact ticks not in prior B grid)
    a['price==0.95'] = eq(p, 0.95)
    a['price==0.96'] = eq(p, 0.96)
    a['price>=0.955'] = p >= 0.955
    a['price>=0.965'] = p >= 0.965
    # ---- refined role / minutes / rest thresholds (high-price context)
    a['base_l5_min>=26'] = df['base_l5_min'] >= 26
    a['base_l5_min>=34'] = df['base_l5_min'] >= 34
    a['base_l10_min>=28'] = df['base_l10_min'] >= 28
    a['base_season_min<25'] = df['base_season_min'] < 25
    a['l5_minus_l10>=1'] = df['l5_minus_l10'] >= 1
    a['l5_minus_l10<=-1'] = df['l5_minus_l10'] <= -1
    a['l10_minus_season>=1'] = df['l10_minus_season'] >= 1
    a['base_start_rate_l10>=0.95'] = df['base_start_rate_l10'] >= 0.95
    a['base_start_rate_l10<0.5'] = df['base_start_rate_l10'] < 0.5
    a['base_n<15'] = df['base_n'] < 15
    a['base_n>=20'] = df['base_n'] >= 20
    a['rest_days>=4'] = df['rest_days'] >= 4
    a['rest_days==4'] = df['rest_days'] == 4
    a['b2b=False_opp_b2b=True'] = (df['b2b'] == False) & (df['opp_b2b'] == True)  # noqa: E712
    a['b2b=True_opp_b2b=False'] = (df['b2b'] == True) & (df['opp_b2b'] == False)  # noqa: E712
    a['abs_spread<2'] = df['abs_spread'] < 2
    a['abs_spread>=12'] = df['abs_spread'] >= 12
    a['mtype=prop_stock'] = df['mtype'] == 'prop_stock'
    return {k: v.fillna(False).to_numpy(bool) for k, v in a.items()}


def parse_rule(rule):
    """Return (base_parts, or_parts) for 'A & B & (C | D)' or 'A & B'."""
    if '(' in rule:
        m = re.match(r'^(.+?)\s*&\s*\((.+)\)$', rule)
        if not m:
            raise ValueError(rule)
        base = [x.strip() for x in m.group(1).split(' & ')]
        orp = [x.strip() for x in m.group(2).split(' | ')]
        return base, orp
    return [x.strip() for x in rule.split(' & ')], None


def eval_rule(atoms, rule):
    base, orp = parse_rule(rule)
    mask = None
    for p in base:
        m = atoms[p]
        mask = m.copy() if mask is None else (mask & m)
    if orp is not None:
        om = np.zeros_like(mask)
        for p in orp:
            om |= atoms[p]
        mask = mask & om
    return mask


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    den = 1 + z * z / n
    ctr = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, ctr - half), min(1.0, ctr + half))


def bh_q(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for pos in range(m - 1, -1, -1):
        i = order[pos]
        rank = pos + 1
        val = min(prev, p[i] * m / rank)
        q[i] = min(1.0, val)
        prev = val
    return q
