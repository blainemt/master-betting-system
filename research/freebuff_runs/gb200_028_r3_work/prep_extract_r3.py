#!/usr/bin/env python3
"""GB200-028-R3 prep: compact NFL-only derived inputs for Runpod offload.

Reads only derived research extracts (read-only). Writes compact NFL extracts into
this work dir's inputs/ folder. No DB access, no writes outside this work dir.
"""
import json
from pathlib import Path
import pandas as pd

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/gb200_028_r3_work'
IN = WORK / 'inputs'
IN.mkdir(parents=True, exist_ok=True)
SRC = ROOT / 'research/gb200_zero_miss/inputs'

# 1) FS historical NFL (main + alt)
fs = pd.read_parquet(SRC / 'fs_parlay_legs.parquet',
                     filters=[('sport', '=', 'NFL')],
                     columns=['season', 'date', 'gid', 'player_key', 'market', 'side',
                              'line', 'alt_dist', 'ask', 'fair', 'hit',
                              'f_is_qb', 'f_is_rb', 'f_is_wr', 'f_is_te'])
fs.to_csv(IN / 'fs_nfl.csv.gz', index=False)
print('fs_nfl', fs.shape)

# 2) Kalshi 85-95 NFL
k = pd.read_csv(SRC / 'kalshi_legs_85_95.csv.gz')
kn = k[k.sport == 'NFL'].copy()
kn.to_csv(IN / 'kalshi_nfl.csv.gz', index=False)
print('kalshi_nfl', kn.shape)

# 3) real_distinct NFL
r = pd.read_parquet(SRC / 'real_distinct_legs.parquet',
                    filters=[('sport', '=', 'nfl')])
r.to_csv(IN / 'real_distinct_nfl.csv.gz', index=False)
print('real_distinct_nfl', r.shape)

# 4) real_legs_preholdout NFL
pre = []
with open(SRC / 'real_legs_preholdout.jsonl') as f:
    for line in f:
        d = json.loads(line)
        if str(d.get('sport', '')).lower() == 'nfl':
            pre.append(d)
with open(IN / 'preholdout_nfl.jsonl', 'w') as f:
    for d in pre:
        f.write(json.dumps(d) + '\n')
print('preholdout_nfl', len(pre))

# 5) real_kalshi_combos NFL receipts with posted_mult and >=2 dict legs
KEEP_REC = ['id', 'rfq_id', 'tag', 'source', 'placed_at', 'slate_date', 'ts_pt',
            'posted_mult', 'quoted_mult', 'payout', 'max_payout', 'contracts',
            'cost', 'stake', 'fee', 'fees', 'yes_price', 'fills']
KEEP_LEG = ['ticker', 'market_ticker', 'event_ticker', 'game_key', 'game', 'event',
            'sport', 'series', 'side', 'player', 'name', 'player_name',
            'side_ask', 'yes_ask', 'ask', 'live_ask', 'price', 'yes_bid',
            'side_bid', 'no_ask']


def leg_sport(l):
    s = str(l.get('sport') or '').lower()
    if s:
        return s
    t = str(l.get('ticker') or l.get('market_ticker') or l.get('event_ticker') or '').upper()
    return 'nfl' if 'NFL' in t else 'other'


recs = []
with open(ROOT / 'data/real_kalshi_combos.jsonl') as f:
    for line in f:
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get('row_type') == 'leg_grades':
            continue
        if d.get('posted_mult') is None:
            continue
        legs = d.get('legs')
        if not isinstance(legs, list):
            continue
        legs = [l for l in legs if isinstance(l, dict)]
        if len(legs) < 2:
            continue
        sp = [leg_sport(l) for l in legs]
        if 'nfl' not in sp:
            continue
        rec = {k_: d.get(k_) for k_ in KEEP_REC if k_ in d}
        rec['legs'] = [{k_: l.get(k_) for k_ in KEEP_LEG if l.get(k_) is not None} for l in legs]
        recs.append(rec)
with open(IN / 'receipts_nfl.json', 'w') as f:
    json.dump(recs, f)
print('receipts_nfl', len(recs))

# summary sizes
for p in sorted(IN.iterdir()):
    print(p.name, round(p.stat().st_size / 1e6, 3), 'MB')
