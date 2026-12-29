#!/usr/bin/env python3
"""Exp 153 part E = IDEA-188: identical-leg-set RFQ requotes, later vs earlier best quote (quote-only, Ideas run56 quotes_norm, read-only)."""
import os, json, collections, numpy as np, datetime as dt
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
Q = [q for q in json.load(open(os.path.join(R, 'research/ideas/run56_precheck/quotes_norm.json'))) if q['legs'] and q['best_mult'] and q['ts']]
g = collections.defaultdict(list)
for q in Q: g[frozenset(l[0] + '|' + str(l[1]) for l in q['legs'])].append(q)
pairs = []
for v in g.values():
    v = sorted(v, key=lambda q: q['ts'])
    for a, b in zip(v, v[1:]):
        lag = (dt.datetime.fromisoformat(b['ts']) - dt.datetime.fromisoformat(a['ts'])).total_seconds() / 60
        pairs.append(dict(ratio=b['best_mult'] / a['best_mult'], lag_min=lag, day=a['ts'][:10], n=len(a['legs'])))
r = np.array([p['ratio'] for p in pairs])
OUT = dict(n_pairs=len(pairs), days=dict(collections.Counter(p['day'] for p in pairs)), later_better=int((r > 1.0001).sum()), equal=int((abs(r - 1) <= 1e-4).sum()),
           later_worse=int((r < 0.9999).sum()), median_ratio=round(float(np.median(r)), 4) if len(r) else None,
           mean_log_ratio=round(float(np.mean(np.log(r))), 4) if len(r) else None, median_lag_min=round(float(np.median([p['lag_min'] for p in pairs])), 1) if pairs else None)
json.dump(OUT, open(os.path.join(H, 'exp153_idea188_results.json'), 'w'), indent=1); print(OUT)
