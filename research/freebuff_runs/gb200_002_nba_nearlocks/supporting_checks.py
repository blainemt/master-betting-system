#!/usr/bin/env python3
"""GB200-002 supporting checks: fs high-fair calibration, kalshi 85-95 coverage,
live-state NBA near-lock states. All NBA-only. Writes a separate ledger."""
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy import stats

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs/gb200_002_nba_nearlocks'

ledger = []

# ---------------- 1) fs_parlay_legs NBA descriptive (synthetic-guard labeled) ----------------
t = pq.read_table(
    ROOT / 'research/gb200_zero_miss/inputs/fs_parlay_legs.parquet',
    columns=['sport', 'season', 'date', 'market', 'ask', 'fair', 'hit', 'price_source'],
    filters=[('sport', '=', 'NBA')],
)
fs = t.to_pandas()

# Real-vig consensus_main coverage above high thresholds
cm = fs[fs['price_source'] == 'consensus_main']
fs_realvig = {}
for thr in (0.90, 0.95, 0.97, 0.98, 0.99):
    s = cm[cm['fair'] >= thr]
    fs_realvig[f'fair>={thr}'] = {
        'n': int(len(s)),
        'hit': None if len(s) == 0 else round(float(s['hit'].mean()), 6),
        'fair': None if len(s) == 0 else round(float(s['fair'].mean()), 6),
    }

# Synthetic zero-vig translated_main_fair: descriptive ONLY, no ROI/edge claim.
fs_synth = {}
for thr in (0.90, 0.95, 0.97, 0.98, 0.99):
    s = fs[(fs['price_source'] == 'translated_main_fair') & (fs['fair'] >= thr)]
    n = int(len(s))
    k = int(s['hit'].sum()) if n else 0
    hit = None if n == 0 else round(k / n, 6)
    fair = None if n == 0 else round(float(s['fair'].mean()), 6)
    ask = None if n == 0 else round(float(s['ask'].mean()), 6)
    mean_abs_ask_fair = None if n == 0 else round(float((s['ask'] - s['fair']).abs().mean()), 6)
    fs_synth[f'fair>={thr}'] = {
        'n': n, 'hit': hit, 'fair': fair, 'ask': ask,
        'mean_abs_ask_minus_fair': mean_abs_ask_fair,
        'seasons': s['season'].value_counts().to_dict() if n else {},
    }
    ledger.append({
        'family': 'fs_synthetic_descriptive',
        'sport': 'NBA',
        'rule': f'translated_main_fair >= {thr}',
        'n': n, 'hit': hit, 'fair': fair, 'ask': ask,
        'synthetic_zero_vig': True,
        'edge_claim_allowed': False,
        'note': 'fair==ask zero-vig translated rows; descriptive calibration only, no taker/maker ROI or EDGE claim',
    })

# Season-level fold check for fs synthetic fair>=0.97 (descriptive)
fs_synth_by_season = {}
for season, sub in fs[fs['price_source'] == 'translated_main_fair'].groupby('season'):
    s = sub[sub['fair'] >= 0.97]
    fs_synth_by_season[season] = {
        'n': int(len(s)),
        'hit': None if len(s) == 0 else round(float(s['hit'].mean()), 6),
        'fair': None if len(s) == 0 else round(float(s['fair'].mean()), 6),
    }

# ---------------- 2) Kalshi 85-95 coverage check ----------------
k = pd.read_csv(ROOT / 'research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz')
kn = k[k['sport'] == 'NBA']
kalshi_cov = {
    'nba_rows': int(len(kn)),
    'n_dates': int(kn['date'].nunique()),
    'date_min': str(kn['date'].min()),
    'date_max': str(kn['date'].max()),
    'ask_min': float(kn['ask'].min()),
    'ask_max': float(kn['ask'].max()),
    'rows_ask_ge_0.97': int((kn['ask'] >= 0.97).sum()),
    'rows_bid_ge_0.95': int((kn['bid'] >= 0.95).sum()),
    'note': 'pregame 85-95c universe only; does not cover 97-99c near-lock prices',
}

# ---------------- 3) live_states_preholdout NBA near-lock states ----------------
path = ROOT / 'research/gb200_zero_miss/inputs/live_states_preholdout.jsonl'
snaps = []
finals = {}
with open(path) as f:
    for line in f:
        r = json.loads(line)
        if r.get('league') != 'nba':
            continue
        eid = r.get('event_id')
        if r.get('is_final'):
            finals[eid] = (r.get('home_score'), r.get('away_score'))
        else:
            snaps.append(r)
print('NBA live snapshots (non-final):', len(snaps), 'NBA final events:', len(finals))

# event metadata: date/start
event_date = {}
for r in snaps:
    event_date.setdefault(r['event_id'], r.get('date'))
# include finals-only events
with open(path) as f:
    for line in f:
        r = json.loads(line)
        if r.get('league') == 'nba' and r.get('event_id') not in event_date:
            event_date[r['event_id']] = r.get('date')

# leader at snapshot and final outcome
rows = []
for r in snaps:
    eid = r['event_id']
    if eid not in finals:
        continue
    hs, aw = finals[eid]
    if hs is None or aw is None or hs == aw:
        continue
    m = r.get('margin_home')
    if m is None or m == 0:
        continue
    leader_home = m > 0
    final_home_win = hs > aw
    won = int(leader_home == final_home_win)
    rows.append({
        'event_id': eid,
        'date': r.get('date'),
        'period': r.get('period'),
        'sec_remaining': r.get('sec_remaining'),
        'abs_margin': abs(m),
        'leader_won': won,
    })
