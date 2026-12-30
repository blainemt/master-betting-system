#!/usr/bin/env python3
"""GB200-021 NCAAB E_live_state: ONE-TIME holdout scoring (ET dates >= 2026-12-28).
Scores the frozen state rules and frozen price rules exactly as written, plus the
state-rule-vs-live-ML comparison and 80-95 band base universes. No tuning here.
"""
import json, os, math
import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
s = pd.read_parquet(f'{HERE}/panel/live_states_panel.parquet')
s = s[(s['y'] >= 0) & (s['period'] >= 1)].copy()
s['rem_period'] = np.where(s['period'] == 1, np.maximum(0.0, s['sec_remaining'] - 1200.0), s['sec_remaining'])
s['st_key'] = s['event_id'].astype(str) + '|' + s['fetched_at'].astype(str)
q = pd.read_parquet(f'{HERE}/panel/live_quotes_panel.parquet')
q['st_key'] = q['event_id'].astype(str) + '|' + q['state_fetched_at'].astype(str)
sm = s[['st_key', 'et_date', 'is_holdout', 'y', 'lead_side', 'final_margin_leader',
        'period', 'sec_remaining', 'abs_margin', 'rem_period']].drop_duplicates('st_key')
q = q.merge(sm, on='st_key', how='left')
q = q[(q['y'] >= 0) & (q['team_side'] != '')].copy()
q['lead_match'] = q['team_side'] == q['lead_side']
q['width'] = q['ya'] - q['yb']
q['two_sided'] = (q['yb'] > 0) & (q['ya'] < 1) & (q['yb'] <= q['ya'])

hold_s = s[s['is_holdout'] == 1].copy()
hold_q = q[q['is_holdout'] == 1].copy()
print('holdout states', len(hold_s), 'events', hold_s['event_id'].nunique(),
      'dates', sorted(hold_s['et_date'].unique()))
print('holdout live quotes', len(hold_q), 'events', hold_q['event_id'].nunique())


def wilson_lower(k, n, z=1.6448536):
    """One-sided 95% Wilson lower bound."""
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - h) / d)


def fee_kalshi(ask):
    return np.ceil(7.0 * ask * (1.0 - ask)) / 100.0


def cluster_p(df, col='edge'):
    df = df.copy()
    n = len(df)
    if n == 0:
        return None, None
    edge = float(df[col].mean())
    G = df['event_id'].nunique()
    if G < 2:
        return 0.0, (0.0 if edge == 0 else (1.0 if edge <= 0 else 0.0))
    x = df[col].values
    dev = x - x.mean()
    sums = pd.Series(dev).groupby(df['event_id'].values).sum().values
    se = math.sqrt((G / (G - 1.0)) * float(np.sum(sums ** 2))) / n
    if se <= 0:
        return se, (1.0 if edge <= 0 else 0.0)
    z = edge / se
    return se, float(1.0 - norm.cdf(z))


def price_metrics(df, kind):
    df = df.copy()
    if len(df) == 0:
        return None
    df['hit'] = (df['y'] if kind == 'ml' else (df['final_margin_leader'] > df['floor_strike'])).astype(float)
    df['edge'] = df['hit'] - df['ya']
    fee = fee_kalshi(df['ya'].values)
    df['roi_pre'] = (df['hit'] - df['ya']) / df['ya']
    df['roi_post'] = (df['hit'] - df['ya'] - fee) / (df['ya'] + fee)
    se, p = cluster_p(df, 'edge')
    return dict(n=len(df), games=int(df['event_id'].nunique()), dates=int(df['et_date'].nunique()),
                hit=round(float(df['hit'].mean()), 6), ask=round(float(df['ya'].mean()), 6),
                edge_pp=round(100 * float(df['edge'].mean()), 4),
                roi_pre_pct=round(100 * float(df['roi_pre'].mean()), 4),
                roi_post_pct=round(100 * float(df['roi_post'].mean()), 4),
                p_game=round(p, 6))


def state_rule_mask(st_df, r):
    pgrp = r['period_group']
    if pgrp == 'P1':
        return (st_df['period'] == 1) & (st_df['abs_margin'] >= r['margin_min']) & (st_df['rem_period'] <= r['sec_max'])
    if pgrp == 'P2':
        return (st_df['period'] == 2) & (st_df['abs_margin'] >= r['margin_min']) & (st_df['sec_remaining'] <= r['sec_max'])
    return (st_df['period'] >= 2) & (st_df['abs_margin'] >= r['margin_min']) & (st_df['sec_remaining'] <= r['sec_max'])


