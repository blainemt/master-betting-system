#!/usr/bin/env python3
"""GB200-026-R3 NFL B_nearlocks refill pass 3: shared atoms + features.

Builds on R2's prior atoms (reused only to reconstruct prior masks for dedupe
and to combine with new atoms). All new atoms use pregame / earlier-date
information only. Causal player/series history is computed from strictly
earlier dates (never same-date outcomes, never holdout outcomes).
NFL only.
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

WORK = Path(__file__).resolve().parent
R2_DIR = WORK.parent / '00_FBQ-GB200-026-R2_nfl_B_nearlocks_work'
if str(R2_DIR) not in sys.path:
    sys.path.insert(0, str(R2_DIR))
import refill2_atoms as A2  # noqa: E402


# ---------------------------------------------------------------------------
# generic helpers
# ---------------------------------------------------------------------------
def parse_ticker_line(t):
    if pd.isna(t):
        return np.nan
    parts = str(t).rsplit('-', 1)
    if len(parts) == 2 and re.fullmatch(r'\d+', parts[1]):
        return float(int(parts[1]))
    return np.nan


def causal_stats(dates, keys, hits, extra_mask=None, lastk=5):
    """Prior stats from strictly earlier dates (excludes same-date outcomes).

    keys: 1-D array of strings ('' = missing, skipped).
    extra_mask: optional bool array; if given, state updates only for rows where
    extra_mask is True, but prior stats are assigned to all rows.
    Returns: prior_n, prior_sum, prev_hit, lastk_sum, lastk_n
    """
    n = len(dates)
    pn = np.zeros(n, dtype=float)
    ps = np.zeros(n, dtype=float)
    prev = np.full(n, np.nan)
    lks = np.zeros(n, dtype=float)
    lkn = np.zeros(n, dtype=float)
    state = {}
    for dt in sorted(pd.unique(dates)):
        idx = np.flatnonzero(dates == dt)
        for i in idx:
            k = keys[i]
            if k == '':
                continue
            st = state.get(k)
            if st is not None:
                pn[i] = st['n']
                ps[i] = st['s']
                prev[i] = np.nan if st['prev'] is None else st['prev']
                lks[i] = sum(st['last'])
                lkn[i] = len(st['last'])
        for i in idx:
            if extra_mask is not None and not extra_mask[i]:
                continue
            k = keys[i]
            if k == '':
                continue
            st = state.get(k)
            if st is None:
                st = {'n': 0.0, 's': 0.0, 'prev': None, 'last': []}
                state[k] = st
            h = float(hits[i])
            st['n'] += 1.0
            st['s'] += h
            st['prev'] = h
            st['last'].append(h)
            if len(st['last']) > lastk:
                st['last'].pop(0)
    return pn, ps, prev, lks, lkn


def _add_causal_block(full, date_col, hit_col, key, prefix, extra_mask=None):
    dates = full[date_col].astype(str).to_numpy()
    hits = full[hit_col].to_numpy(float)
    pn, ps, prev, lks, lkn = causal_stats(dates, key, hits, extra_mask=extra_mask)
    full[prefix + '_prior_n'] = pn
    full[prefix + '_prior_sum'] = ps
    full[prefix + '_prior_hit'] = np.where(pn > 0, ps / np.maximum(pn, 1.0), np.nan)
    full[prefix + '_last5_n'] = lkn
    full[prefix + '_last5_hit'] = np.where(lkn > 0, lks / np.maximum(lkn, 1.0), np.nan)
    full[prefix + '_prev_hit'] = prev


# ---------------------------------------------------------------------------
# 1) REAL DISTINCT LEGS (NFL): R3 features + atoms
# ---------------------------------------------------------------------------
def compute_line_stats(d):
    out = {}
    g = d.dropna(subset=['line'])
    for s, sub in g.groupby('series'):
        vals = sub['line'].to_numpy(float)
        if len(vals) == 0:
            continue
        out[str(s)] = {
            'median': float(np.median(vals)),
            'q25': float(np.quantile(vals, 0.25)),
            'q75': float(np.quantile(vals, 0.75)),
        }
    return out


def prepare_real3(df, line_stats=None):
    d = A2.prepare_real2(df)
    d['line'] = d['market_ticker'].map(parse_ticker_line)
    if line_stats is None:
        line_stats = compute_line_stats(d)
    ser = d['series'].astype(str)
    d['series_line_median'] = ser.map({k: v['median'] for k, v in line_stats.items()})
    d['series_line_q25'] = ser.map({k: v['q25'] for k, v in line_stats.items()})
    d['series_line_q75'] = ser.map({k: v['q75'] for k, v in line_stats.items()})
    # player / series overlap structure
    d['same_player_n_game'] = 1
    pm = d['player'].notna()
    if pm.any():
        d.loc[pm, 'same_player_n_game'] = (
            d[pm].groupby(['game_key', 'player'])['player'].transform('size'))
    d['same_player_n_ticket'] = 1
    if pm.any():
        d.loc[pm, 'same_player_n_ticket'] = (
            d[pm].groupby(['ticket', 'player'])['player'].transform('size'))
    ser_key = d['series'].fillna('').astype(str)
    d['_ser_key'] = ser_key
    d['game_n_same_series'] = d.groupby(['game_key', '_ser_key'])['_ser_key'].transform('size')
    d['game_other_same_series'] = d['game_n_same_series'] >= 2
    d['ticket_n_same_series'] = d.groupby(['ticket', '_ser_key'])['_ser_key'].transform('size')
    d['ticket_other_same_series'] = d['ticket_n_same_series'] >= 2
    d['ticket_n_distinct_players'] = d.groupby('ticket')['player'].transform('nunique')
    d['ticket_n_distinct_series'] = d.groupby('ticket')['series'].transform('nunique')
    d['game_n_distinct_players'] = d.groupby('game_key')['player'].transform('nunique')
    # ticket / game price structure
    g = d.groupby('ticket')['price']
    d['ticket_max_gap'] = d['ticket_max_price'] - d['price']
    d['ticket_price_range'] = d['ticket_max_price'] - d['ticket_min_price']
    d['ticket_price_std'] = g.transform('std').fillna(0.0)
    d['ticket_median_price'] = g.transform('median')
    d['is_ticket_top_price'] = d['price'] >= d['ticket_max_price'] - 1e-9
    d['is_ticket_bottom_price'] = d['price'] <= d['ticket_min_price'] + 1e-9
    d['price_rank_top_half_ticket'] = d['price'] >= d['ticket_median_price']
    d['ticket_has_higher_price_leg'] = d['ticket_max_price'] > d['price'] + 1e-9
    d['ticket_has_lower_price_leg'] = d['ticket_min_price'] < d['price'] - 1e-9
    d['game_mean_price'] = d.groupby('game_key')['price'].transform('mean')
    d['game_max_price'] = d.groupby('game_key')['price'].transform('max')
    tmp = d.assign(_h90=(d['price'] >= 0.90).astype(float))
    d['game_share_high90'] = tmp.groupby('game_key')['_h90'].transform('mean')
    # timing
    gd = pd.to_datetime(d['game_date'], errors='coerce')
    d['game_dow'] = gd.dt.dayofweek
    d['game_is_sunday'] = d['game_dow'] == 6
    d['game_is_thursday'] = d['game_dow'] == 3
    d['game_is_monday'] = d['game_dow'] == 0
    d['game_is_saturday'] = d['game_dow'] == 5
    # model / calibration availability / gaps
    d['has_model_only'] = d['model_p'].notna() & d['cal_p'].isna()
    d['has_cal_only'] = d['cal_p'].notna() & d['model_p'].isna()
    d['cal_minus_price_abs'] = (d['cal_p'] - d['price']).abs()
    d['model_minus_price_abs'] = (d['model_p'] - d['price']).abs()
    # tag tokens not atomized in prior passes
    tag = d['tag'].fillna('').astype(str)
    for tok in ['100X', '500', 'ALL85', '90A', 'EVE', 'LATE', 'W4']:
        d['tag_has_' + tok] = tag.str.contains(tok, regex=False)
    d['has_player'] = d['player'].notna()
    d['_player_nz'] = d['player'].fillna('').astype(str)
    d['_series_nz'] = d['series'].fillna('').astype(str)
    d['_player_series_nz'] = np.where(
        (d['_player_nz'] != '') & (d['_series_nz'] != ''),
        d['_player_nz'] + '|' + d['_series_nz'], '')
    return d


def attach_real_causal(disc, hold=None):
    """Attach causal prior-history columns using strictly earlier dates.

    Discovery outcomes update the state; holdout outcomes never update state
    before they are scored (same-date exclusion + holdout is last date).
    """
    d = disc.copy()
    d['_split_tag'] = 'disc'
    if hold is not None:
        h = hold.copy()
        h['_split_tag'] = 'hold'
        full = pd.concat([d, h], ignore_index=True, sort=False)
    else:
        full = d.reset_index(drop=True)
    date_col = 'placed_date'
    hit_col = 'hit'
    pkey = full['_player_nz'].to_numpy()
    skey = full['_series_nz'].to_numpy()
    pskey = full['_player_series_nz'].to_numpy()
    hi = (full['price'] >= 0.85).to_numpy()
    _add_causal_block(full, date_col, hit_col, pkey, 'player')
    _add_causal_block(full, date_col, hit_col, pskey, 'player_series')
    _add_causal_block(full, date_col, hit_col, skey, 'series')
    _add_causal_block(full, date_col, hit_col, pkey, 'player_hi', extra_mask=hi)
    if hold is not None:
        disc_out = full[full['_split_tag'] == 'disc'].drop(columns=['_split_tag']).reset_index(drop=True)
        hold_out = full[full['_split_tag'] == 'hold'].drop(columns=['_split_tag']).reset_index(drop=True)
        return disc_out, hold_out
    return full.drop(columns=['_split_tag']).reset_index(drop=True)


def _alt_low(d):
    m = d['mtype'].astype(str)
    ln = d['line']
    return (
        ((m == 'prop_rec') & (ln <= 2)) |
        ((m == 'prop_recyds') & (ln <= 25)) |
        ((m == 'prop_rshyds') & (ln <= 50)) |
        ((m == 'prop_passyds') & (ln <= 200)) |
        ((m == 'prop_td') & (ln <= 1)) |
        ((m == 'prop_passtds') & (ln <= 1))
    )


def _alt_high(d):
    m = d['mtype'].astype(str)
    ln = d['line']
    return (
        ((m == 'prop_rec') & (ln >= 4)) |
        ((m == 'prop_recyds') & (ln >= 60)) |
        ((m == 'prop_rshyds') & (ln >= 90)) |
        ((m == 'prop_passyds') & (ln >= 300)) |
        ((m == 'prop_td') & (ln >= 2))
    )


REAL3_NEW_ATOMS = {
    # line value parsed from market_ticker
    'line_parse_ok': lambda d: d['line'].notna(),
    'line_low_alt': _alt_low,
    'line_high_alt': _alt_high,
    'line_below_series_median': lambda d: d['line'] < d['series_line_median'],
    'line_above_series_median': lambda d: d['line'] > d['series_line_median'],
    'line_le_series_q25': lambda d: d['line'] <= d['series_line_q25'],
    'line_ge_series_q75': lambda d: d['line'] >= d['series_line_q75'],
    'rec_line<=2': lambda d: (d['mtype'] == 'prop_rec') & (d['line'] <= 2),
    'recyds_line<=25': lambda d: (d['mtype'] == 'prop_recyds') & (d['line'] <= 25),
    'recyds_line<=40': lambda d: (d['mtype'] == 'prop_recyds') & (d['line'] <= 40),
    'rshyds_line<=50': lambda d: (d['mtype'] == 'prop_rshyds') & (d['line'] <= 50),
    'rshyds_line<=70': lambda d: (d['mtype'] == 'prop_rshyds') & (d['line'] <= 70),
    'passyds_line<=200': lambda d: (d['mtype'] == 'prop_passyds') & (d['line'] <= 200),
    'passyds_line<=225': lambda d: (d['mtype'] == 'prop_passyds') & (d['line'] <= 225),
    'td_line<=1': lambda d: (d['mtype'] == 'prop_td') & (d['line'] <= 1),
    'total_line<=45': lambda d: (d['mtype'] == 'total') & (d['line'] <= 45),
    'total_line>=48': lambda d: (d['mtype'] == 'total') & (d['line'] >= 48),
    # causal player / series history (strictly earlier dates)
    'player_prior_n>=3': lambda d: d['player_prior_n'] >= 3,
    'player_prior_n>=5': lambda d: d['player_prior_n'] >= 5,
    'player_prior_n>=10': lambda d: d['player_prior_n'] >= 10,
    'player_prior_hit>=0.85': lambda d: d['player_prior_hit'] >= 0.85,
    'player_prior_hit>=0.90': lambda d: d['player_prior_hit'] >= 0.90,
    'player_prior_hit>=0.95': lambda d: d['player_prior_hit'] >= 0.95,
    'player_prior_hit>=price': lambda d: d['player_prior_hit'] >= d['price'],
    'player_last5_n>=3': lambda d: d['player_last5_n'] >= 3,
    'player_last5_hit>=0.80': lambda d: d['player_last5_hit'] >= 0.80,
    'player_last5_all_won': lambda d: (d['player_last5_n'] >= 3) & (d['player_last5_hit'] >= 0.999),
    'player_series_prior_n>=3': lambda d: d['player_series_prior_n'] >= 3,
    'player_series_prior_hit>=0.90': lambda d: d['player_series_prior_hit'] >= 0.90,
    'player_prev_hit==1': lambda d: d['player_prev_hit'] == 1,
    'player_prev_hit==0': lambda d: d['player_prev_hit'] == 0,
    'series_prior_n>=20': lambda d: d['series_prior_n'] >= 20,
    'series_prior_hit>=0.80': lambda d: d['series_prior_hit'] >= 0.80,
    'series_prior_hit>=price': lambda d: d['series_prior_hit'] >= d['price'],
    'player_hi_prior_n>=3': lambda d: d['player_hi_prior_n'] >= 3,
    'player_hi_prior_hit>=0.90': lambda d: d['player_hi_prior_hit'] >= 0.90,
    'player_hi_prior_hit>=0.95': lambda d: d['player_hi_prior_hit'] >= 0.95,
    # same-player / same-series / ticket structure
    'same_player_n_game>=2': lambda d: d['same_player_n_game'] >= 2,
    'same_player_n_ticket>=2': lambda d: d['same_player_n_ticket'] >= 2,
    'game_other_same_series': lambda d: d['game_other_same_series'],
    'ticket_other_same_series': lambda d: d['ticket_other_same_series'],
    'ticket_n_distinct_players>=2': lambda d: d['ticket_n_distinct_players'] >= 2,
    'ticket_n_distinct_series>=2': lambda d: d['ticket_n_distinct_series'] >= 2,
    'ticket_n_distinct_series>=3': lambda d: d['ticket_n_distinct_series'] >= 3,
    'game_n_distinct_players>=10': lambda d: d['game_n_distinct_players'] >= 10,
    # ticket price structure
    'is_ticket_top_price': lambda d: d['is_ticket_top_price'],
    'is_ticket_bottom_price': lambda d: d['is_ticket_bottom_price'],
    'price_rank_top_half_ticket': lambda d: d['price_rank_top_half_ticket'],
    'ticket_max_gap<=0.03': lambda d: d['ticket_max_gap'] <= 0.03,
    'ticket_max_gap<=0.05': lambda d: d['ticket_max_gap'] <= 0.06,
    'ticket_price_range<=0.10': lambda d: d['ticket_price_range'] <= 0.10,
    'ticket_price_range<=0.20': lambda d: d['ticket_price_range'] <= 0.20,
    'ticket_price_std<=0.05': lambda d: d['ticket_price_std'] <= 0.05,
    'ticket_has_higher_price_leg': lambda d: d['ticket_has_higher_price_leg'],
    'ticket_has_lower_price_leg': lambda d: d['ticket_has_lower_price_leg'],
    'game_mean_price>=0.85': lambda d: d['game_mean_price'] >= 0.85,
    'game_mean_price>=0.90': lambda d: d['game_mean_price'] >= 0.90,
    'game_max_price>=0.97': lambda d: d['game_max_price'] >= 0.97,
    'game_share_high90>=0.25': lambda d: d['game_share_high90'] >= 0.25,
    'game_share_high90>=0.50': lambda d: d['game_share_high90'] >= 0.50,
    # timing / day of week
    'game_is_sunday': lambda d: d['game_is_sunday'],
    'game_is_thursday': lambda d: d['game_is_thursday'],
    'game_is_monday': lambda d: d['game_is_monday'],
    'game_is_saturday': lambda d: d['game_is_saturday'],
    'days_before_game>=4': lambda d: d['days_before_game'] >= 4,
    'lead_h_band[8,12)': lambda d: (d['lead_h'] >= 8) & (d['lead_h'] < 12),
    'lead_h_band[12,16)': lambda d: (d['lead_h'] >= 12) & (d['lead_h'] < 16),
    'lead_h_band[16,24)': lambda d: (d['lead_h'] >= 16) & (d['lead_h'] < 24),
    'lead_h>=30': lambda d: d['lead_h'] >= 30,
    # model / calibration extended
    'model_p>=0.96': lambda d: d['model_p'] >= 0.96,
    'cal_p>=0.92': lambda d: d['cal_p'] >= 0.92,
    'cal_p>=0.94': lambda d: d['cal_p'] >= 0.94,
    'cal_p<0.85': lambda d: d['cal_p'] < 0.85,
    'cal_minus_price_abs<=0.02': lambda d: d['cal_minus_price_abs'] <= 0.02,
    'model_minus_price_abs<=0.02': lambda d: d['model_minus_price_abs'] <= 0.02,
    'has_model_only': lambda d: d['has_model_only'],
    'has_cal_only': lambda d: d['has_cal_only'],
    # tag tokens / multiplicity
    'tag_has_100X': lambda d: d['tag_has_100X'],
    'tag_has_500': lambda d: d['tag_has_500'],
    'tag_has_ALL85': lambda d: d['tag_has_ALL85'],
    'tag_has_90A': lambda d: d['tag_has_90A'],
    'tag_has_EVE': lambda d: d['tag_has_EVE'],
    'tag_has_LATE': lambda d: d['tag_has_LATE'],
    'tag_has_W4': lambda d: d['tag_has_W4'],
    'has_player': lambda d: d['has_player'],
    'n_tickets>=6': lambda d: d['n_tickets'] >= 6,
    'n_tickets>=20': lambda d: d['n_tickets'] >= 20,
    'n_tickets<=2': lambda d: d['n_tickets'] <= 2,
}

REAL3_ATOMS = {**A2.REAL_ATOMS, **REAL3_NEW_ATOMS}

REAL3_CORE = [
    'price_band[0.80,0.95)', 'price>=0.95', 'price>=0.97', 'price_band[0.94,0.96)',
    'price_band[0.85,0.90)', 'price_band[0.90,0.95)', 'price>=0.90',
    'side=yes', 'side=no', 'live=False', 'live=True', 'prot=True', 'prot=False',
    'mtype=prop_recyds', 'mtype=prop_rshyds', 'mtype=prop_rec',
    'mtype=prop_passyds', 'mtype=prop_td', 'mtype=props', 'mtype=game_lines',
    'prop_recyds_no', 'not_prop_recyds_no',
    'series=KXNFLRECYDS', 'series=KXNFLRSHYDS', 'series=KXNFLREC',
    'series=KXNFLRECYDSPROT', 'series=KXNFLPASSYDS',
    'model_and_cal_present', 'model_p>=price', 'cal_p>=price', 'tag_present',
    'ticket_n_legs>=10', 'game_n_legs>=10', 'slate_n_games>=5',
    'days_before_game==0', 'lead_h>=12',
]
REAL3_CORE_SMALL = [
    'price_band[0.80,0.95)', 'price>=0.95', 'price>=0.97',
    'side=yes', 'side=no', 'live=False', 'prot=True',
    'mtype=prop_recyds', 'series=KXNFLRECYDS', 'series=KXNFLRSHYDS',
]


# ---------------------------------------------------------------------------
# 2) KALSHI 85-95c NFL: R3 features + atoms
# ---------------------------------------------------------------------------
def prepare_kalshi3(d):
    x = A2.prepare_kalshi(d)
    if 'hit' not in x.columns and 'outcome_hit' in x.columns:
        x['hit'] = x['outcome_hit'].astype(int)
    x['k_line'] = x['kalshi_ticker'].map(parse_ticker_line)
    x['mid'] = (x['bid'] + x['ask']) / 2.0
    x['mid_minus_ask'] = x['mid'] - x['ask']
    x['bid_ask_ratio'] = np.where(x['ask'] > 0, x['bid'] / x['ask'], np.nan)
    # line quantiles within ticker (line values are pregame market info)
    med = x.groupby('ticker')['k_line'].transform('median')
    q25 = x.groupby('ticker')['k_line'].transform(lambda s: s.quantile(0.25))
    q75 = x.groupby('ticker')['k_line'].transform(lambda s: s.quantile(0.75))
    x['k_line_median'] = med
    x['k_line_q25'] = q25
    x['k_line_q75'] = q75
    dt = pd.to_datetime(x['date'], errors='coerce')
    x['dow'] = dt.dt.dayofweek
    x['dow_weekend'] = x['dow'] >= 5
    x['dow_sunday'] = x['dow'] == 6
    # both sides of same player in same game
    if 'player' in x.columns:
        pl = x['player'].fillna('')
        x['_pl'] = pl
        x['player_n_sides_game'] = 0
        m = pl != ''
        if m.any():
            x.loc[m, 'player_n_sides_game'] = (
                x[m].groupby(['game', '_pl'])['side'].transform('nunique'))
        x['player_both_sides_game'] = x['player_n_sides_game'] >= 2
    else:
        x['player_both_sides_game'] = False
    x['_pl_nz'] = x.get('player', pd.Series('', index=x.index)).fillna('').astype(str)
    x['_ticker_nz'] = x['ticker'].astype(str)
    x['_team_nz'] = x.get('team', pd.Series('', index=x.index)).fillna('').astype(str)
    x['_pl_tk_nz'] = np.where((x['_pl_nz'] != '') & (x['_ticker_nz'] != ''),
                              x['_pl_nz'] + '|' + x['_ticker_nz'], '')
    hi = (x['ask'] >= 0.88).to_numpy()
    _add_causal_block(x, 'date', 'hit', x['_pl_nz'].to_numpy(), 'player')
    _add_causal_block(x, 'date', 'hit', x['_ticker_nz'].to_numpy(), 'ticker')
    _add_causal_block(x, 'date', 'hit', x['_pl_tk_nz'].to_numpy(), 'player_ticker')
    _add_causal_block(x, 'date', 'hit', x['_team_nz'].to_numpy(), 'team')
    _add_causal_block(x, 'date', 'hit', x['_pl_nz'].to_numpy(), 'player_hi', extra_mask=hi)
    return x


def _k_low_line(d):
    t = d['ticker'].astype(str)
    ln = d['k_line']
    return (
        ((t == 'KXNFLRECYDS') & (ln <= 25)) |
        ((t == 'KXNFLREC') & (ln <= 4)) |
        ((t == 'KXNFLRSHYDS') & (ln <= 40)) |
        ((t == 'KXNFLPASSYDS') & (ln <= 225)) |
        ((t == 'KXNFLTOTAL') & (ln <= 45))
    )


def _k_high_line(d):
    t = d['ticker'].astype(str)
    ln = d['k_line']
    return (
        ((t == 'KXNFLRECYDS') & (ln >= 60)) |
        ((t == 'KXNFLREC') & (ln >= 6)) |
        ((t == 'KXNFLRSHYDS') & (ln >= 90)) |
        ((t == 'KXNFLPASSYDS') & (ln >= 300)) |
        ((t == 'KXNFLTOTAL') & (ln >= 52))
    )


KALSHI3_NEW_ATOMS = {
    'k_line_parse_ok': lambda d: d['k_line'].notna(),
    'k_line_low': _k_low_line,
    'k_line_high': _k_high_line,
    'k_line_le_series_q25': lambda d: d['k_line'] <= d['k_line_q25'],
    'k_line_ge_series_q75': lambda d: d['k_line'] >= d['k_line_q75'],
    'rec_line<=20': lambda d: (d['ticker'] == 'KXNFLREC') & (d['k_line'] <= 4),
    'recyds_line<=20': lambda d: (d['ticker'] == 'KXNFLRECYDS') & (d['k_line'] <= 20),
    'recyds_line<=30': lambda d: (d['ticker'] == 'KXNFLRECYDS') & (d['k_line'] <= 30),
    'rshyds_line<=40': lambda d: (d['ticker'] == 'KXNFLRSHYDS') & (d['k_line'] <= 40),
    'passyds_line<=225': lambda d: (d['ticker'] == 'KXNFLPASSYDS') & (d['k_line'] <= 225),
    'passyds_line<=250': lambda d: (d['ticker'] == 'KXNFLPASSYDS') & (d['k_line'] <= 250),
    'total_line<=45': lambda d: (d['ticker'] == 'KXNFLTOTAL') & (d['k_line'] <= 45),
    'total_line>=52': lambda d: (d['ticker'] == 'KXNFLTOTAL') & (d['k_line'] >= 52),
    'mid_minus_ask>=0.005': lambda d: d['mid_minus_ask'] >= 0.005,
    'mid_minus_ask>=0.01': lambda d: d['mid_minus_ask'] >= 0.01,
    'mid_minus_ask<=0': lambda d: d['mid_minus_ask'] <= 0,
    'mid>=0.92': lambda d: d['mid'] >= 0.92,
    'mid>=0.94': lambda d: d['mid'] >= 0.94,
    'ask>=0.93': lambda d: d['ask'] >= 0.93,
    'qmin<=2': lambda d: d['quote_minutes_before_start'] <= 2,
    'qmin<=15': lambda d: d['quote_minutes_before_start'] <= 15,
    'qmin>=60': lambda d: d['quote_minutes_before_start'] >= 60,
    'date>=2026-12-15': lambda d: d['date'] >= '2026-12-15',
    'date<=2026-11-30': lambda d: d['date'] <= '2026-11-30',
    'dow_weekend': lambda d: d['dow_weekend'],
    'dow_sunday': lambda d: d['dow_sunday'],
    'game_n_legs_band[5,10)': lambda d: (d['game_n_legs'] >= 5) & (d['game_n_legs'] < 10),
    'game_n_legs>=30': lambda d: d['game_n_legs'] >= 30,
    'game_n_legs<=10': lambda d: d['game_n_legs'] <= 10,
    'player_n_legs>=20': lambda d: d['player_n_legs'] >= 20,
    'player_n_legs<=3': lambda d: d['player_n_legs'] <= 3,
    'player_n_legs==1': lambda d: d['player_n_legs'] == 1,
    'player_prior_n>=3': lambda d: d['player_prior_n'] >= 3,
    'player_prior_n>=5': lambda d: d['player_prior_n'] >= 5,
    'player_prior_n>=10': lambda d: d['player_prior_n'] >= 10,
    'player_prior_hit>=0.85': lambda d: d['player_prior_hit'] >= 0.85,
    'player_prior_hit>=0.90': lambda d: d['player_prior_hit'] >= 0.90,
    'player_prior_hit>=ask': lambda d: d['player_prior_hit'] >= d['ask'],
    'player_last5_hit>=0.80': lambda d: d['player_last5_hit'] >= 0.80,
    'player_prev_hit==1': lambda d: d['player_prev_hit'] == 1,
    'ticker_prior_n>=20': lambda d: d['ticker_prior_n'] >= 20,
    'ticker_prior_hit>=0.90': lambda d: d['ticker_prior_hit'] >= 0.90,
    'ticker_prior_hit>=ask': lambda d: d['ticker_prior_hit'] >= d['ask'],
    'player_ticker_prior_n>=5': lambda d: d['player_ticker_prior_n'] >= 5,
    'player_ticker_prior_hit>=0.90': lambda d: d['player_ticker_prior_hit'] >= 0.90,
    'team_prior_n>=10': lambda d: d['team_prior_n'] >= 10,
    'team_prior_hit>=ask': lambda d: d['team_prior_hit'] >= d['ask'],
    'player_both_sides_game': lambda d: d['player_both_sides_game'],
    'spread>=0.06': lambda d: d['spread'] >= 0.06,
    'spread<=0.02': lambda d: d['spread'] <= 0.02,
    'bid_ask_ratio>=0.96': lambda d: d['bid_ask_ratio'] >= 0.96,
    'bid_ask_ratio<=0.90': lambda d: d['bid_ask_ratio'] <= 0.90,
}

KALSHI3_ATOMS = {**A2.KALSHI_ATOMS, **KALSHI3_NEW_ATOMS}

KALSHI3_CORE = [
    'ask_band[0.85,0.88)', 'ask_band[0.88,0.90)', 'ask_band[0.90,0.92)',
    'ask_band[0.92,0.94)', 'ask_band[0.94,0.95]', 'ask>=0.88', 'ask>=0.90',
    'ask>=0.92', 'ask>=0.94', 'ask>=0.95',
    'leg_type=player_no', 'leg_type=player_yes', 'leg_type=game_team', 'leg_type=game_total',
    'stat_family=Receiving', 'stat_family=Rushing', 'stat_family=Passing',
    'stat_family=Spread', 'stat_family=Total', 'stat_family=ML',
    'side=no', 'side=yes', 'quote_min<=10', 'quote_min<=30', 'quote_min>60',
    'qmin<=5', 'qmin_10_20', 'qmin_20_30', 'qmin_30_60', 'qmin_60_120',
    'spread<=0.01', 'spread>=0.02', 'spread>=0.03', 'spread>=0.04',
    'ticker=KXNFLRECYDS', 'ticker=KXNFLREC', 'ticker=KXNFLRSHYDS',
    'ticker=KXNFLPASSYDS', 'ticker=KXNFLSPREAD', 'ticker=KXNFLTOTAL',
    'game_n_legs>=10', 'game_n_legs>=20', 'player_n_legs>=5', 'player_n_legs>=10',
]
KALSHI3_CORE_SMALL = [
    'ask>=0.90', 'ask>=0.92', 'leg_type=player_no', 'leg_type=player_yes',
    'side=no', 'side=yes', 'quote_min<=30', 'qmin>=25',
    'ticker=KXNFLRECYDS', 'ticker=KXNFLREC', 'ticker=KXNFLPASSYDS',
]


# ---------------------------------------------------------------------------
# 3) FS_PARLAY_LEGS NFL: R3 features + atoms (real-vig supporting only)
# ---------------------------------------------------------------------------
def prepare_fs3(d):
    x = d.copy()
    x['ask_minus_fair'] = x['ask'] - x['fair']
    x['line_vs_med'] = x['line'] - x.groupby('market')['line'].transform('median')
    # causal player history across seasons / earlier dates
    x['_player_nz'] = x['player_key'].fillna('').astype(str)
    x['_player_market_nz'] = x['_player_nz'] + '|' + x['market'].astype(str)
    hi = (x['ask'] >= 0.80).to_numpy()
    _add_causal_block(x, 'date', 'hit', x['_player_nz'].to_numpy(), 'player')
    _add_causal_block(x, 'date', 'hit', x['_player_market_nz'].to_numpy(), 'player_market')
    _add_causal_block(x, 'date', 'hit', x['_player_nz'].to_numpy(), 'player_hi', extra_mask=hi)
    return x


def _fs_low_line(d):
    m = d['market'].astype(str)
    ln = d['line']
    return (
        ((m == 'player_reception_yds') & (ln <= 25.5)) |
        ((m == 'player_receptions') & (ln <= 3.5)) |
        ((m == 'player_rush_yds') & (ln <= 30.5))
    )


def _fs_high_line(d):
    m = d['market'].astype(str)
    ln = d['line']
    return (
        ((m == 'player_reception_yds') & (ln >= 50.5)) |
        ((m == 'player_receptions') & (ln >= 5.5)) |
        ((m == 'player_rush_yds') & (ln >= 60.5))
    )


FS3_NEW_ATOMS = {
    # fair / vig (book_contract fair is real-vig fair)
    'fair>=0.65': lambda d: d['fair'] >= 0.65,
    'fair>=0.70': lambda d: d['fair'] >= 0.70,
    'fair>=0.75': lambda d: d['fair'] >= 0.75,
    'fair>=0.80': lambda d: d['fair'] >= 0.80,
    'ask_minus_fair<=0.025': lambda d: d['ask_minus_fair'] <= 0.025,
    'ask_minus_fair<=0.03': lambda d: d['ask_minus_fair'] <= 0.03,
    'ask_minus_fair>=0.04': lambda d: d['ask_minus_fair'] >= 0.04,
    # alt distance / line levels
    'alt_dist==0': lambda d: d['alt_dist'] == 0,
    'alt_dist<=1': lambda d: d['alt_dist'] <= 1,
    'alt_dist>=2': lambda d: d['alt_dist'] >= 2,
    'alt_dist>=4': lambda d: d['alt_dist'] >= 4,
    'fs_line_low': _fs_low_line,
    'fs_line_high': _fs_high_line,
    'line_vs_med<=-2': lambda d: d['line_vs_med'] <= -2,
    'line_vs_med>=2': lambda d: d['line_vs_med'] >= 2,
    'f_alt_line<=10': lambda d: d['f_alt_line'] <= 10,
    'f_alt_line<=35': lambda d: d['f_alt_line'] <= 35,
    'f_alt_line>=100': lambda d: d['f_alt_line'] >= 100,
    # rest / weather / lines / usage extended
    'f_rest<=6': lambda d: d['f_rest'] <= 6,
    'f_rest>=8': lambda d: d['f_rest'] >= 8,
    'f_rest_band[5,9)': lambda d: (d['f_rest'] >= 5) & (d['f_rest'] < 9),
    'f_wind<=2': lambda d: d['f_wind'] <= 2,
    'f_temp_band[33,55]': lambda d: (d['f_temp'] >= 33) & (d['f_temp'] <= 55),
    'f_abs_spread>=14': lambda d: d['f_abs_spread'] >= 14,
    'f_abs_spread<=1': lambda d: d['f_abs_spread'] <= 1,
    'f_total>=52': lambda d: d['f_total'] >= 52,
    'f_total<=35': lambda d: d['f_total'] <= 35,
    'f_implied>=26': lambda d: d['f_implied'] >= 26,
    'f_implied<=14': lambda d: d['f_implied'] <= 14,
    'f_line_vs_modal<=-1': lambda d: d['f_line_vs_modal'] <= -1,
    'f_line_vs_modal<=-2': lambda d: d['f_line_vs_modal'] <= -2,
    'f_line_vs_modal>=1': lambda d: d['f_line_vs_modal'] >= 1,
    'f_line_vs_modal>=2': lambda d: d['f_line_vs_modal'] >= 2,
    'f_snap>=0.50': lambda d: d['f_snap'] >= 0.50,
    'f_route>=0.20': lambda d: d['f_route'] >= 0.20,
    'f_target_share>=0.10': lambda d: d['f_target_share'] >= 0.10,
    'f_ewm5_usage>=4': lambda d: d['f_ewm5_usage'] >= 4,
    'f_ewm5_usage>=25': lambda d: d['f_ewm5_usage'] >= 25,
    'f_ewm5_stat>=15': lambda d: d['f_ewm5_stat'] >= 15,
    'f_ewm5_stat>=100': lambda d: d['f_ewm5_stat'] >= 100,
    'f_is_qb==0': lambda d: d['f_is_qb'] == 0,
    'f_is_skill': lambda d: (d['f_is_rb'] == 1) | (d['f_is_wr'] == 1) | (d['f_is_te'] == 1),
    # causal player history (strictly earlier dates)
    'fs_player_prior_n>=5': lambda d: d['player_prior_n'] >= 5,
    'fs_player_prior_n>=10': lambda d: d['player_prior_n'] >= 10,
    'fs_player_prior_n>=20': lambda d: d['player_prior_n'] >= 20,
    'fs_player_prior_hit>=0.55': lambda d: d['player_prior_hit'] >= 0.55,
    'fs_player_prior_hit>=0.60': lambda d: d['player_prior_hit'] >= 0.60,
    'fs_player_last5_hit>=0.60': lambda d: d['player_last5_hit'] >= 0.60,
    'fs_player_prev_hit==1': lambda d: d['player_prev_hit'] == 1,
    'fs_player_market_prior_n>=5': lambda d: d['player_market_prior_n'] >= 5,
    'fs_player_market_prior_hit>=0.55': lambda d: d['player_market_prior_hit'] >= 0.55,
    'fs_player_hi_prior_n>=5': lambda d: d['player_hi_prior_n'] >= 5,
    'fs_player_hi_prior_hit>=0.70': lambda d: d['player_hi_prior_hit'] >= 0.70,
    'fs_player_hi_prior_hit>=0.80': lambda d: d['player_hi_prior_hit'] >= 0.80,
}

FS3_ATOMS = {**A2.FS_ATOMS, **FS3_NEW_ATOMS}

FS3_CORE = A2.FS_BASE_NAMES + [
    'ask_band[0.80,0.85)', 'ask_band[0.85,0.90)', 'ask>=0.95',
    'f_is_qb==1', 'f_is_rb==1', 'f_is_wr==1', 'f_is_te==1',
    'f_snap>=0.80', 'f_route>=0.45', 'f_target_share>=0.22',
    'f_wopr>=0.50', 'f_ewm5_usage>=10', 'f_rest>=10',
    'f_wind>=10', 'f_temp<=32', 'f_abs_spread>=7', 'f_abs_spread<=3',
    'f_total>=45', 'f_total<=42', 'f_implied>=24', 'f_implied<=18',
]
FS3_CORE_SMALL = [
    'ask>=0.80', 'ask>=0.85', 'ask>=0.90', 'side=NO', 'side=YES',
    'market=player_reception_yds', 'market=player_rush_yds',
    'market=player_receptions', 'f_is_wr==1', 'f_is_rb==1', 'f_snap>=0.80',
]


# ---------------------------------------------------------------------------
# 4) LIVE STATES NFL: R3 dynamic atoms
# ---------------------------------------------------------------------------
LIVE3_DYNAMIC_ATOMS = {
    **A2.LIVE_DYNAMIC_ATOMS,
    'lead_streak>=180': lambda d: d['lead_streak_sec'] >= 180,
    'lead_streak>=1500': lambda d: d['lead_streak_sec'] >= 1500,
    'lead_changes<=3': lambda d: d['lead_changed_count'] <= 3,
    'trailed_>=5': lambda d: d['trailed_by_max_current'] >= 5,
    'q4_min_lead>=5': lambda d: d['q4_min_lead_current'] >= 5,
    'q4_lead_at_start>=5': lambda d: d['q4_lead_at_start_abs'] >= 5,
    'max_lead>=1.5x_current': lambda d: d['max_lead_current'] >= 1.5 * d['abs_margin'],
}


def apply_live_rule3(df, spec):
    scope = spec['scope']
    m = pd.Series(True, index=df.index)
    if scope == 'Q1':
        m &= df['period'] == 1
        col = 'period_clock'
    elif scope == 'Q2':
        m &= df['period'] == 2
        col = 'period_clock'
    elif scope == 'Q3':
        m &= df['period'] == 3
        col = 'period_clock'
    elif scope == 'Q4':
        m &= df['period'] == 4
        col = 'period_clock'
    elif scope == 'Q4_OT':
        m &= df['period'] >= 4
        col = 'period_clock'
    elif scope == 'H1':
        m &= df['period'] <= 2
        col = 'rem_half'
    elif scope == 'H2':
        m &= df['period'] >= 3
        col = 'reg_clock'
    else:
        raise KeyError(scope)
    m &= df['abs_margin'] >= spec['margin_min']
    if spec.get('sec_max') is not None:
        m &= df[col] <= spec['sec_max']
    m &= LIVE3_DYNAMIC_ATOMS[spec['dyn_atom']](df).fillna(False)
    return m


def resolve_rule(df, rule, atoms):
    return A2.resolve_rule(df, rule, atoms)