lv = pd.DataFrame(rows)
print('matched snapshot rows:', len(lv), 'events:', lv['event_id'].nunique(),
      'dates:', sorted(lv['date'].dropna().unique())[:3], '...')

live_ledger = []
for period_min in (4,):
    for sec in (60, 120, 180, 240, 300, 360):
        for margin in (8, 10, 12, 15):
            sub = lv[(lv['period'].fillna(0) >= period_min) &
                     (lv['sec_remaining'].fillna(9999) <= sec) &
                     (lv['abs_margin'] >= margin)]
            n = int(len(sub))
            if n == 0:
                continue
            hit = float(sub['leader_won'].mean())
            ne = int(sub['event_id'].nunique())
            # cluster by event_id for hit > 0.97 test? report Wilson + event clusters
            z = 1.959963984540054
            p = hit
            den = 1 + z * z / n
            ctr = (p + z * z / (2 * n)) / den
            half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
            rec = {
                'family': 'live_state_nba',
                'sport': 'NBA',
                'rule': f'period>=4 & sec<=%d & abs_margin>=%d' % (sec, margin),
                'n_snapshots': n, 'n_events': ne,
                'leader_win_rate': round(hit, 6),
                'wilson_lo': round(max(0.0, ctr - half), 6),
                'wilson_hi': round(min(1.0, ctr + half), 6),
                'meets_97pct_observed': bool(hit >= 0.97 and n >= 20),
                'note': 'state-level win rate; no leg-level live score join available',
            }
            live_ledger.append(rec)
            ledger.append(rec)

# Also late-game states for period>=3 (end of Q3) margin big
for sec in (60, 120):
    for margin in (18, 22, 26):
        sub = lv[(lv['period'].fillna(0) >= 3) &
                 (lv['sec_remaining'].fillna(9999) <= sec) &
                 (lv['abs_margin'] >= margin)]
        n = int(len(sub))
        if n == 0:
            continue
        hit = float(sub['leader_won'].mean())
        ne = int(sub['event_id'].nunique())
        rec = {
            'family': 'live_state_nba',
            'sport': 'NBA',
            'rule': f'period>=3 & sec<=%d & abs_margin>=%d' % (sec, margin),
            'n_snapshots': n, 'n_events': ne,
            'leader_win_rate': round(hit, 6),
            'meets_97pct_observed': bool(hit >= 0.97 and n >= 20),
            'note': 'state-level win rate; no leg-level live score join available',
        }
        live_ledger.append(rec)
        ledger.append(rec)

# counts of NBA events per slate in a representative near-lock state (Q4/OT <=120s, margin>=12)
ref_state = lv[(lv['period'].fillna(0) >= 4) & (lv['sec_remaining'].fillna(9999) <= 120) & (lv['abs_margin'] >= 12)]
live_per_slate = ref_state.groupby('date')['event_id'].nunique().to_dict() if len(ref_state) else {}
live_summary = {
    'matched_snapshots': int(len(lv)),
    'matched_events': int(lv['event_id'].nunique()),
    'date_min': str(lv['date'].min()),
    'date_max': str(lv['date'].max()),
    'top_states': sorted(live_ledger, key=lambda x: (x['n_snapshots'], x['leader_win_rate']), reverse=True)[:15],
    'ref_state_definition': 'period>=4 & sec_remaining<=120 & abs_margin>=12',
    'ref_state_n_events_by_slate': {str(k): int(v) for k, v in live_per_slate.items()},
}

with open(OUT / 'supporting_ledger.jsonl', 'w') as f:
    for r in ledger:
        f.write(json.dumps(r, default=str) + '\n')

summary = {
    'fs_realvig_consensus_main': fs_realvig,
    'fs_synthetic_translated_main_fair_DESCRIPTIVE_ONLY': fs_synth,
    'fs_synthetic_fair>=0.97_by_season': fs_synth_by_season,
    'kalshi_85_95_nba_coverage': kalshi_cov,
    'live_states_nba': live_summary,
    'supporting_variant_count': len(ledger),
    'fs_synthetic_variant_count': sum(1 for r in ledger if r['family'] == 'fs_synthetic_descriptive'),
    'live_state_variant_count': sum(1 for r in ledger if r['family'] == 'live_state_nba'),
}
with open(OUT / 'supporting_summary.json', 'w') as f:
    json.dump(summary, f, indent=1, default=str)

print('fs consensus_main high-fair:', fs_realvig)
print('fs synthetic (descriptive only):')
for kk, v in fs_synth.items():
    print(' ', kk, v)
print('fs synthetic fair>=0.97 by season:', fs_synth_by_season)
print('kalshi coverage:', kalshi_cov)
print('live states matched:', live_summary['matched_snapshots'], 'events', live_summary['matched_events'])
print('live top states:')
for r in live_summary['top_states']:
    print(' ', r['rule'], 'snaps', r['n_snapshots'], 'events', r['n_events'], 'win', r['leader_win_rate'])
print('supporting variants:', len(ledger))
