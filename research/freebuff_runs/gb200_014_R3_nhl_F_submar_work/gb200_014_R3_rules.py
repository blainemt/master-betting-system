"""Shared rules/helpers for GB200-014 R3 NHL sub-markets (read-only inputs).

Inputs:
  research/gb200_zero_miss/inputs/real_distinct_legs.parquet (NHL, price .80-.95)
  research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz (NHL, ask .85-.95)
  research/gb200_zero_miss/inputs/fs_parlay_legs.parquet (NHL, ask .80-.95, book_contract)
  research/gb200_zero_miss/inputs/real_legs_preholdout.jsonl (pipeline p_source/floor_rule)
  research/gb200_zero_miss/inputs/live_states_preholdout.jsonl (NHL state join, unused by new variants)

No database is opened. Outputs land in this work directory.
"""
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path('/workspace/master-betting')
BASE = ROOT / 'research/freebuff_runs/gb200_014_R3_nhl_F_submar_work'
R7 = ROOT / 'research/freebuff_runs/gb200_014_r7_work'
if str(R7) not in sys.path:
    sys.path.insert(0, str(R7))
import gb200_014_r7_rules as R7R  # read-only helper reuse

SRC = str(ROOT / 'research/gb200_zero_miss/inputs/real_distinct_legs.parquet')
KALSHI = str(ROOT / 'research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz')
FS = str(ROOT / 'research/gb200_zero_miss/inputs/fs_parlay_legs.parquet')
REAL_JSONL = str(ROOT / 'research/gb200_zero_miss/inputs/real_legs_preholdout.jsonl')
STATES = str(ROOT / 'research/gb200_zero_miss/inputs/live_states_preholdout.jsonl')

FOLD_CUTS_REAL = R7R.FOLD_CUTS_REAL
FOLD_CUTS_KALSHI = R7R.FOLD_CUTS_KALSHI
FOLD_CUTS_FS = R7R.FOLD_CUTS_FS

# exact / semantic-adjacent prior ledgers for novelty assertion
PRIOR_PATHS = [
    ROOT / 'research/freebuff_runs/gb200_014_work/variant_ledger.csv',
    ROOT / 'research/freebuff_runs/gb200_014_r1_work/results.json',
    ROOT / 'research/freebuff_runs/gb200_014_r2_work/discovery_results.json',
    ROOT / 'research/freebuff_runs/gb200_014_r3_work/discovery_results.json',
    ROOT / 'research/freebuff_runs/gb200_014_r4_work/discovery_results.json',
    ROOT / 'research/freebuff_runs/gb200_014_r5_work/discovery_results.json',
    ROOT / 'research/freebuff_runs/gb200_014_r6_work/discovery_results.json',
    ROOT / 'research/freebuff_runs/gb200_014_r7_work/discovery_results.json',
]
SCAN_NHL = ROOT / 'research/gb200_zero_miss/outputs/leg_filter_scan_nhl.csv'
LANE009_LEDGER = ROOT / 'research/freebuff_runs/gb200_009_refill3_nhl_band_situations_work/refill3_scan_ledger.csv'
LANE009_SUPPORT = ROOT / 'research/freebuff_runs/gb200_009_refill3_nhl_band_situations_work/supporting_scan_ledger.csv'


def _prepare_real(df):
    st = pd.to_datetime(df['start'], utc=True, format='mixed')
    st_et = st.dt.tz_convert('America/New_York')
    pl = pd.to_datetime(df['placed'], utc=True, format='mixed')
    pl_et = pl.dt.tz_convert('America/New_York')
    df = df.copy()
    df['start_et_hour'] = st_et.dt.hour
    df['start_et_dow'] = st_et.dt.dayofweek
    df['placed_et_hour'] = pl_et.dt.hour
    df['lead_h_calc'] = (st - pl).dt.total_seconds() / 3600.0
    lvl = df.groupby('game_key')['market_ticker'].transform('size')
    df['leglvl'] = lvl
    return df


_REAL_COLS = ['sport', 'mtype', 'mtype2', 'side', 'price', 'model_p', 'cal_p', 'game_key',
              'placed_date', 'start', 'placed', 'market_ticker', 'hit', 'is_holdout',
              'n_tickets', 'rest_days', 'b2b', 'opp_b2b', 'game_margin', 'lead_h', 'live',
              'series', 'home_away', 'abs_spread', 'tag']


