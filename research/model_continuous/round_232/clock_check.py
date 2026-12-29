#!/usr/bin/env python3
import csv
import datetime
import gzip
import hashlib
import json
import math
from pathlib import Path

base = Path('research/model_continuous')
source = base / 'round_158/corrected_rows.csv.gz'
prior = json.loads((base / 'round_158/corrected_results.json').read_text())
games = set()
brier = logloss = n = 0
with gzip.open(source, 'rt', newline='') as file:
    for row in csv.DictReader(file):
        y = int(row['y'])
        ignore, clock = float(row['p_ignore']), float(row['p_clock'])
        assert y in (0, 1) and 0 <= ignore <= 1 and 0 <= clock <= 1
        def loss(p):
            p = max(.001, min(.999, p))
            return -y * math.log(p) - (1-y) * math.log1p(-p)
        brier += (clock-y)**2 - (ignore-y)**2
        logloss += loss(clock) - loss(ignore)
        games.add(row['gid'])
        n += 1
assert n == prior['overall']['n'] and len(games) == prior['overall']['games']
assert abs(brier/n - prior['overall']['brier_clock_minus_ignore']) < 1e-10
assert abs(logloss/n - prior['overall']['ll_clock_minus_ignore']) < 1e-10
assert prior['n_ask'] == 0
out = {'checked_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
       'source': str(source), 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
       'snapshots': n, 'games': len(games), 'timed_live_asks': prior['n_ask'],
       'brier_clock_minus_ignore': brier/n, 'logloss_clock_minus_ignore': logloss/n,
       'current_6_grades_sha256': hashlib.sha256(Path('research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6/grades.jsonl').read_bytes()).hexdigest()}
(base / 'round_232/clock_check.json').write_text(json.dumps(out, indent=2)+'\n')
print(json.dumps(out, indent=2))
