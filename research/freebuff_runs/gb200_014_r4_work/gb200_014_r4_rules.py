"""Shared rules/helpers for GB200-014 refill pass 4 (r4) - NHL sub-markets.

Read-only inputs:
  - research/gb200_zero_miss/inputs/real_distinct_legs.parquet (NHL, price band .80-.95)
  - research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz (NHL, ask .85-.95)
Outputs land in this directory (discovery_results.json, holdout_results.json,
multiple_testing_ledger_r4.jsonl, frozen_rules.json).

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

BASE = Path("/workspace/master-betting/research/freebuff_runs/gb200_014_r4_work")
SRC = "/workspace/master-betting/research/gb200_zero_miss/inputs/real_distinct_legs.parquet"
KALSHI = "/workspace/master-betting/research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz"
PRIOR_LEDGER = "/workspace/master-betting/research/freebuff_runs/gb200_014_work/variant_ledger.csv"
PRIOR_R1 = "/workspace/master-betting/research/freebuff_runs/gb200_014_r1_work/results.json"
PRIOR_R2 = "/workspace/master-betting/research/freebuff_runs/gb200_014_r2_work/discovery_results.json"
PRIOR_R3 = "/workspace/master-betting/research/freebuff_runs/gb200_014_r3_work/discovery_results.json"
FOLD_CUTS_REAL = ["2026-11-21", "2026-12-08"]
FOLD_CUTS_KALSHI = ["2026-11-14", "2026-12-03"]


def _prepare(df):
    st = pd.to_datetime(df['start'], utc=True)
    st_et = st.dt.tz_convert('America/New_York')  # full timestamp -> ET; no UTC date slicing
    df = df.copy()
    df['start_et_hour'] = st_et.dt.hour
    return df


def load_disc():
    cols = ['sport', 'mtype', 'mtype2', 'side', 'price', 'model_p', 'cal_p', 'game_key',
            'placed_date', 'start', 'market_ticker', 'hit', 'is_holdout', 'n_tickets',
            'rest_days', 'b2b', 'opp_b2b', 'game_margin', 'lead_h', 'live', 'series',
            'home_away', 'abs_spread']
    df = pd.read_parquet(SRC, columns=cols)
    df = df[(df.sport == 'nhl') & (df.price >= 0.80) & (df.price <= 0.95)].copy()
    disc = df[df.is_holdout == 0].copy()
    assert (disc['placed_date'].astype(str) < '2026-12-28').all(), "discovery leak!"
    return _prepare(disc)


def load_hold():
    cols = ['sport', 'mtype', 'mtype2', 'side', 'price', 'model_p', 'cal_p', 'game_key',
            'placed_date', 'start', 'market_ticker', 'hit', 'is_holdout', 'n_tickets',
            'rest_days', 'b2b', 'opp_b2b', 'game_margin', 'lead_h', 'live', 'series',
            'home_away', 'abs_spread']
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
    return k


# ---------------- new variant definitions (r4) ----------------
# Structural rationale per variant (dimensions untapped by the 413-variant
# ledger, R1 8, refill2 14, refill3 23 = 458 rules, and by the leg_filter
# sweep cells): cal_p coverage/agreement (cal_* never in sweep), live-flag
# x price complement, ha x mtype combos absent from ledger (spread&away,
# prop_ast&away), exact n_tickets levels (ticket count absent from sweep),
# finer ET start-hour buckets (hour absent from sweep), abs_spread field
# degeneracy check, holdout-only series documentation, Kalshi 3-way cells
# (prior Kalshi ledger had only 1- and 2-way cells).

def _real_variants():
    def v(id, rule, pred):
        return (id, rule, pred, 'real')

    out = [
        v('R01', 'cal_p_missing & mtype=prop_pts',
          lambda d: d['cal_p'].isna() & (d['mtype'] == 'prop_pts')),
        v('R02', 'cal_agree_abs_gap<0.02 (cal present)',
          lambda d: d['cal_p'].notna() & ((d['cal_p'] - d['price']).abs() < 0.02)),
        v('R03', 'cal_p-price>=0.03 (cal present)',
          lambda d: d['cal_p'].notna() & ((d['cal_p'] - d['price']) >= 0.03)),
        v('R04', 'live==True & price<0.90',
          lambda d: (d['live'] == True) & (d['price'] < 0.90)),
        v('R05', 'mtype=spread & ha=away',
          lambda d: (d['mtype'] == 'spread') & (d['home_away'] == 'away')),
        v('R06', 'mtype=prop_ast & ha=away',
          lambda d: (d['mtype'] == 'prop_ast') & (d['home_away'] == 'away')),
        v('R07', 'mtype=team_total & side=yes',
          lambda d: (d['mtype'] == 'team_total') & (d['side'] == 'yes')),
        v('R08', 'n_tickets==2',
          lambda d: d['n_tickets'] == 2),
        v('R09', 'n_tickets>=5',
          lambda d: d['n_tickets'] >= 5),
        v('R10', 'n_tickets>=3 & n_tickets<=4',
          lambda d: (d['n_tickets'] >= 3) & (d['n_tickets'] <= 4)),
        v('R11', 'start_et_hour>=21',
          lambda d: d['start_et_hour'] >= 21),
        v('R12', 'start_et_hour 19-20',
          lambda d: (d['start_et_hour'] >= 19) & (d['start_et_hour'] <= 20)),
        v('R13', 'start_et_hour==22',
          lambda d: d['start_et_hour'] == 22),
        v('R14', 'abs_spread==0',
          lambda d: d['abs_spread'] == 0),
        v('R15', 'series=KXNHL1PSPREAD',
          lambda d: d['series'] == 'KXNHL1PSPREAD'),
        v('R16', 'live==True & mtype=total',
          lambda d: (d['live'] == True) & (d['mtype'] == 'total')),
    ]
    return out


def _kalshi_variants():
    def v(id, rule, pred):
        return (id, rule, pred, 'kalshi')

    return [
        v('K01', 'stat_family=Total & side=yes & width_b>=2c',
          lambda d: (d['stat_family'] == 'Total') & (d['side'] == 'yes') & (d['width_c'] >= 0.02)),
        v('K02', 'leg_type=player_no & width_b>=3c & timing_b=<=30m',
          lambda d: (d['leg_type'] == 'player_no') & (d['width_c'] >= 0.03) & (d['timing_b'] == '<=30m')),
        v('K03', 'stat_family=NHL Points & ask>=0.93 & width_b>=2c',
          lambda d: (d['stat_family'] == 'NHL Points') & (d['ask'] >= 0.93) & (d['width_c'] >= 0.02)),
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
            "same_sign": int(sum(1 for s in signs if signs and s == signs[0])) if signs else 0,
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
    for path in (PRIOR_R2, PRIOR_R3):
        if os.path.exists(path):
            d = json.load(open(path))
            for v in d.get('variants', []):
                p = v['discovery'].get('p')
                if p is not None:
                    ps.append(float(p))
                rules.add(v['rule'])
    return ps, rules
