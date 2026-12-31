"""Shared rules/helpers for GB200-014 refill pass 6 (r6) - NHL sub-markets.

Read-only inputs:
  - research/gb200_zero_miss/inputs/real_distinct_legs.parquet (NHL, price .80-.95)
  - research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz (NHL, ask .85-.95)
  - research/gb200_zero_miss/inputs/fs_parlay_legs.parquet (NHL, ask .80-.95, book_contract)
  - research/gb200_zero_miss/inputs/real_legs_preholdout.jsonl (NHL ticker -> p_source/floor/event_id)
  - research/gb200_zero_miss/inputs/live_states_preholdout.jsonl (NHL live snapshots, Dec 9-27)
Outputs land in this directory (discovery_results.json, holdout_results.json,
multiple_testing_ledger_r6.jsonl, frozen_rules.json).

Freeze discipline: load_disc() drops holdout rows (is_holdout==1) before any
statistic is computed. The holdout script loads holdout rows separately and
scores the frozen rules exactly once.
"""
import json
import math
import os
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

BASE = Path("/workspace/master-betting/research/freebuff_runs/gb200_014_r6_work")
SRC = "/workspace/master-betting/research/gb200_zero_miss/inputs/real_distinct_legs.parquet"
KALSHI = "/workspace/master-betting/research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz"
FS = "/workspace/master-betting/research/gb200_zero_miss/inputs/fs_parlay_legs.parquet"
REAL_JSONL = "/workspace/master-betting/research/gb200_zero_miss/inputs/real_legs_preholdout.jsonl"
STATES = "/workspace/master-betting/research/gb200_zero_miss/inputs/live_states_preholdout.jsonl"
PRIOR_LEDGER = "/workspace/master-betting/research/freebuff_runs/gb200_014_work/variant_ledger.csv"
PRIOR_R1 = "/workspace/master-betting/research/freebuff_runs/gb200_014_r1_work/results.json"
PRIOR_R2 = "/workspace/master-betting/research/freebuff_runs/gb200_014_r2_work/discovery_results.json"
PRIOR_R3 = "/workspace/master-betting/research/freebuff_runs/gb200_014_r3_work/discovery_results.json"
PRIOR_R4 = "/workspace/master-betting/research/freebuff_runs/gb200_014_r4_work/discovery_results.json"
PRIOR_R5 = "/workspace/master-betting/research/freebuff_runs/gb200_014_r5_work/discovery_results.json"
SCAN_NHL = "/workspace/master-betting/research/gb200_zero_miss/outputs/leg_filter_scan_nhl.csv"
FOLD_CUTS_REAL = ["2026-11-21", "2026-12-08"]
FOLD_CUTS_KALSHI = ["2026-11-14", "2026-12-03"]
FOLD_CUTS_FS = ["2023-12-27", "2024-02-24"]


def _prepare_real(df):
    st = pd.to_datetime(df['start'], utc=True, format='mixed')
    st_et = st.dt.tz_convert('America/New_York')
    pl = pd.to_datetime(df['placed'], utc=True, format='mixed')
    pl_et = pl.dt.tz_convert('America/New_York')
    df = df.copy()
    df['start_et_hour'] = st_et.dt.hour
    df['start_et_dow'] = st_et.dt.dayofweek
    df['placed_et_hour'] = pl_et.dt.hour
    lvl = df.groupby('game_key')['market_ticker'].transform('size')
    df['leglvl'] = lvl
    return df


_REAL_COLS = ['sport', 'mtype', 'mtype2', 'side', 'price', 'model_p', 'cal_p', 'game_key',
              'placed_date', 'start', 'placed', 'market_ticker', 'hit', 'is_holdout',
              'n_tickets', 'rest_days', 'b2b', 'opp_b2b', 'game_margin', 'lead_h', 'live',
              'series', 'home_away', 'abs_spread']


def _load_real_base():
    df = pd.read_parquet(SRC, columns=_REAL_COLS)
    df = df[(df.sport == 'nhl') & (df.price >= 0.80) & (df.price <= 0.95)].copy()
    return df


def _jsonl_nhl_index():
    """Dedup ticker -> (p_source, floor_rule, event_id) for NHL rows (read-only)."""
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


