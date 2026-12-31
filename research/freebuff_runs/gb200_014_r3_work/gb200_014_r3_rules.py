"""Shared rules/helpers for GB200-014 refill pass 3 (r3) - NHL sub-markets.

Read-only inputs:
  - research/gb200_zero_miss/inputs/real_distinct_legs.parquet (NHL, price band .80-.95)
  - research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz (NHL, ask .85-.95)
Outputs land in this directory (discovery_results.json, holdout_results.json,
multiple_testing_ledger_r3.jsonl, frozen_rules.json).
"""
import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

BASE = Path("/workspace/master-betting/research/freebuff_runs/gb200_014_r3_work")
SRC = "/workspace/master-betting/research/gb200_zero_miss/inputs/real_distinct_legs.parquet"
KALSHI = "/workspace/master-betting/research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz"
PRIOR_LEDGER = "/workspace/master-betting/research/freebuff_runs/gb200_014_work/variant_ledger.csv"
PRIOR_R1 = "/workspace/master-betting/research/freebuff_runs/gb200_014_r1_work/results.json"
PRIOR_R2 = "/workspace/master-betting/research/freebuff_runs/gb200_014_r2_work/discovery_results.json"
FOLD_CUTS_REAL = ["2026-11-21", "2026-12-08"]
FOLD_CUTS_KALSHI = ["2026-11-14", "2026-12-03"]


# ---------------- input loading + derived buckets ----------------

def _is_null(x):
    return x is None or (isinstance(x, float) and math.isnan(x))


def load_disc():
    cols = ['sport', 'mtype', 'mtype2', 'side', 'price', 'model_p', 'game_key', 'placed_date',
            'start', 'market_ticker', 'hit', 'is_holdout', 'n_tickets', 'rest_days', 'b2b',
            'opp_b2b', 'game_margin', 'lead_h']
    df = pd.read_parquet(SRC, columns=cols)
    df = df[(df.sport == 'nhl') & (df.price >= 0.80) & (df.price <= 0.95)].copy()

    df['tail_num'] = (df['market_ticker'].astype(str).str.rsplit('-', n=1).str[-1]
                      .str.extract(r'(\d+)$').astype(float))
    st = pd.to_datetime(df['start'], utc=True)
    st_et = st.dt.tz_convert('America/New_York')
    df['start_et_hour'] = st_et.dt.hour
    df['start_et_dow'] = st_et.dt.dayofweek
    lv = df.groupby('game_key').size()
    df['leglvl'] = df['game_key'].map(lv).astype(int)

    def _lead_b(x):
        if pd.isna(x) or x is None:
            return 'live'
        if x <= 0:
            return 'live'
        if x <= 1:
            return '0-1h'
        if x <= 3:
            return '1-3h'
        if x <= 8:
            return '3-8h'
        return '8h+'

    def _rest_b(x):
        if pd.isna(x) or x is None:
            return 'unk'
        if x <= 1:
            return 'b2b'
        if x == 2:
            return '2d'
        return '3d+'

    def _b2b_s(x):
        if _is_null(x):
            return 'unk'
        return 'b2b' if bool(x) else 'not_b2b'

    def _opp_b2b_s(x):
        if _is_null(x):
            return 'unk'
        return 'opp_b2b' if bool(x) else 'opp_rested'

    df['lead_b'] = df['lead_h'].map(_lead_b)
    df['rest_b'] = df['rest_days'].map(_rest_b)
    df['b2b_s'] = df['b2b'].map(_b2b_s)
    df['opp_b2b_s'] = df['opp_b2b'].map(_opp_b2b_s)
    obsc = df['mtype'].isin(['prop_ast', 'prop_goal', 'team_total', 'spread', 'moneyline'])
    df['obscure'] = np.where(obsc, 'obscure', 'main')
    return df


