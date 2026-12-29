#!/usr/bin/env python3
"""Reconcile a saved exposed ticket snapshot and an unpriced clock replay."""
import csv
import gzip
import hashlib
import json
import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from real_kalshi_leg_loader import brier_model_vs_price

HERE = Path(__file__).resolve().parent
source = Path('/workspace/scratch/blindspots_2026-12-01/p4/exp66_D.pkl')
df = pd.read_pickle(source)
rows, origins = [], {'ask': 0, 'price': 0, 'asknow': 0}
for record in df.to_dict('records'):
    p, hit = record['p'], record['hit']
    if pd.isna(p) or not 0 < p < 1 or hit not in (0, 1):
        continue
    for key in origins:
        v = record[key]
        if not pd.isna(v) and 0 < v < 1:
            origins[key] += 1
            rows.append(dict(p=float(p), hit=int(hit), price_used=float(v),
                             game=record['game'], ticker=record['ticker'],
                             ticket=record['ticket']))
            break
result = brier_model_vs_price(rows, seed=4, draws=2000)
delta = sum((r['p']-r['hit'])**2 - (r['price_used']-r['hit'])**2 for r in rows) / len(rows)
assert abs(result['diff'] - delta) < 1e-14
assert result['n'] == sum(origins.values())

base = ROOT / 'research/model_continuous'
path = base / 'round_158/corrected_rows.csv.gz'
prior = json.loads((base / 'round_158/corrected_results.json').read_text())
games, n, bri, ll = set(), 0, 0., 0.
with gzip.open(path, 'rt', newline='') as f:
    for r in csv.DictReader(f):
        y, p0, p1 = int(r['y']), float(r['p_ignore']), float(r['p_clock'])
        assert y in (0, 1) and 0 <= p0 <= 1 and 0 <= p1 <= 1
        def loss(p):
            p = min(.999, max(.001, p))
            return -y * math.log(p) - (1-y) * math.log1p(-p)
        bri += (p1-y)**2 - (p0-y)**2
        ll += loss(p1)-loss(p0)
        n += 1
        games.add(r['gid'])
assert n == prior['overall']['n'] and len(games) == prior['overall']['games']
assert abs(bri/n-prior['overall']['brier_clock_minus_ignore']) < 1e-10
assert abs(ll/n-prior['overall']['ll_clock_minus_ignore']) < 1e-10
assert prior['n_ask'] == 0
out = {
    'source': str(source), 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
    'saved_rows': len(df), 'price_origin': origins, 'ticket_reproduction': result,
    'independent_brier_difference': delta,
    'clock': {'source_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
              'snapshots': n, 'games': len(games), 'timed_asks': prior['n_ask'],
              'brier_difference': bri/n, 'logloss_difference': ll/n},
}
(HERE / 'results.json').write_text(json.dumps(out, indent=2) + '\n')
print(json.dumps(out, indent=2))