def _jsonl_nhl_index():
    out = {}
    with open(REAL_JSONL) as fh:
        for line in fh:
            d = json.loads(line)
            if d.get('sport') != 'nhl':
                continue
            t = d.get('ticker')
            if t is None or t in out:
                continue
            out[t] = (d.get('p_source'), d.get('floor_rule'), d.get('event_id'))
    return out


def _attach_pipeline(df, idx):
    ps, fr, ev = [], [], []
    for t in df['market_ticker']:
        v = idx.get(t)
        ps.append(v[0] if v else None)
        fr.append(v[1] if v else None)
        ev.append(v[2] if v else None)
    df = df.copy()
    df['p_source'] = ps
    df['floor_rule'] = fr
    df['event_id'] = ev
    return df


def _load_real_base():
    df = pd.read_parquet(SRC, columns=_REAL_COLS)
    return df[(df.sport == 'nhl') & (df.price >= 0.80) & (df.price <= 0.95)].copy()


def load_disc():
    df = _load_real_base()
    disc = df[df.is_holdout == 0].copy()
    assert (disc['placed_date'].astype(str) < '2026-12-28').all(), 'discovery leak!'
    disc = _attach_pipeline(disc, _jsonl_nhl_index())
    return _prepare_real(disc)


def load_hold():
    df = _load_real_base()
    hold = df[df.is_holdout == 1].copy()
    assert (hold['placed_date'].astype(str) >= '2026-12-28').all(), 'holdout cut violated!'
    hold = _attach_pipeline(hold, _jsonl_nhl_index())
    return _prepare_real(hold)


def load_kalshi():
    k = pd.read_csv(KALSHI)
    k = k[(k.sport == 'NHL') & (k.ask >= 0.85) & (k.ask <= 0.95)].copy()
    k['width_c'] = (k['ask'] - k['bid']).round(3)
    k['timing_fine'] = np.where(k['quote_minutes_before_start'] <= 30, '<=30m',
                                np.where(k['quote_minutes_before_start'] <= 120, '30-120m',
                                         np.where(k['quote_minutes_before_start'] <= 360,
                                                  '120-360m', '>=360m')))
    return k


def load_fs():
    cols = ['sport', 'season', 'date', 'gid', 'market', 'side', 'ask', 'fair', 'hit',
            'price_source', 'line', 'alt_dist', 'f_rest', 'f_b2b', 'f_opp_b2b',
            'f_close_ml', 'f_close_tot', 'f_team_gf10', 'f_team_ga10', 'f_pp_share']
    f = pd.read_parquet(FS, columns=cols)
    f = f[(f.sport == 'NHL') & (f.ask >= 0.80) & (f.ask <= 0.95)].copy()
    assert (f.price_source == 'book_contract').all(), 'unexpected fs price_source'
    return f


def _tag_startswith(s, prefix):
    return s.astype('string').str.startswith(prefix).fillna(False).astype(bool)


