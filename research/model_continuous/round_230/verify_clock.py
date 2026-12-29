#!/usr/bin/env python3
"""Recheck the existing unpriced clock replay; do not access ticket settlements."""
import csv, gzip, hashlib, json, math
from pathlib import Path
root = Path('research/model_continuous')
p = root / 'round_158/corrected_rows.csv.gz'
old = json.loads((root / 'round_158/corrected_results.json').read_text())
n = brier = ll = 0
games = set()
with gzip.open(p, 'rt', newline='') as f:
    for r in csv.DictReader(f):
        y, a, b = int(r['y']), float(r['p_ignore']), float(r['p_clock'])
        assert y in (0, 1) and 0 <= a <= 1 and 0 <= b <= 1
        def loss(x):
            x = max(.001, min(.999, x))
            return -y * math.log(x) - (1-y) * math.log1p(-x)
        brier += (b-y)**2 - (a-y)**2
        ll += loss(b)-loss(a)
        games.add(r['gid']); n += 1
assert n == old['overall']['n'] and len(games) == old['overall']['games'] and old['n_ask'] == 0
assert abs(brier/n-old['overall']['brier_clock_minus_ignore']) < 1e-10
assert abs(ll/n-old['overall']['ll_clock_minus_ignore']) < 1e-10
out = dict(snapshots=n, games=len(games), timed_live_asks=0, brier_clock_minus_ignore=brier/n,
           logloss_clock_minus_ignore=ll/n, sha256=hashlib.sha256(p.read_bytes()).hexdigest())
(root/'round_230/clock_check.json').write_text(json.dumps(out, indent=2)+'\n')
print(json.dumps(out, indent=2))
