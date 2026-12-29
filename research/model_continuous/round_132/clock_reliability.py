#!/usr/bin/env python3
"""Reliability of fixed, already-scored clock states; game bootstrap, no new prices."""
import collections, csv, gzip, json
from pathlib import Path
import numpy as np

source = Path('research/model_continuous/round_125/live_clock_rows.csv.gz')
groups = collections.defaultdict(lambda: np.zeros(4, dtype=float))
with gzip.open(source, 'rt', newline='') as f:
    for r in csv.DictReader(f):
        y, p, q = int(r['y']), float(r['p_clock']), float(r['p_ignore'])
        x = groups[(r['bucket'], r['gid'])]
        x += [1, y, p, q]
rng = np.random.default_rng(132)
out = {}
for bucket in ('Q1', 'Q2', 'Q3', 'Q4_last6'):
    vals = np.array([v for (b, _), v in sorted(groups.items()) if b == bucket])
    n, hits, clock, ignore = vals.sum(axis=0)
    idx = rng.integers(0, len(vals), size=(2000, len(vals)))
    # Difference of p-minus-hit biases equals p_clock minus p_ignore.
    diffs = vals[:, 2] - vals[:, 3]
    draws = diffs[idx].sum(axis=1) / vals[:, 0][idx].sum(axis=1)
    out[bucket] = {'n': int(n), 'games': len(vals), 'hits': int(hits),
        'mean_clock': clock/n, 'mean_ignore': ignore/n, 'hit_rate': hits/n,
        'clock_minus_hit': (clock-hits)/n, 'ignore_minus_hit': (ignore-hits)/n,
        'paired_bias_difference': (clock-ignore)/n,
        'game_bootstrap_95_paired_bias_difference': np.quantile(draws, [.025, .975]).tolist()}
result={'source':str(source), 'scope':'Previously scored exposed historical replay; no new snapshots or synchronized Kalshi asks; Q4 is first event at or below six minutes left.', 'seed':132, 'draws':2000, 'new_scored_snapshots':0, 'new_timed_live_ask_comparisons':0, 'buckets':out}
Path('research/model_continuous/round_132/clock_reliability.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
