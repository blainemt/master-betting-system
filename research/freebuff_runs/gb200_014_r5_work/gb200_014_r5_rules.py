"""Shared rules/helpers for GB200-014 refill pass 5 (r5) - NHL sub-markets.

Read-only inputs:
  - research/gb200_zero_miss/inputs/real_distinct_legs.parquet (NHL, price .80-.95)
  - research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz (NHL, ask .85-.95)
Outputs land in this directory (discovery_results.json, holdout_results.json,
multiple_testing_ledger_r5.jsonl, frozen_rules.json).

Freeze discipline: load_disc() drops holdout rows (is_holdout==1) before any
statistic is computed. The holdout script loads holdout rows separately and
scores the frozen rules exactly once.
"""
import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

BASE = Path("/workspace/master-betting/research/freebuff_runs/gb200_014_r5_work")
SRC = "/workspace/master-betting/research/gb200_zero_miss/inputs/real_distinct_legs.parquet"
KALSHI = "/workspace/master-betting/research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz"
PRIOR_LEDGER = "/workspace/master-betting/research/freebuff_runs/gb200_014_work/variant_ledger.csv"
PRIOR_R1 = "/workspace/master-betting/research/freebuff_runs/gb200_014_r1_work/results.json"
PRIOR_R2 = "/workspace/master-betting/research/freebuff_runs/gb200_014_r2_work/discovery_results.json"
PRIOR_R3 = "/workspace/master-betting/research/freebuff_runs/gb200_014_r3_work/discovery_results.json"
PRIOR_R4 = "/workspace/master-betting/research/freebuff_runs/gb200_014_r4_work/discovery_results.json"
FOLD_CUTS_REAL = ["2026-11-21", "2026-12-08"]
FOLD_CUTS_KALSHI = ["2026-11-14", "2026-12-03"]


def _prepare(df):
    st = pd.to_datetime(df['start'], utc=True, format='mixed')
    st_et = st.dt.tz_convert('America/New_York')
    pl = pd.to_datetime(df['placed'], utc=True, format='mixed')
    pl_et = pl.dt.tz_convert('America/New_York')
    df = df.copy()
    df['start_et_hour'] = st_et.dt.hour
    df['start_et_dow'] = st_et.dt.dayofweek
    df['placed_et_hour'] = pl_et.dt.hour
    return df


def load_disc():
    cols = ['sport', 'mtype', 'mtype2', 'side', 'price', 'model_p', 'cal_p', 'game_key',
            'placed_date', 'start', 'placed', 'market_ticker', 'hit', 'is_holdout',
            'n_tickets', 'rest_days', 'b2b', 'opp_b2b', 'game_margin', 'lead_h', 'live',
            'series', 'home_away', 'abs_spread']
    df = pd.read_parquet(SRC, columns=cols)
    df = df[(df.sport == 'nhl') & (df.price >= 0.80) & (df.price <= 0.95)].copy()
    disc = df[df.is_holdout == 0].copy()
    assert (disc['placed_date'].astype(str) < '2026-12-28').all(), "discovery leak!"
    return _prepare(disc)


def load_hold():
    cols = ['sport', 'mtype', 'mtype2', 'side', 'price', 'model_p', 'cal_p', 'game_key',
            'placed_date', 'start', 'placed', 'market_ticker', 'hit', 'is_holdout',
            'n_tickets', 'rest_days', 'b2b', 'opp_b2b', 'game_margin', 'lead_h', 'live',
            'series', 'home_away', 'abs_spread']
    df = pd.read_parquet(SRC, columns=cols)
    df = df[(df.sport == 'nhl') & (df.price >= 0.80) & (df.price <= 0.95)].copy()
    hold = df[df.is_holdout == 1].copy()
    assert (hold['placed_date'].astype(str) >= '2026-12-28').all(), "holdout cut violated!"
    return _prepare(hold)


def load_kalshi():
    k = pd.read_csv(KALSHI)
    k = k[(k.sport == 'NHL') & (k.ask >= 0.85) & (k.ask <= 0.95)].copy()
    w = (k['ask'] - k['bid']).round(3)
    k['width_c'] = w
    k['width_b'] = np.where(w <= 0.011, '1c',
                            np.where(w <= 0.021, '2c',
                                     np.where(w <= 0.031, '3c', '4c+')))
    q = k['quote_minutes_before_start']
    k['timing_b'] = np.where(q <= 30, '<=30m',
                             np.where(q <= 120, '30-120m', '>120m'))
    k['timing_fine'] = np.where(q <= 30, '<=30m',
                                np.where(q <= 120, '30-120m',
                                         np.where(q <= 360, '120-360m', '>=360m')))
    return k


def _nonprop(d):
    return d['mtype'].isin(['spread', 'total', 'team_total', 'moneyline'])


# ---------------- new variant definitions (r5) ----------------
# New dimensions not tested by the 472 distinct rule strings in prior passes:
# placement clock-hour in ET (early vs late line placement), raw single- vs
# multi-ticket low-liquidity, non-prop-only side / price / single-ticket
# splits, total live-off / low-price / early-lead / side+price cells, spread
# single-ticket/home/price cells, alt-spread home, late prop_pts line, prop
# ticket-count, prop_ast high-price, ET Friday, cal-gap sensitivity checks,
# non-prop rested, and Kalshi fine quote timing / game_total/spread-price cells.