def _load_live_states():
    rows = []
    with open(STATES) as fh:
        for line in fh:
            d = json.loads(line)
            if d.get('league') != 'nhl':
                continue
            rows.append((d.get('event_id'), d.get('fetched_at'), d.get('period'),
                         d.get('margin_home'), d.get('is_final'),
                         d.get('home_abbr'), d.get('away_abbr'), d.get('date')))
    L = pd.DataFrame(rows, columns=['event_id', 'fetched_at', 'period', 'margin_home',
                                    'is_final', 'home', 'away', 'date'])
    L['ts'] = pd.to_datetime(L['fetched_at'], utc=True)
    return L


_MONTHS = {'JAN': 1, 'FEB': 2, 'MAR': 3, 'APR': 4, 'MAY': 5, 'JUN': 6,
           'JUL': 7, 'AUG': 8, 'SEP': 9, 'OCT': 10, 'NOV': 11, 'DEC': 12}


def _parse_game_key(gk, abbrs):
    """'26DEC16NYICOL' -> ('2026-12-16', {'NYI','COL'}) using the known NHL abbr set."""
    gk = str(gk)
    if len(gk) < 9:
        return None
    yy, mon, dd = gk[:2], gk[2:5], gk[5:7]
    if mon not in _MONTHS:
        return None
    date = f"20{yy}-{_MONTHS[mon]:02d}-{int(dd):02d}"
    rest = gk[7:]
    for i in range(1, len(rest)):
        a, b = rest[:i], rest[i:]
        if a in abbrs and b in abbrs:
            return date, {a, b}
    return None


def _attach_live_state(df, states):
    """For live legs, match game_key to states by ET date + team pair, then take the
    last snapshot at/before placed (else nearest within 10 min)."""
    abbrs = set(states['home'].dropna()) | set(states['away'].dropna())
    per, mar = [], []
    for _, row in df.iterrows():
        if not (row.get('live') == True) or pd.isna(row.get('game_key')):
            per.append(np.nan)
            mar.append(np.nan)
            continue
        parsed = _parse_game_key(row['game_key'], abbrs)
        if parsed is None:
            per.append(np.nan)
            mar.append(np.nan)
            continue
        gdate, teams = parsed
        cand = states[(states['date'] == gdate) & (states['is_final'] == False) &
                      (states['home'].isin(teams)) & (states['away'].isin(teams))]
        if len(cand) == 0:
            per.append(np.nan)
            mar.append(np.nan)
            continue
        pt = pd.to_datetime(row['placed'], utc=True, format='mixed')
        before = cand[cand.ts <= pt]
        if len(before) > 0:
            i = before.ts.idxmax()
        else:
            diff = (cand.ts - pt).abs()
            if diff.min() <= pd.Timedelta('10min'):
                i = diff.idxmin()
            else:
                per.append(np.nan)
                mar.append(np.nan)
                continue
        per.append(float(cand.loc[i, 'period']))
        mar.append(abs(float(cand.loc[i, 'margin_home'])))
    df = df.copy()
    df['state_period'] = per
    df['state_abs_margin'] = mar
    return df


def load_disc():
    df = _load_real_base()
    disc = df[df.is_holdout == 0].copy()
    assert (disc['placed_date'].astype(str) < '2026-12-28').all(), "discovery leak!"
    idx = _jsonl_nhl_index()
    disc = _attach_pipeline(disc, idx)
    disc = _prepare_real(disc)
    states = _load_live_states()
    disc = _attach_live_state(disc, states)
    return disc


def load_hold():
    df = _load_real_base()
    hold = df[df.is_holdout == 1].copy()
    assert (hold['placed_date'].astype(str) >= '2026-12-28').all(), "holdout cut violated!"
    idx = _jsonl_nhl_index()
    hold = _attach_pipeline(hold, idx)
    hold = _prepare_real(hold)
    # live-state / pipeline sources end before the holdout; attach anyway (all-null expected)
    states = _load_live_states()
    hold = _attach_live_state(hold, states)
    return hold


def load_kalshi():
    k = pd.read_csv(KALSHI)
    k = k[(k.sport == 'NHL') & (k.ask >= 0.85) & (k.ask <= 0.95)].copy()
    w = (k['ask'] - k['bid']).round(3)
    k['width_c'] = w
    k['timing_fine'] = np.where(k['quote_minutes_before_start'] <= 30, '<=30m',
                                np.where(k['quote_minutes_before_start'] <= 120, '30-120m',
                                         np.where(k['quote_minutes_before_start'] <= 360,
                                                  '120-360m', '>=360m')))
    return k


