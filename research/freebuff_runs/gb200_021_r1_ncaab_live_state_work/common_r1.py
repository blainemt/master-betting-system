#!/usr/bin/env python3
"""Shared helpers for GB200-021-R1 NCAAB E_live_state refill."""
import math
import numpy as np
import pandas as pd
from scipy.stats import norm, binomtest

FOLDS = [('F1', '2026-12-09', '2026-12-13'),
         ('F2', '2026-12-14', '2026-12-18'),
         ('F3', '2026-12-19', '2026-12-21'),
         ('F4', '2026-12-22', '2026-12-27')]
HOLDOUT_START = '2026-12-28'


def fold_of(et_date):
    for fn, a, b in FOLDS:
        if a <= et_date <= b:
            return fn
    return None


def bh(pvals, alpha=0.10):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([], dtype=bool), np.array([])
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        val = p[i] * m / (rank + 1)
        prev = min(prev, val)
        q[i] = min(1.0, prev)
    return q <= alpha, q


def fee_kalshi(ask):
    return np.ceil(7.0 * ask * (1.0 - ask)) / 100.0


def cluster_metrics(df, label, family, kind='spread'):
    """kind: 'ml' -> hit=y (leader wins); 'spread' -> hit=(final_margin_leader > floor_strike)."""
    df = df.copy()
    if kind == 'ml':
        df['hit'] = df['y'].astype(float)
    else:
        df['hit'] = (df['final_margin_leader'] > df['floor_strike']).astype(float)
    n = len(df)
    if n == 0:
        return None
    games = df['event_id'].nunique()
    dates = df['et_date'].nunique()
    hit = float(df['hit'].mean())
    ask = float(df['ya'].mean())
    df['edge'] = df['hit'] - df['ya']
    edge = float(df['edge'].mean())
    fee = fee_kalshi(df['ya'].values)
    df['roi_pre'] = (df['hit'] - df['ya']) / df['ya']
    df['roi_post'] = (df['hit'] - df['ya'] - fee) / (df['ya'] + fee)

    G = games
    if G >= 2:
        x = df['edge'].values
        mu = x.mean()
        sums = df.assign(dev=(x - mu)).groupby('event_id')['dev'].sum().values
        se_g = math.sqrt((G / (G - 1.0)) * float(np.sum(sums ** 2))) / n
    else:
        se_g = 0.0
    if se_g > 0:
        z = edge / se_g
        p_g = float(1.0 - norm.cdf(z))
    elif G < 2:
        # cannot compute game-clustered inference from a single game
        p_g = 1.0
    else:
        p_g = 0.0 if edge > 0 else 1.0
    D = dates
    if D >= 2:
        x = df['edge'].values
        mu = x.mean()
        sums = df.assign(dev=(x - mu)).groupby('et_date')['dev'].sum().values
        se_d = math.sqrt((D / (D - 1.0)) * float(np.sum(sums ** 2))) / n
        z_d = edge / se_d if se_d > 0 else 0.0
        p_d = float(1.0 - norm.cdf(z_d)) if se_d > 0 else 1.0
    else:
        p_d = 1.0
    fold_detail = {}; fold_pos = 0; fold_n = 0
    for fn, a, b in FOLDS:
        f = df[(df.et_date >= a) & (df.et_date <= b)]
        if len(f) == 0:
            fold_detail[fn] = [0, None, None]
        else:
            fe = 100 * float((f['hit'] - f['ya']).mean())
            fold_detail[fn] = [len(f), round(float(f['hit'].mean()), 4), round(fe, 3)]
            if len(f) >= 5:
                fold_n += 1
                if fe > 0:
                    fold_pos += 1
    return dict(label=label, family=family, kind=kind, n=n, games=games, dates=dates,
                hit=round(hit, 6), ask=round(ask, 6), edge_pp=round(100 * edge, 4),
                roi_pre_pct=round(100 * float(df['roi_pre'].mean()), 4),
                roi_post_pct=round(100 * float(df['roi_post'].mean()), 4),
                mean_fee=round(float(fee.mean()), 5),
                se_game=round(se_g, 5), p_game=round(p_g, 6), p_date=round(p_d, 6),
                fold_pass=fold_pos, fold_n=fold_n, fold_detail=fold_detail)