def _real_variants():
    def v(id, rule, pred):
        return (id, rule, pred, 'real')

    out = [
        v('R01', 'placed_et_hour 12-13',
          lambda d: (d['placed_et_hour'] >= 12) & (d['placed_et_hour'] <= 13)),
        v('R02', 'placed_et_hour 14-16',
          lambda d: (d['placed_et_hour'] >= 14) & (d['placed_et_hour'] <= 16)),
        v('R03', 'placed_et_hour 17-19',
          lambda d: (d['placed_et_hour'] >= 17) & (d['placed_et_hour'] <= 19)),
        v('R04', 'placed_et_hour>=20',
          lambda d: d['placed_et_hour'] >= 20),
        v('R05', 'n_tickets==1',
          lambda d: d['n_tickets'] == 1),
        v('R06', 'n_tickets==1 & price<0.90',
          lambda d: (d['n_tickets'] == 1) & (d['price'] < 0.90)),
        v('R07', 'nonprop & side=no',
          lambda d: _nonprop(d) & (d['side'] == 'no')),
        v('R08', 'nonprop & side=yes',
          lambda d: _nonprop(d) & (d['side'] == 'yes')),
        v('R09', 'nonprop & n_tickets==1',
          lambda d: _nonprop(d) & (d['n_tickets'] == 1)),
        v('R10', 'nonprop & price>=0.90',
          lambda d: _nonprop(d) & (d['price'] >= 0.90)),
        v('R11', 'mtype=total & live==False',
          lambda d: (d['mtype'] == 'total') & (d['live'] == False)),
        v('R12', 'mtype=total & price<0.86',
          lambda d: (d['mtype'] == 'total') & (d['price'] < 0.86)),
        v('R13', 'mtype=total & lead_h>=4',
          lambda d: (d['mtype'] == 'total') & (d['lead_h'] >= 4)),
        v('R14', 'mtype=spread & n_tickets==1',
          lambda d: (d['mtype'] == 'spread') & (d['n_tickets'] == 1)),
        v('R15', 'mtype=spread & ha=home',
          lambda d: (d['mtype'] == 'spread') & (d['home_away'] == 'home')),
        v('R16', 'mtype=spread & price>=0.90',
          lambda d: (d['mtype'] == 'spread') & (d['price'] >= 0.90)),
        v('R17', 'mtype2=alt_spread & ha=home',
          lambda d: (d['mtype2'] == 'alt_spread') & (d['home_away'] == 'home')),
        v('R18', 'mtype=prop_pts & lead_h<0.5',
          lambda d: (d['mtype'] == 'prop_pts') & (d['lead_h'] < 0.5)),
        v('R19', 'mtype=prop_pts & n_tickets>=2',
          lambda d: (d['mtype'] == 'prop_pts') & (d['n_tickets'] >= 2)),
        v('R20', 'mtype=prop_ast & price>=0.92',
          lambda d: (d['mtype'] == 'prop_ast') & (d['price'] >= 0.92)),
        v('R21', 'start_et_dow==4 (Friday)',
          lambda d: d['start_et_dow'] == 4),
        v('R22', 'mtype=spread & ha=away & price>=0.90',
          lambda d: (d['mtype'] == 'spread') & (d['home_away'] == 'away') & (d['price'] >= 0.90)),
        v('R23', 'cal_p-price>=0.05 (cal present)',
          lambda d: d['cal_p'].notna() & ((d['cal_p'] - d['price']) >= 0.05)),
        v('R24', 'cal_p-price<=-0.03 (cal present)',
          lambda d: d['cal_p'].notna() & ((d['cal_p'] - d['price']) <= -0.03)),
        v('R25', 'nonprop & rest_days>=3',
          lambda d: _nonprop(d) & (d['rest_days'] >= 3)),
        v('R26', 'mtype=total & side=yes & price>=0.90',
          lambda d: (d['mtype'] == 'total') & (d['side'] == 'yes') & (d['price'] >= 0.90)),
    ]
    return out


def _kalshi_variants():
    def v(id, rule, pred):
        return (id, rule, pred, 'kalshi')

    return [
        v('K01', 'quote 120-360m',
          lambda d: d['timing_fine'] == '120-360m'),
        v('K02', 'quote >=360m',
          lambda d: d['timing_fine'] == '>=360m'),
        v('K03', 'stat_family=Total & side=no & ask>=0.90',
          lambda d: (d['stat_family'] == 'Total') & (d['side'] == 'no') & (d['ask'] >= 0.90)),
        v('K04', 'stat_family=Total & side=yes & ask>=0.90',
          lambda d: (d['stat_family'] == 'Total') & (d['side'] == 'yes') & (d['ask'] >= 0.90)),
        v('K05', 'leg_type=game_total & ask>=0.90 & timing_b=<=30m',
          lambda d: (d['leg_type'] == 'game_total') & (d['ask'] >= 0.90) & (d['timing_b'] == '<=30m')),
        v('K06', 'stat_family=Total & timing_b=<=30m & width_b>=2c',
          lambda d: (d['stat_family'] == 'Total') & (d['timing_b'] == '<=30m') & (d['width_c'] >= 0.02)),
        v('K07', 'ask>=0.90 & width_b>=2c & timing_b=30-120m',
          lambda d: (d['ask'] >= 0.90) & (d['width_c'] >= 0.02) & (d['timing_b'] == '30-120m')),
        v('K08', 'leg_type=game_team & ask>=0.90 & timing_b=<=30m',
          lambda d: (d['leg_type'] == 'game_team') & (d['ask'] >= 0.90) & (d['timing_b'] == '<=30m')),
    ]


VARIANTS = _real_variants() + _kalshi_variants()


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
    rows = []
    signs = []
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
    ps = []
    rules = set()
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
    for path in (PRIOR_R2, PRIOR_R3, PRIOR_R4):
        if os.path.exists(path):
            d = json.load(open(path))
            for v in d.get('variants', []):
                p = v['discovery'].get('p')
                if p is not None:
                    ps.append(float(p))
                rules.add(v['rule'])
    return ps, rules