def load_fs():
    f = pd.read_parquet(FS, columns=['sport', 'season', 'date', 'gid', 'market', 'side',
                                     'ask', 'fair', 'hit', 'price_source', 'line',
                                     'alt_dist', 'f_rest', 'f_b2b', 'f_opp_b2b', 'f_close_ml'])
    f = f[(f.sport == 'NHL') & (f.ask >= 0.80) & (f.ask <= 0.95)].copy()
    assert (f.price_source == 'book_contract').all(), "unexpected fs price_source"
    return f


# ---------------- new variant definitions (r6) ----------------
# Untapped dimensions vs the 506 prior rule strings + 436 sweep cells:
#   real  - model_p 95+ level (sweep model_b caps at 90-95), dual-source model/cal
#           agreement, exact price cents (0.85/0.90/0.94), early line (8h+) x price<0.90,
#           early x prop_pts, spread/prop_ast x rest (total legs have zero rest coverage),
#           side=yes high-price, pipeline tags from real_legs_preholdout (p_source,
#           floor_rule), live game-state at placement (margin/period) via event_id join.
#   kalshi - fine early-quote (>=360m) x stat_family/side/ask, exact ask cents 0.90/0.95.
#   fs     - rest x market, market x ask band, alt_dist, shots market (book_contract only).


def _real_variants():
    def v(id, rule, pred):
        return (id, rule, pred, 'real')

    return [
        v('R01', 'model_p>=0.95',
          lambda d: d['model_p'].notna() & (d['model_p'] >= 0.95)),
        v('R02', 'model_p>=0.93 & cal_p>=0.93 (both present)',
          lambda d: d['model_p'].notna() & d['cal_p'].notna() &
                    (d['model_p'] >= 0.93) & (d['cal_p'] >= 0.93)),
        v('R03', 'abs(model_p-cal_p)<0.03 (both present)',
          lambda d: d['model_p'].notna() & d['cal_p'].notna() &
                    ((d['model_p'] - d['cal_p']).abs() < 0.03)),
        v('R04', 'price==0.85', lambda d: d['price'] == 0.85),
        v('R05', 'price==0.90', lambda d: d['price'] == 0.90),
        v('R06', 'price==0.94', lambda d: d['price'] == 0.94),
        v('R07', 'lead_b=8h+ & price<0.90',
          lambda d: (d['lead_h'] >= 8) & (d['price'] < 0.90)),
        v('R08', 'lead_b=8h+ & mtype=prop_pts',
          lambda d: (d['lead_h'] >= 8) & (d['mtype'] == 'prop_pts')),
        v('R09', 'mtype=spread & rest_b=b2b',
          lambda d: (d['mtype'] == 'spread') & (d['rest_days'] <= 1)),
        v('R10', 'mtype=prop_ast & rest_b=3d+',
          lambda d: (d['mtype'] == 'prop_ast') & (d['rest_days'] >= 3)),
        v('R11', 'side=yes & price>=0.90',
          lambda d: (d['side'] == 'yes') & (d['price'] >= 0.90)),
        v('R12', 'floor_rule=p_adj_ge_floor',
          lambda d: d['floor_rule'] == 'p_adj_ge_floor'),
        v('R13', 'p_source=market_fallback',
          lambda d: d['p_source'] == 'market_fallback'),
        v('R14', 'p_source=blend50(model,book_nb)',
          lambda d: d['p_source'] == 'blend50(model,book_nb)'),
        v('R15', 'live & |margin_at_place|==0 (states join)',
          lambda d: (d['live'] == True) & d['state_abs_margin'].notna() &
                    (d['state_abs_margin'] == 0)),
        v('R16', 'live & period_at_place==3 (states join)',
          lambda d: (d['live'] == True) & d['state_period'].notna() &
                    (d['state_period'] >= 3)),
    ]


def _kalshi_variants():
    def v(id, rule, pred):
        return (id, rule, pred, 'kalshi')

    return [
        v('K01', 'stat_family=Total & quote>=360m',
          lambda d: (d['stat_family'] == 'Total') & (d['quote_minutes_before_start'] >= 360)),
        v('K02', 'stat_family=Spread & quote>=360m',
          lambda d: (d['stat_family'] == 'Spread') & (d['quote_minutes_before_start'] >= 360)),
        v('K03', 'quote>=360m & side=no',
          lambda d: (d['quote_minutes_before_start'] >= 360) & (d['side'] == 'no')),
        v('K04', 'quote>=360m & ask>=0.92',
          lambda d: (d['quote_minutes_before_start'] >= 360) & (d['ask'] >= 0.92)),
        v('K05', 'ask==0.95', lambda d: d['ask'] == 0.95),
        v('K06', 'ask==0.90', lambda d: d['ask'] == 0.90),
    ]