def margin_bucket(m):
    if m >= 30:
        return '30+'
    if m >= 25:
        return '25-29'
    if m >= 20:
        return '20-24'
    if m >= 15:
        return '15-19'
    if m >= 12:
        return '12-14'
    if m >= 10:
        return '10-11'
    if m >= 8:
        return '8-9'
    if m >= 6:
        return '6-7'
    if m >= 4:
        return '4-5'
    if m == 3:
        return '3'
    if m == 2:
        return '2'
    return '1'


def time_bucket(t, period):
    # t = seconds remaining in period (rem_period for P1, sec_remaining for P2/OT)
    edges = [0, 30, 60, 120, 180, 300, 480, 600, 900, 1200, 1800, 2400]
    for i in range(len(edges) - 1):
        if t <= edges[i + 1]:
            return f'{edges[i]}-{edges[i+1]}'
    return '2400+'


def state_pgrp(period):
    return 'P1' if period == 1 else ('P2' if period == 2 else 'OT')


def add_state_keys(df, time_col_for_p1='rem_period'):
    """Add pgrp / m_bucket / t_bucket columns to a state-like frame."""
    df = df.copy()
    p = df['period'].astype(int)
    df['pgrp'] = np.where(p == 1, 'P1', np.where(p == 2, 'P2', 'OT'))
    df['m_bucket'] = df['abs_margin'].astype(int).map(margin_bucket)
    tvals = np.where(p == 1, df[time_col_for_p1].values, df['sec_remaining'].values)
    df['t_bucket'] = [time_bucket(float(t), int(pp)) for t, pp in zip(tvals, p)]
    df['skey'] = df['pgrp'] + '|' + df['m_bucket'] + '|' + df['t_bucket']
    return df


def cushion_bucket(c):
    edges = [-100, -10, -5, -3, -2, -1, 0, 1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 100]
    for i in range(len(edges) - 1):
        if edges[i] <= c < edges[i + 1]:
            return f'{edges[i]}_{edges[i+1]}'
    return 'edge'


def fit_prob_table(df_states, k=10.0, p0=None):
    """Beta-binomial shrunk empirical P(leader wins) by skey. Returns (table, global_p)."""
    if p0 is None:
        p0 = float(df_states['y'].mean()) if len(df_states) else 0.9
    g = df_states.groupby('skey')['y'].agg(['sum', 'count'])
    tab = {}
    for key, row in g.iterrows():
        tab[key] = (float(row['sum']) + k * p0) / (float(row['count']) + k)
    return tab, p0


def apply_prob_table(states, tab, fallback):
    out = np.empty(len(states))
    for i, key in enumerate(states['skey'].values):
        out[i] = tab.get(key, fallback)
    return out


def fit_cover_table(df_q, k=10.0, p0=None):
    """Empirical P(leader covers spread) by cover key = pgrp|cushion_bucket|t_bucket."""
    d = df_q.copy()
    p = d['period'].astype(int)
    d['pgrp'] = np.where(p == 1, 'P1', np.where(p == 2, 'P2', 'OT'))
    d['c_bucket'] = d['cushion'].map(cushion_bucket)
    d['t_bucket'] = d['state_sec'].map(lambda x: time_bucket(x, 2))
    if 'cover_hit' not in d.columns:
        d['cover_hit'] = (d['final_margin_leader'] > d['floor_strike']).astype(float)
    if p0 is None:
        p0 = float(d['cover_hit'].mean()) if len(d) else 0.85
    key = d['pgrp'] + '|' + d['c_bucket'] + '|' + d['t_bucket']
    d['ckey'] = key
    g = d.groupby('ckey')['cover_hit'].agg(['sum', 'count'])
    tab = {}
    for kk, row in g.iterrows():
        tab[kk] = (float(row['sum']) + k * p0) / (float(row['count']) + k)
    return tab, p0, d