def _real_variants():
    def v(vid, rule, pred):
        return (vid, rule, pred, 'real')

    def tag_in(d, vals):
        return d['tag'].astype('string').isin(vals).fillna(False).astype(bool)

    return [
        v('N01', 'tag present & side=no',
          lambda d: d['tag'].notna() & (d['side'] == 'no')),
        v('N02', 'tag present & price>=0.90',
          lambda d: d['tag'].notna() & (d['price'] >= 0.90)),
        v('N03', 'tag present & n_tickets>=4',
          lambda d: d['tag'].notna() & (d['n_tickets'] >= 4)),
        v('N04', 'tag starts D21_',
          lambda d: _tag_startswith(d['tag'], 'D21_')),
        v('N05', 'tag in GB250b/GB500/Bd',
          lambda d: tag_in(d, ['GB250b', 'GB500', 'Bd'])),
        v('N06', 'tag present & mtype=prop_pts',
          lambda d: d['tag'].notna() & (d['mtype'] == 'prop_pts')),
        v('N07', 'home_away=away & rest_days>=3',
          lambda d: (d['home_away'] == 'away') & (d['rest_days'] >= 3)),
        v('N08', 'home_away=away & b2b==True',
          lambda d: (d['home_away'] == 'away') & (d['b2b'] == True)),
        v('N09', 'home_away=home & b2b==True',
          lambda d: (d['home_away'] == 'home') & (d['b2b'] == True)),
        v('N10', 'home_away=away & n_tickets>=4',
          lambda d: (d['home_away'] == 'away') & (d['n_tickets'] >= 4)),
        v('N11', 'mtype2=alt_spread & side=no',
          lambda d: (d['mtype2'] == 'alt_spread') & (d['side'] == 'no')),
        v('N12', 'model_p>=0.90 & cal_p>=0.90 (both present)',
          lambda d: d['model_p'].notna() & d['cal_p'].notna() &
                    (d['model_p'] >= 0.90) & (d['cal_p'] >= 0.90)),
        v('N13', 'cal_p missing & model_p>=0.90',
          lambda d: d['cal_p'].isna() & (d['model_p'] >= 0.90)),
        v('N14', 'lead_h<0.5 & price>=0.90',
          lambda d: (d['lead_h_calc'] < 0.5) & (d['price'] >= 0.90)),
        v('N15', 'mtype=prop_goal & n_tickets>=2',
          lambda d: (d['mtype'] == 'prop_goal') & (d['n_tickets'] >= 2)),
    ]


def _kalshi_variants():
    def v(vid, rule, pred):
        return (vid, rule, pred, 'kalshi')
    return [
        v('K01', 'quote 120-240m',
          lambda d: (d['quote_minutes_before_start'] > 120) &
                    (d['quote_minutes_before_start'] <= 240)),
        v('K02', 'quote 240-360m',
          lambda d: (d['quote_minutes_before_start'] > 240) &
                    (d['quote_minutes_before_start'] <= 360)),
        v('K03', 'ask==0.91', lambda d: d['ask'] == 0.91),
        v('K04', 'ask==0.92', lambda d: d['ask'] == 0.92),
        v('K05', 'bid>=0.90', lambda d: d['bid'] >= 0.90),
        v('K06', 'leg_type=game_total & side=no & ask>=0.92',
          lambda d: (d['leg_type'] == 'game_total') & (d['side'] == 'no') & (d['ask'] >= 0.92)),
        v('K07', 'leg_type=game_total & side=no & quote 30-120m',
          lambda d: (d['leg_type'] == 'game_total') & (d['side'] == 'no') &
                    (d['quote_minutes_before_start'] > 30) &
                    (d['quote_minutes_before_start'] <= 120)),
    ]


def _fs_variants():
    def v(vid, rule, pred):
        return (vid, rule, pred, 'fs')
    return [
        v('F01', 'f_team_gf10>=3.5', lambda d: d['f_team_gf10'] >= 3.5),
        v('F02', 'f_team_ga10<=2.4', lambda d: d['f_team_ga10'] <= 2.4),
        v('F03', 'f_close_tot==6.5', lambda d: d['f_close_tot'] == 6.5),
        v('F04', 'f_close_tot==6.5 & f_close_ml>=0.60',
          lambda d: (d['f_close_tot'] == 6.5) & (d['f_close_ml'] >= 0.60)),
        v('F05', 'f_pp_share>=0.5 & f_close_ml>=0.60',
          lambda d: (d['f_pp_share'] >= 0.5) & (d['f_close_ml'] >= 0.60)),
    ]


VARIANTS = _real_variants() + _kalshi_variants() + _fs_variants()


def cr_p(x, g):
    x = np.asarray(x, dtype=float)
    g = np.asarray(g).astype(str)
    df = pd.DataFrame({'x': x, 'g': g})
    u = df.groupby('g')['x'].sum()
    denom = math.sqrt(float((u ** 2).sum()))
    T = float(df['x'].sum())
    if denom <= 0:
        return 0.0, 1.0
    z = T / denom
    return round(z, 3), round(float(2 * norm.sf(abs(z))), 4)