def _fs_variants():
    def v(id, rule, pred):
        return (id, rule, pred, 'fs')

    return [
        v('F01', 'rest_b=3d+ & market_s=points',
          lambda d: (d['f_rest'] >= 3) & (d['market'] == 'player_points')),
        v('F02', 'market_s=points & ask_b=0.86-0.92',
          lambda d: (d['market'] == 'player_points') & (d['ask'] >= 0.86) & (d['ask'] < 0.92)),
        v('F03', 'alt_dist_b=0.5+',
          lambda d: d['alt_dist'] >= 0.5),
        v('F04', 'market_s=shots',
          lambda d: d['market'] == 'player_shots_on_goal'),
    ]


VARIANTS = _real_variants() + _kalshi_variants() + _fs_variants()


# ---------------- scoring helpers (cluster-robust by game) ----------------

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
    p = float(2 * norm.sf(abs(z)))
    return round(z, 3), round(p, 4)


def cell_stats(sub, hit_col, price_col, g_col):
    n = len(sub)
    if n == 0:
        return {"n": 0, "hits": 0, "hit": None, "price": None, "edge": None,
                "z": None, "p": None, "games": 0, "dates": 0}
    hit = sub[hit_col].values.astype(float)
    price = sub[price_col].values.astype(float)
    z, p = cr_p(hit - price, sub[g_col].values)
    out = {"n": int(n), "hits": int(sub[hit_col].sum()),
           "hit": round(float(hit.mean()), 4),
           "price": round(float(price.mean()), 4),
           "edge": round(float((hit - price).mean()), 4),
           "z": z, "p": p, "games": int(sub[g_col].nunique())}
    if 'placed_date' in sub.columns:
        out["dates"] = int(sub['placed_date'].nunique())
    elif 'date' in sub.columns:
        out["dates"] = int(sub['date'].nunique())
    else:
        out["dates"] = 0
    return out


def folds_of(sub, date_col, cuts, hit_col, price_col, g_col, min_n=8, min_games=3):
    if len(sub) == 0:
        return {"folds": [{"n": 0, "games": 0, "edge": None}] * 3,
                "valid": 0, "same_sign": 0, "stable": False}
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
            rows.append({"n": int(len(sg)), "games": int(sg['g'].nunique()), "edge": None})
            continue
        e = float(sg['x'].mean())
        rows.append({"n": int(len(sg)), "games": int(sg['g'].nunique()), "edge": round(e, 4)})
        signs.append(1 if e > 0 else (-1 if e < 0 else 0))
    stable = len(signs) >= 2 and len(set(signs)) == 1 and signs[0] != 0
    return {"folds": rows, "valid": len(signs),
            "same_sign": int(sum(1 for s in signs if s and s == signs[0])) if signs else 0,
            "stable": bool(stable)}


def bh_flags(pvals, q=0.10):
    idx = [i for i, p in enumerate(pvals) if p is not None]
    m = len(idx)
    flags = [False] * len(pvals)
    for rank, i in enumerate(sorted(idx, key=lambda i: pvals[i]), start=1):
        if pvals[i] <= (rank / m) * q:
            flags[i] = True
    return flags, m


# ---------------- prior ledger / novelty ----------------

def collect_prior_p_and_rules():
    ps, rules = [], set()
    if os.path.exists(PRIOR_LEDGER):
        led = pd.read_csv(PRIOR_LEDGER, usecols=['p_two_sided', 'rule'])
        ps += led['p_two_sided'].dropna().astype(float).tolist()
        rules |= set(led['rule'].astype(str))
    if os.path.exists(PRIOR_R1):
        d = json.load(open(PRIOR_R1))
        for v in d.get('new_variants', []):
            p = v['discovery'].get('p')
            if p is not None:
                ps.append(float(p))
            rules.add(v['rule'])
    for path in (PRIOR_R2, PRIOR_R3, PRIOR_R4, PRIOR_R5):
        if os.path.exists(path):
            d = json.load(open(path))
            for v in d.get('variants', []):
                p = v['discovery'].get('p')
                if p is not None:
                    ps.append(float(p))
                rules.add(v['rule'])
    # sweep cells (separate namespace, checked for dimension collisions)
    if os.path.exists(SCAN_NHL):
        scan = pd.read_csv(SCAN_NHL, usecols=['cell'])
        rules |= set(scan['cell'].astype(str))
    return ps, rules