def load_kalshi():
    k = pd.read_csv(KALSHI)
    k = k[(k.sport == 'NHL') & (k.ask >= 0.85) & (k.ask <= 0.95)].copy()
    w = (k['ask'] - k['bid']).round(3)
    k['width_b'] = np.where(w <= 0.011, '1c',
                             np.where(w <= 0.021, '2c',
                                      np.where(w <= 0.031, '3c', '4c+')))
    q = k['quote_minutes_before_start']
    k['timing_b'] = np.where(q <= 30, '<=30m',
                              np.where(q <= 120, '30-120m', '>120m'))
    return k


# ---------------- new variant definitions (r3) ----------------

def _real_variants():
    def v(id, rule, pred):
        return (id, rule, pred)

    def p_mtype_side(mt, side):
        def f(d):
            return (d['mtype'] == mt) & (d['side'] == side)
        return f

    def p_obscure_side_no():
        def f(d):
            return (d['obscure'] == 'obscure') & (d['side'] == 'no')
        return f

    def p_price_ge93_side_no():
        def f(d):
            return (d['price'] >= 0.93) & (d['side'] == 'no')
        return f

    def p_spread_side_no():
        def f(d):
            return (d['mtype'] == 'spread') & (d['side'] == 'no')
        return f

    def p_opp_b2b_side_no():
        def f(d):
            return (d['opp_b2b_s'] == 'opp_b2b') & (d['side'] == 'no')
        return f

    def p_total_price_ge92():
        def f(d):
            return (d['mtype'] == 'total') & (d['price'] >= 0.92)
        return f

    def p_n1_prop_pts():
        def f(d):
            return (d['n_tickets'] == 1) & (d['mtype'] == 'prop_pts')
        return f

    def p_n_le2_price_mid():
        def f(d):
            return (d['n_tickets'] <= 2) & (d['price'] >= 0.89) & (d['price'] <= 0.92)
        return f

    def p_leglvl1():
        def f(d):
            return d['leglvl'] == 1
        return f

    def p_leglvl2():
        def f(d):
            return d['leglvl'] == 2
        return f

    def p_spread_lead_3_8h():
        def f(d):
            return (d['mtype'] == 'spread') & (d['lead_b'] == '3-8h')
        return f

    def p_lead_live_price_high():
        def f(d):
            return (d['lead_b'] == 'live') & (d['price'] >= 0.90)
        return f

    def p_start_et_hour_ge17():
        def f(d):
            return d['start_et_hour'] >= 17
        return f

    def p_prop_goal_rest3d():
        def f(d):
            return (d['mtype'] == 'prop_goal') & (d['rest_b'] == '3d+')
        return f

    def p_prop_goal_opp_b2b():
        def f(d):
            return (d['mtype'] == 'prop_goal') & (d['opp_b2b_s'] == 'opp_b2b')
        return f

    def p_prop_ast_lead_3_8h():
        def f(d):
            return (d['mtype'] == 'prop_ast') & (d['lead_b'] == '3-8h')
        return f

    def p_game_margin_ge4():
        def f(d):
            return d['game_margin'] >= 4
        return f

    def p_game_margin_le1():
        def f(d):
            return d['game_margin'] <= 1
        return f

    def p_model_disagree_005():
        def f(d):
            return d['model_p'].notna() & ((d['model_p'] - d['price']) <= -0.05)
        return f

    def p_game_margin_ge5():
        def f(d):
            return d['game_margin'] >= 5
        return f

    def p_side_yes_price_mid():
        def f(d):
            return (d['side'] == 'yes') & (d['price'] >= 0.89) & (d['price'] <= 0.92)
        return f

    out = [
        v('R01', 'mtype=prop_ast & side=no', p_mtype_side('prop_ast', 'no')),
        v('R02', 'mtype=prop_goal & side=no', p_mtype_side('prop_goal', 'no')),
        v('R03', 'obscure=obscure & side=no', p_obscure_side_no()),
        v('R04', 'price>=0.93 & side=no', p_price_ge93_side_no()),
        v('R05', 'mtype=spread & side=no', p_spread_side_no()),
        v('R06', 'opp_b2b_s=opp_b2b & side=no', p_opp_b2b_side_no()),
        v('R07', 'mtype=total & price>=0.92', p_total_price_ge92()),
        v('R08', 'n_tickets==1 & mtype=prop_pts', p_n1_prop_pts()),
        v('R09', 'n_tickets<=2 & price_b=0.89-0.92', p_n_le2_price_mid()),
        v('R10', 'leglvl=1', p_leglvl1()),
        v('R11', 'leglvl=2', p_leglvl2()),
        v('R12', 'mtype=spread & lead_b=3-8h', p_spread_lead_3_8h()),
        v('R13', 'lead_b=live & price>=0.90', p_lead_live_price_high()),
        v('R14', 'start_et_hour>=17', p_start_et_hour_ge17()),
        v('R15', 'mtype=prop_goal & rest_b=3d+', p_prop_goal_rest3d()),
        v('R16', 'mtype=prop_goal & opp_b2b_s=opp_b2b', p_prop_goal_opp_b2b()),
        v('R17', 'mtype=prop_ast & lead_b=3-8h', p_prop_ast_lead_3_8h()),
        v('R18', 'game_margin>=4', p_game_margin_ge4()),
        v('R19', 'game_margin<=1', p_game_margin_le1()),
        v('R20', 'model_p-price<=-0.05 (model-only)', p_model_disagree_005()),
        v('R21', 'game_margin>=5', p_game_margin_ge5()),
        v('R22', 'side=yes & price_b=0.89-0.92', p_side_yes_price_mid()),
    ]

    def k_pred(d):
        return (d['width_b'] == '4c+') & (d['timing_b'] == '<=30m')

    out.append(('K01', 'width_b=4c+ & timing_b=<=30m', k_pred))
    return out