def apply_cover_table(states_q, tab, fallback):
    p = states_q['period'].astype(int)
    pgrp = np.where(p == 1, 'P1', np.where(p == 2, 'P2', 'OT'))
    c_b = states_q['cushion'].map(cushion_bucket).values
    t_b = states_q['state_sec'].map(lambda x: time_bucket(x, 2)).values
    out = np.empty(len(states_q))
    for i in range(len(states_q)):
        kk = f'{pgrp[i]}|{c_b[i]}|{t_b[i]}'
        out[i] = tab.get(kk, fallback)
    return out


def apply_state_spec(df, spec):
    """Boolean mask for a state rule spec (works on state panel or merged quote frame)."""
    m = pd.Series(True, index=df.index)
    pg = spec.get('period_group')
    if pg == 'P1':
        m &= df['period'].eq(1)
    elif pg == 'P2':
        m &= df['period'].eq(2)
    elif pg == 'P2OT':
        m &= df['period'].ge(2)
    if spec.get('margin_min') is not None:
        m &= df['abs_margin'].ge(spec['margin_min'])
    if spec.get('margin_eq') is not None:
        m &= df['abs_margin'].eq(spec['margin_eq'])
    tcol = df['rem_period'] if pg == 'P1' else df['sec_remaining']
    if spec.get('sec_max') is not None:
        m &= tcol.le(spec['sec_max'])
    if spec.get('sec_lo') is not None:
        m &= tcol.gt(spec['sec_lo'])
    if spec.get('sec_hi') is not None:
        m &= tcol.le(spec['sec_hi'])
    if spec.get('total_max') is not None:
        m &= df['total_points'].le(spec['total_max'])
    if spec.get('total_min') is not None:
        m &= df['total_points'].ge(spec['total_min'])
    if spec.get('home_leader') is not None:
        m &= df['home_leader'].eq(spec['home_leader'])
    if spec.get('sust'):
        m &= df[f"sust_{spec['sust']['M']}"].ge(spec['sust']['D'])
    for f in spec.get('filters', []):
        if f == 'noshrank':
            m &= df['lead_shrank'].eq(0)
        elif f == 'wire':
            m &= df['wire_to_wire'].eq(1)
        elif f == 'tr120clean':
            m &= df['trail_scored_120'].eq(0)
        elif f == 'tr300clean':
            m &= df['trail_scored_300'].eq(0)
        elif f == 'age60':
            m &= df['lead_age_s'].ge(60)
        elif f == 'age120':
            m &= df['lead_age_s'].ge(120)
        elif f == 'nolc':
            m &= df['lead_changes'].eq(0)
        elif f == 'home':
            m &= df['home_leader'].eq(1)
        elif f == 'away':
            m &= df['home_leader'].eq(0)
        else:
            raise ValueError('unknown filter ' + str(f))
    return m