# ---------- 1) frozen state rules on holdout ----------
frozen_state = json.load(open(f'{HERE}/results/frozen_state_rules.json'))['rules']
state_results = []
for r in frozen_state:
    sub = hold_s[state_rule_mask(hold_s, r)]
    n = len(sub); hits = int(sub['y'].sum()) if n else 0
    first = sub.sort_values(['event_id', 'fetched_at']).groupby('event_id', sort=False).head(1)
    gn = len(first); gh = int(first['y'].sum())
    verdict = ('INCONCLUSIVE' if gn < 10 else
               ('CONFIRMED' if (n > 0 and hits / n >= 0.97 and gn > 0 and gh / gn >= 0.97) else 'NOT CONFIRMED'))
    state_results.append(dict(rule=r['rule'], discovery_n=r['n'], discovery_hit=r['hit'],
                              discovery_games=r['games'], discovery_game_hit=r['game_hit'],
                              discovery_folds=f"{r['fold_pass']}/{r['fold_n']}",
                              holdout_n=n, holdout_hits=hits,
                              holdout_hit=(round(hits / n, 6) if n else None),
                              holdout_games=gn, holdout_game_hits=gh,
                              holdout_game_hit=(round(gh / gn, 6) if gn else None),
                              holdout_wilson_lb_state=(None if not n else round(wilson_lower(hits, n), 6)),
                              holdout_wilson_lb_game=(None if not gn else round(wilson_lower(gh, gn), 6)),
                              verdict=verdict))
print('\n--- Frozen state rules on holdout ---')
for x in state_results:
    print(f"{x['rule']:32s} D n={x['discovery_n']:5d} hit={x['discovery_hit']:.4f} | H n={x['holdout_n']:5d} hit={x['holdout_hit']} games={x['holdout_games']} ghit={x['holdout_game_hit']} wLB_g={x['holdout_wilson_lb_game']} -> {x['verdict']}")

# ---------- 2) frozen state rules vs holdout live leader ML ask ----------
ml_h = hold_q[(hold_q['series'] == 'KXNCAAMBGAME') & hold_q['lead_match'] & hold_q['two_sided']].copy()
ml_rule_results = []
for r in frozen_state:
    sub = ml_h[state_rule_mask(ml_h, r)]
    base = dict(rule=r['rule'], label=f"{r['rule']}|live_ML_leader_ask")
    m = price_metrics(sub, 'ml') or {}
    low = sub[sub['ya'] <= 0.97]
    m97 = price_metrics(low, 'ml') or {}
    ml_rule_results.append(dict(base, **m, ask_le_097=(dict(n=m97.get('n', 0), hit=m97.get('hit'),
                                                             ask=m97.get('ask'), edge_pp=m97.get('edge_pp')) if m97 else None)))

# ---------- 3) frozen price rules on holdout ----------
frozen_price = json.load(open(f'{HERE}/results/frozen_price_rules.json'))['variants']
ml_band_h = ml_h[(ml_h['ya'] >= 0.80) & (ml_h['ya'] <= 0.95)].copy()
spr_h_all = hold_q[(hold_q['series'] == 'KXNCAAMBSPREAD') & hold_q['lead_match'] & hold_q['two_sided']].copy()
spr_h_all['cushion'] = spr_h_all['abs_margin'] - spr_h_all['floor_strike']
spr_band_h = spr_h_all[(spr_h_all['ya'] >= 0.80) & (spr_h_all['ya'] <= 0.95)].copy()
spr_tight_h = spr_band_h[spr_band_h['width'] <= 0.05].copy()