def cell_stats(sub, hit_col, price_col, g_col):
    n = len(sub)
    if n == 0:
        return {'n': 0, 'hits': 0, 'hit': None, 'price': None, 'edge': None,
                'z': None, 'p': None, 'games': 0, 'dates': 0}
    hit = sub[hit_col].values.astype(float)
    price = sub[price_col].values.astype(float)
    z, p = cr_p(hit - price, sub[g_col].values)
    out = {'n': int(n), 'hits': int(sub[hit_col].sum()),
           'hit': round(float(hit.mean()), 4),
           'price': round(float(price.mean()), 4),
           'edge': round(float((hit - price).mean()), 4),
           'z': z, 'p': p, 'games': int(sub[g_col].nunique())}
    if 'placed_date' in sub.columns:
        out['dates'] = int(sub['placed_date'].nunique())
    elif 'date' in sub.columns:
        out['dates'] = int(sub['date'].nunique())
    else:
        out['dates'] = 0
    return out


def folds_of(sub, date_col, cuts, hit_col, price_col, g_col, min_n=8, min_games=3):
    if len(sub) == 0:
        return {'folds': [{'n': 0, 'games': 0, 'edge': None}] * 3,
                'valid': 0, 'same_sign': 0, 'stable': False}
    x = sub[hit_col].values.astype(float) - sub[price_col].values.astype(float)
    d = pd.DataFrame({'x': x, 'd': sub[date_col].values.astype(str),
                      'g': sub[g_col].values.astype(str)})
    rows, signs = [], []
    for lo, hi in [(None, cuts[0]), (cuts[0], cuts[1]), (cuts[1], None)]:
        m = pd.Series(True, index=d.index)
        if lo is not None:
            m &= d['d'] > lo
        if hi is not None:
            m &= d['d'] <= hi
        sg = d[m]
        if len(sg) < min_n or sg['g'].nunique() < min_games:
            rows.append({'n': int(len(sg)), 'games': int(sg['g'].nunique()), 'edge': None})
            continue
        e = float(sg['x'].mean())
        rows.append({'n': int(len(sg)), 'games': int(sg['g'].nunique()), 'edge': round(e, 4)})
        signs.append(1 if e > 0 else (-1 if e < 0 else 0))
    stable = len(signs) >= 2 and len(set(signs)) == 1 and signs[0] != 0
    return {'folds': rows, 'valid': len(signs),
            'same_sign': int(sum(1 for s in signs if s and s == signs[0])) if signs else 0,
            'stable': bool(stable)}


def bh_flags(pvals, q=0.10):
    idx = [i for i, p in enumerate(pvals) if p is not None]
    m = len(idx)
    flags = [False] * len(pvals)
    for rank, i in enumerate(sorted(idx, key=lambda i: pvals[i]), start=1):
        if pvals[i] <= (rank / m) * q:
            flags[i] = True
    return flags, m


def collect_prior():
    ps, rules = [], set()
    # lane 014 ledger
    if PRIOR_PATHS[0].exists():
        led = pd.read_csv(PRIOR_PATHS[0], usecols=['p_two_sided', 'rule'])
        ps += led['p_two_sided'].dropna().astype(float).tolist()
        rules |= set(led['rule'].astype(str))
    # r1 results uses top-level new_variants
    r1 = PRIOR_PATHS[1]
    if r1.exists():
        d = json.load(open(r1))
        for v in d.get('new_variants', []):
            p = v.get('discovery', {}).get('p')
            if p is not None:
                ps.append(float(p))
            rules.add(v['rule'])
    for path in PRIOR_PATHS[2:]:
        if path.exists():
            d = json.load(open(path))
            for v in d.get('variants', []):
                p = v.get('discovery', {}).get('p')
                if p is not None:
                    ps.append(float(p))
                rules.add(v['rule'])
    if SCAN_NHL.exists():
        scan = pd.read_csv(SCAN_NHL, usecols=['cell'])
        rules |= set(scan['cell'].astype(str))
    # extra exact-string novelty checks against the adjacent NHL band lane
    other_exact = set()
    for path in (LANE009_LEDGER, LANE009_SUPPORT):
        if path.exists():
            col = pd.read_csv(path, usecols=['rule'])
            other_exact |= set(col['rule'].astype(str))
    return ps, rules, other_exact