def apply_price_spec(df, spec):
    """Apply a price-rule spec to a leader/two-sided quote frame. Returns subset."""
    m = pd.Series(True, index=df.index)
    kind = spec.get('kind')
    if kind == 'ml':
        m &= df['series'].eq('KXNCAAMBGAME')
    elif kind == 'spread':
        m &= df['series'].eq('KXNCAAMBSPREAD')
    if spec.get('band_lo') is not None:
        m &= df['ya'].ge(spec['band_lo'])
    if spec.get('band_hi') is not None:
        m &= df['ya'].le(spec['band_hi'])
    if spec.get('width_max') is not None:
        m &= df['width'].le(spec['width_max'])
    if spec.get('width_lo') is not None:
        m &= df['width'].gt(spec['width_lo'])
    if spec.get('width_hi') is not None:
        m &= df['width'].le(spec['width_hi'])
    if spec.get('state_age_max') is not None:
        m &= df['state_age_s'].le(spec['state_age_max'])
    if spec.get('state_age_gt') is not None:
        m &= df['state_age_s'].gt(spec['state_age_gt'])
    if spec.get('cushion_min') is not None:
        m &= df['cushion'].ge(spec['cushion_min'])
    if spec.get('cushion_lo') is not None:
        m &= df['cushion'].ge(spec['cushion_lo'])
    if spec.get('cushion_hi') is not None:
        m &= df['cushion'].lt(spec['cushion_hi'])
    if spec.get('state_edge_min') is not None:
        m &= (df['state_prob'] - df['ya']).ge(spec['state_edge_min'])
    if spec.get('state_prob_min') is not None:
        m &= df['state_prob'].ge(spec['state_prob_min'])
    if spec.get('cover_edge_min') is not None:
        m &= (df['cover_prob'] - df['ya']).ge(spec['cover_edge_min'])
    if spec.get('cover_prob_min') is not None:
        m &= df['cover_prob'].ge(spec['cover_prob_min'])
    for f in spec.get('filters', []):
        if f == 'noshrank':
            m &= df['lead_shrank'].eq(0)
        elif f == 'wire':
            m &= df['wire_to_wire'].eq(1)
        elif f == 'tr120clean':
            m &= df['trail_scored_120'].eq(0)
        elif f == 'tr300clean':
            m &= df['trail_scored_300'].eq(0)
        elif f == 'age60':
            m &= df['lead_age_s'].ge(60)
        elif f == 'age120':
            m &= df['lead_age_s'].ge(120)
        elif f == 'nolc':
            m &= df['lead_changes'].eq(0)
        elif f == 'home':
            m &= df['home_leader'].eq(1)
        elif f == 'away':
            m &= df['home_leader'].eq(0)
        else:
            raise ValueError('unknown filter ' + str(f))
    if spec.get('state_spec'):
        m &= apply_state_spec(df, spec['state_spec'])
    sub = df[m].copy()
    dedupe = spec.get('dedupe')
    if dedupe in ('highest', 'lowest'):
        sub = sub.sort_values(['event_id', 'observed_at', 'ya'])
        if dedupe == 'highest':
            sub = sub.groupby(['event_id', 'observed_at'], as_index=False).tail(1)
        else:
            sub = sub.groupby(['event_id', 'observed_at'], as_index=False).head(1)
    return sub


def prepare_quotes(workdir):
    """Load state + quote panels and merge state/quote rows; returns (s, q)."""
    s = pd.read_parquet(f'{workdir}/panel/live_states_panel_r1.parquet')
    q = pd.read_parquet(f'{workdir}/panel/live_quotes_panel_r1.parquet')
    s = s[s['y'] >= 0].copy()
    keep = ['event_id', 'fetched_at', 'et_date', 'is_holdout', 'y', 'lead_side',
            'final_margin_leader', 'period', 'sec_remaining', 'rem_period', 'abs_margin',
            'home_leader', 'lead_age_s', 'lead_shrank', 'came_back', 'wire_to_wire',
            'lead_changes', 'trail_scored_120', 'trail_scored_300', 'lead_scored_120',
            'lead_scored_300', 'total_points'] + [f'sust_{M}' for M in [2, 3, 5, 7, 10, 15, 20]]
    ssel = s[keep].rename(columns={'fetched_at': 'state_fetched_at'})
    ssel = ssel.drop_duplicates(['event_id', 'state_fetched_at'])
    q = q.drop(columns=[c for c in ['state_period', 'state_sec_remaining', 'state_abs_margin']
                        if c in q.columns], errors='ignore')
    q = q.merge(ssel, on=['event_id', 'state_fetched_at'], how='left')
    q = q[q['y'].notna() & (q['y'] >= 0)].copy()
    q['team_side'] = q['team_side'].fillna('')
    q = q[q['team_side'] != ''].copy()
    q['lead_match'] = q['team_side'] == q['lead_side']
    q['width'] = q['ya'] - q['yb']
    q['two_sided'] = (q['yb'] > 0) & (q['ya'] < 1) & (q['yb'] <= q['ya'])
    q['cushion'] = q['abs_margin'] - q['floor_strike']
    q['state_sec'] = q['sec_remaining']
    return s, q