def apply_price_label(label):
    # family B / ML labels
    if label.startswith('ML_leader_'):
        d = ml_band_h
        if label == 'ML_leader_80_95_all':
            return d, 'ml'
        if label == 'ML_leader_80_95_tight<=0.05':
            return d[d['width'] <= 0.05], 'ml'
        if label.startswith('ML_leader_0.80_0.85'):
            return d[(d['ya'] > 0.80) & (d['ya'] <= 0.85)], 'ml'
        if label.startswith('ML_leader_0.85_0.90'):
            return d[(d['ya'] > 0.85) & (d['ya'] <= 0.90)], 'ml'
        if label.startswith('ML_leader_0.90_0.95'):
            return d[(d['ya'] > 0.90) & (d['ya'] <= 0.95)], 'ml'
        if '_sec<=' in label:
            T = int(label.split('sec<=')[1].split('_')[0])
            return d[d['sec_remaining'] <= T], 'ml'
        if '_margin>=' in label:
            M = int(label.split('margin>=')[1].split('_')[0])
            return d[d['abs_margin'] >= M], 'ml'
    # family C / SPR labels
    d = spr_tight_h
    if label == 'SPR_leader_80_95_all':
        return spr_band_h, 'spread'
    if label == 'SPR_leader_80_95_tight<=0.05':
        return spr_tight_h, 'spread'
    if label == 'SPR_leader_80_95_cushion>=0_sec<=120_tight' or label.endswith('_tight') and '_sec<=' in label and '_cushion>=' in label:
        C = int(label.split('cushion>=')[1].split('_')[0])
        T = int(label.split('sec<=')[1].split('_')[0])
        return d[(d['cushion'] >= C) & (d['sec_remaining'] <= T)], 'spread'
    if label == 'SPR_leader_0.80_0.85_tight':
        return d[(d['ya'] > 0.80) & (d['ya'] <= 0.85)], 'spread'
    if label == 'SPR_leader_0.85_0.90_tight':
        return d[(d['ya'] > 0.85) & (d['ya'] <= 0.90)], 'spread'
    if label == 'SPR_leader_0.90_0.95_tight':
        return d[(d['ya'] > 0.90) & (d['ya'] <= 0.95)], 'spread'
    if label.startswith('SPR_leader_80_95_cushion>=') and label.endswith('_tight'):
        C = int(label.split('cushion>=')[1].split('_')[0])
        return d[d['cushion'] >= C], 'spread'
    if label.startswith('SPR_leader_80_95_sec<=') and label.endswith('_tight'):
        T = int(label.split('sec<=')[1].split('_')[0])
        return d[d['sec_remaining'] <= T], 'spread'
    if label.startswith('SPR_leader_80_95_period=') and label.endswith('_tight'):
        P = int(label.split('period=')[1].split('_')[0])
        return d[d['period'] == P], 'spread'
    raise ValueError('unhandled label ' + label)


price_results = []
for v in frozen_price:
    sub, kind = apply_price_label(v['label'])
    m = price_metrics(sub, kind)
    if m is None:
        m = dict(n=0, games=0, dates=0, hit=None, ask=None, edge_pp=None, roi_pre_pct=None, roi_post_pct=None, p_game=None)
    verdict = 'INCONCLUSIVE' if m['n'] < 10 else ('CONFIRMED' if (m['edge_pp'] is not None and m['edge_pp'] > 0 and m['p_game'] <= 0.05) else 'NOT CONFIRMED')
    price_results.append(dict(label=v['label'], family=v['family'], kind=v['kind'],
                              discovery_n=v['discovery_n'], discovery_hit=v['discovery_hit'],
                              discovery_ask=v['discovery_ask'], discovery_edge_pp=v['discovery_edge_pp'],
                              holdout=m, verdict=verdict))
print('\n--- Frozen price rules on holdout ---')
for x in price_results:
    h = x['holdout']
    print(f"{x['label']:48s} D n={x['discovery_n']:4d} edge={x['discovery_edge_pp']:7.2f} | H n={h['n']:4d} hit={h['hit']} ask={h['ask']} edge={h['edge_pp']} post={h['roi_post_pct']} -> {x['verdict']}")

# ---------- 4) holdout live leader 80-95 base diagnostics ----------
base_h = dict(
    ml_band_all=price_metrics(ml_band_h, 'ml'),
    ml_band_tight=price_metrics(ml_band_h[ml_band_h['width'] <= 0.05], 'ml'),
    spr_band_all=price_metrics(spr_band_h, 'spread'),
    spr_band_tight=price_metrics(spr_tight_h, 'spread'),
)
# overall state leader win rate on holdout (all states, not a rule)
all_state_hold = dict(n=len(hold_s), hit=round(float(hold_s['y'].mean()), 6),
                      events=int(hold_s['event_id'].nunique()))

out = dict(
    holdout_dates=sorted(hold_s['et_date'].unique().tolist()),
    holdout_state_rows=len(hold_s), holdout_events=int(hold_s['event_id'].nunique()),
    holdout_live_quote_rows=len(hold_q),
    all_state_holdout_leader_win=all_state_hold,
    state_rule_results=state_results,
    state_rule_live_ml_holdout=ml_rule_results,
    price_rule_results=price_results,
    holdout_band_base=base_h,
)
json.dump(out, open(f'{HERE}/results/holdout_results.json', 'w'), indent=1)
print('\n--- holdout 80-95 band base ---')
print(json.dumps(base_h, indent=1))
print('\n--- state rules vs holdout live ML ---')
for x in ml_rule_results:
    print(x)
print('\nsaved holdout_results.json')
