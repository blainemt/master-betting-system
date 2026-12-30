#!/usr/bin/env python3
"""GB200-021 NCAAB E_live_state: discovery-date live-price comparison.
Real Kalshi asks only (research/ncaab/capture/quotes.jsonl yes_ask); no synthetic/vig-free asks.
Discovery = ET dates 2026-12-09..2026-12-27. Holdout rows are NOT evaluated here.
Freezes the frozen state rules and a price-rule candidate set for one-time holdout scoring.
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
disc = q[q['is_holdout'] == 0].copy()
print('joined quote rows (all matched states, y known):', len(q), 'discovery:', len(disc),
      'holdout:', int((q['is_holdout'] == 1).sum()))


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

    def cl_se(col):
        G = df['event_id'].nunique()
        if G < 2:
            return 0.0
        x = df[col].values
        mu = x.mean()
        sums = df.assign(dev=(x - mu)).groupby('event_id')['dev'].sum().values
        return math.sqrt((G / (G - 1.0)) * float(np.sum(sums ** 2))) / n

    se_g = cl_se('edge')
    z = edge / se_g if se_g > 0 else (0.0 if edge == 0 else (9.0 if edge > 0 else -9.0))
    p_g = float(1.0 - norm.cdf(z)) if se_g > 0 else (1.0 if edge <= 0 else 0.0)
    # date-cluster p
    D = df['et_date'].nunique()
    if D >= 2:
        x = df['edge'].values
        mu = x.mean()
        sums = df.assign(dev=(x - mu)).groupby('et_date')['dev'].sum().values
        se_d = math.sqrt((D / (D - 1.0)) * float(np.sum(sums ** 2))) / n
        z_d = edge / se_d if se_d > 0 else 0.0
        p_d = float(1.0 - norm.cdf(z_d)) if se_d > 0 else 1.0
    else:
        p_d = 1.0
    folds = [('F1', '2026-12-09', '2026-12-13'), ('F2', '2026-12-14', '2026-12-18'),
             ('F3', '2026-12-19', '2026-12-21'), ('F4', '2026-12-22', '2026-12-27')]
    fold_detail = {}; fold_pos = 0; fold_n = 0
    for fn, a, b in folds:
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


def bh(pvals, alpha=0.10):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        val = p[i] * m / (rank + 1)
        prev = min(prev, val)
        q[i] = min(1.0, prev)
    return q <= alpha, q


variants = []


def add_variant(label, family, df, kind):
    m = cluster_metrics(df, label, family, kind)
    if m is not None:
        variants.append(m)


# ---------- A) Frozen state rules vs live leader ML ask ----------
frozen_state = json.load(open(f'{HERE}/results/frozen_state_rules.json'))['rules']
ml = disc[(disc['series'] == 'KXNCAAMBGAME') & disc['lead_match'] & disc['two_sided']].copy()
print('discovery live leader ML two-sided rows:', len(ml), 'events', ml['event_id'].nunique())

for r in frozen_state:
    pgrp = r['period_group']
    if pgrp == 'P1':
        mask = (ml['period'] == 1) & (ml['abs_margin'] >= r['margin_min']) & (ml['rem_period'] <= r['sec_max'])
    elif pgrp == 'P2':
        mask = (ml['period'] == 2) & (ml['abs_margin'] >= r['margin_min']) & (ml['sec_remaining'] <= r['sec_max'])
    else:
        mask = (ml['period'] >= 2) & (ml['abs_margin'] >= r['margin_min']) & (ml['sec_remaining'] <= r['sec_max'])
    sub = ml[mask]
    add_variant(f"{r['rule']}|live_ML_leader_ask", 'A_state_rule_vs_live_ML', sub, 'ml')
    if len(sub):
        # ask cap subsets: is there any 97%+ state priced below 0.97 / 0.98?
        add_variant(f"{r['rule']}|live_ML_ask<=0.97", 'A_state_rule_low_ask', sub[sub['ya'] <= 0.97], 'ml')
        add_variant(f"{r['rule']}|live_ML_ask<=0.98", 'A_state_rule_low_ask', sub[sub['ya'] <= 0.98], 'ml')

# ---------- B) Live leader ML 80-95 band (per-leg accuracy priority) ----------
mlband = ml[(ml['ya'] >= 0.80) & (ml['ya'] <= 0.95)].copy()
add_variant('ML_leader_80_95_all', 'B_live_ML_80_95', mlband, 'ml')
for lo, hi in [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95)]:
    add_variant(f'ML_leader_{lo:.2f}_{hi:.2f}', 'B_live_ML_80_95',
                mlband[(mlband['ya'] > lo) & (mlband['ya'] <= hi)], 'ml')
add_variant('ML_leader_80_95_tight<=0.05', 'B_live_ML_80_95', mlband[mlband['width'] <= 0.05], 'ml')
for T in [120, 300, 600]:
    add_variant(f'ML_leader_80_95_sec<={T}', 'B_live_ML_80_95', mlband[mlband['sec_remaining'] <= T], 'ml')
for M in [5, 8, 12]:
    add_variant(f'ML_leader_80_95_margin>={M}', 'B_live_ML_80_95', mlband[mlband['abs_margin'] >= M], 'ml')

# ---------- C) Live leader SPREAD rungs 80-95 band ----------
spr = disc[(disc['series'] == 'KXNCAAMBSPREAD') & disc['lead_match'] & disc['two_sided']].copy()
spr['cushion'] = spr['abs_margin'] - spr['floor_strike']
print('discovery live leader SPREAD two-sided rows:', len(spr), 'events', spr['event_id'].nunique())
sprband = spr[(spr['ya'] >= 0.80) & (spr['ya'] <= 0.95)].copy()
sprtight = sprband[sprband['width'] <= 0.05].copy()

add_variant('SPR_leader_80_95_all', 'C_live_SPR_80_95', sprband, 'spread')
add_variant('SPR_leader_80_95_tight<=0.05', 'C_live_SPR_80_95', sprtight, 'spread')
for lo, hi in [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95)]:
    add_variant(f'SPR_leader_{lo:.2f}_{hi:.2f}_tight', 'C_live_SPR_80_95',
                sprtight[(sprtight['ya'] > lo) & (sprtight['ya'] <= hi)], 'spread')
for C in [0, 2, 4, 6, 8]:
    add_variant(f'SPR_leader_80_95_cushion>={C}_tight', 'C_live_SPR_80_95',
                sprtight[sprtight['cushion'] >= C], 'spread')
for T in [120, 300, 600]:
    add_variant(f'SPR_leader_80_95_sec<={T}_tight', 'C_live_SPR_80_95',
                sprtight[sprtight['sec_remaining'] <= T], 'spread')
for P in [1, 2]:
    add_variant(f'SPR_leader_80_95_period={P}_tight', 'C_live_SPR_80_95',
                sprtight[sprtight['period'] == P], 'spread')
for C in [0, 2, 4]:
    for T in [120, 300, 600]:
        add_variant(f'SPR_leader_80_95_cushion>={C}_sec<={T}_tight', 'C_live_SPR_80_95',
                    sprtight[(sprtight['cushion'] >= C) & (sprtight['sec_remaining'] <= T)], 'spread')

res = pd.DataFrame(variants)
c_p = np.ones(len(res))
# BH across price variants (all families combined as one confirmatory family)
rej, qv = bh(res['p_game'].values, 0.10)
res['bh_q'] = qv
res['bh_pass'] = rej
res['bonf_pass'] = res['p_game'].values <= (0.10 / len(res))
print('\nprice variants:', len(res), 'BH passes:', int(res['bh_pass'].sum()))
pd.set_option('display.width', 240)
print(res[['label', 'n', 'games', 'hit', 'ask', 'edge_pp', 'roi_pre_pct', 'roi_post_pct', 'p_game', 'bh_q']].to_string(index=False))

os.makedirs(f'{HERE}/results', exist_ok=True)
res.to_json(f'{HERE}/results/price_discovery_variants.json', orient='records')

# Freeze price-rule candidates for holdout: all family B/C base + tight filters that are
# pre-specified in this scan and have discovery n>=50; evaluate all of them on holdout once.
price_freeze = []
for _, row in res.iterrows():
    if row['family'].startswith(('B_', 'C_')) and row['n'] > 0:
        price_freeze.append(dict(label=row['label'], family=row['family'], kind=row['kind'],
                                 discovery_n=int(row['n']), discovery_hit=float(row['hit']),
                                 discovery_ask=float(row['ask']), discovery_edge_pp=float(row['edge_pp'])))
json.dump({'created_for': 'GB200-021 NCAAB E_live_state',
           'frozen_before_holdout_scoring': True,
           'source': 'price_discovery.py discovery dates 2026-12-09..2026-12-27',
           'variants': price_freeze}, open(f'{HERE}/results/frozen_price_rules.json', 'w'), indent=1)
print('\nfrozen price rule candidates for holdout:', len(price_freeze))