VARIANTS = _real_variants()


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
                "z": None, "p": None, "games": 0}
    hit = sub[hit_col].values.astype(float)
    price = sub[price_col].values.astype(float)
    z, p = cr_p(hit - price, sub[g_col].values)
    return {"n": int(n), "hits": int(sub[hit_col].sum()),
            "hit": round(float(hit.mean()), 4),
            "price": round(float(price.mean()), 4),
            "edge": round(float((hit - price).mean()), 4),
            "z": z, "p": p, "games": int(sub[g_col].nunique())}


def folds_of(sub, date_col, cuts, hit_col, price_col, g_col, min_n=8, min_games=3):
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
    same = signs if signs else []
    stable = len(same) >= 2 and len(set(same)) == 1 and same[0] != 0
    return {"folds": rows, "valid": len(same),
            "same_sign": int(sum(1 for s in same if s == same[0])) if same else 0,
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

def collect_prior_p():
    ps = []
    if os.path.exists(PRIOR_LEDGER):
        led = pd.read_csv(PRIOR_LEDGER, usecols=['p_two_sided'])
        ps += led['p_two_sided'].dropna().astype(float).tolist()
    if os.path.exists(PRIOR_R1):
        d = json.load(open(PRIOR_R1))
        for v in d.get('new_variants', []):
            p = v['discovery'].get('p')
            if p is not None:
                ps.append(float(p))
    if os.path.exists(PRIOR_R2):
        d = json.load(open(PRIOR_R2))
        for v in d.get('variants', []):
            p = v['discovery'].get('p')
            if p is not None:
                ps.append(float(p))
    return ps


def collect_seen_rules():
    rules = set()
    if os.path.exists(PRIOR_LEDGER):
        rules |= set(pd.read_csv(PRIOR_LEDGER, usecols=['rule']).rule.astype(str))
    if os.path.exists(PRIOR_R1):
        d = json.load(open(PRIOR_R1))
        for v in d.get('new_variants', []):
            rules.add(v['rule'])
    if os.path.exists(PRIOR_R2):
        d = json.load(open(PRIOR_R2))
        for v in d['variants']:
            rules.add(v['rule'])
    return rules
