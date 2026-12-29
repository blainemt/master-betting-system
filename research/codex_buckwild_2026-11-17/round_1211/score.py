#!/usr/bin/env python3
"""Exposed chronological fourth-down tendency test; no new cohorts."""
import hashlib
import json
import math
from collections import Counter
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PATHS = {'rows': ROOT / 'research/model_continuous/round_201/rows.jsonl', 'protocol': HERE / 'PREREG.md'}
rows = [json.loads(line) for line in PATHS['rows'].read_text().splitlines() if line]
assert len(rows) == 94 and all(r['game_date'] <= '2026-11-27' for r in rows)
assert len({(r['ticket_date_pt'], r['ticker'], r['side']) for r in rows}) == len(rows)
selected = []
excluded = Counter()
for row in rows:
    r = dict(row)
    try:
        n = int(r['prior_decisions']); a = int(r['prior_aggressive'])
        assert n >= 1 and 0 <= a <= n and len(r['decision_keys']) == n and len(set(r['decision_keys'])) == n
        assert math.isclose(r['tendency'], (a+1)/(n+2), abs_tol=1e-12)
        assert all(math.isfinite(r[k]) for k in ('p', 'ask', 'tendency'))
        assert 0 <= r['p'] <= 1 and 0 < r['ask'] < 1 and r['hit'] in (0,1)
        assert r['event'] and r['game_date'] and r['side'] in ('yes','no')
    except (KeyError, ValueError, TypeError, AssertionError):
        excluded['invalid_row'] += 1
        continue
    r['x'] = r['tendency'] - .5
    selected.append(r)
train = [r for r in selected if r['game_date'] <= '2026-11-22']
test = [r for r in selected if '2026-11-25' <= r['game_date'] <= '2026-11-27']
assert test and train and max(r['game_date'] for r in train) < min(r['game_date'] for r in test)
assert len({r['hit'] for r in train}) == 2 and len({r['x'] for r in train}) > 1

def fit(candidate):
    x = np.array([[1., r['x']] if candidate else [1.] for r in train])
    y = np.array([r['hit'] for r in train])
    offset = logit(np.clip([r['p'] for r in train], .001, .999))
    def objective(b):
        z = offset + x @ b
        return float(np.logaddexp(0, z).sum() - y @ z + 5 * (b @ b)), x.T @ (expit(z) - y) + 10*b
    fit_result = minimize(objective, np.zeros(x.shape[1]), jac=True, method='BFGS', options={'gtol': 1e-9})
    gradient = float(np.max(np.abs(objective(fit_result.x)[1])))
    assert gradient < 1e-6, gradient
    return fit_result.x, gradient

control, grad_control = fit(False)
candidate, grad_candidate = fit(True)
for r in test:
    offset = logit(np.clip(r['p'], .001, .999))
    r['control'] = float(expit(offset + control[0]))
    r['candidate'] = float(expit(offset + candidate[0] + candidate[1] * r['x']))

def losses(prob, y):
    prob = np.clip(np.asarray(prob), .001, .999)
    return (prob-y)**2, -y*np.log(prob)-(1-y)*np.log1p(-prob)

def interval(values, clusters):
    ids, ix = np.unique(clusters, return_inverse=True)
    if len(ids) < 2:
        return None
    sums, counts = np.bincount(ix, weights=values), np.bincount(ix)
    rng = np.random.default_rng(1210)
    draws = rng.integers(0, len(ids), (5000, len(ids)))
    return np.quantile(sums[draws].sum(axis=1)/counts[draws].sum(axis=1), [.025, .975]).tolist()

def summarize(group, intervals=False):
    if not group:
        return {'n': 0}
    y = np.array([r['hit'] for r in group]); ask = np.array([r['ask'] for r in group])
    out = {'n': len(group), 'games': len({r['event'] for r in group}),
           'dates': len({r['game_date'] for r in group}), 'wins': int(y.sum()),
           'hit': float(y.mean()), 'models': {}}
    for label, key in [('raw', 'p'), ('ask', 'ask'), ('control', 'control'), ('candidate', 'candidate')]:
        p = np.array([r[key] for r in group]); b, ll = losses(p, y)
        out['models'][label] = {'mean': float(p.mean()), 'hit_minus_p': float((y-p).mean()),
                                'brier': float(b.mean()), 'logloss': float(ll.mean())}
    if intervals:
        bc, lc = losses([r['candidate'] for r in group], y)
        for name in ('ask', 'control'):
            bb, lb = losses([r[name] for r in group], y)
            out['candidate_minus_'+name] = {'brier': float((bc-bb).mean()), 'logloss': float((lc-lb).mean()),
                'brier_game_ci95': interval(bc-bb, [r['event'] for r in group]),
                'brier_date_ci95': interval(bc-bb, [r['game_date'] for r in group]),
                'logloss_game_ci95': interval(lc-lb, [r['event'] for r in group]),
                'logloss_date_ci95': interval(lc-lb, [r['game_date'] for r in group])}
    fee = np.ceil(100*.07*ask*(1-ask)-1e-12)/100
    cost = ask+fee
    out['paper'] = {'net': float((y-cost).sum()), 'cost': float(cost.sum()), 'roi': float((y-cost).sum()/cost.sum())}
    mask = ask+.01 < 1
    if mask.any():
        q = ask[mask]+.01; c = q+np.ceil(100*.07*q*(1-q)-1e-12)/100
        out['paper']['plus_1c'] = {'n': int(mask.sum()), 'net': float((y[mask]-c).sum()), 'cost': float(c.sum()), 'roi': float((y[mask]-c).sum()/c.sum())}
    return out

result = {'hashes': {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in PATHS.items()},
    'input_n': len(rows), 'exclusions': dict(excluded), 'training': {'n': len(train),
    'games': len({r['event'] for r in train}), 'dates': sorted({r['game_date'] for r in train}),
    'wins': sum(r['hit'] for r in train), 'x_counts': dict(Counter(str(round(r['x'], 6)) for r in train))},
    'test_x_counts': dict(Counter(str(round(r['x'], 6)) for r in test)),
    'coefficients': {'control': control.tolist(), 'candidate': candidate.tolist()},
    'max_abs_gradient': {'control': grad_control, 'candidate': grad_candidate},
    'test': summarize(test, True), 'buckets': {}, 'markets': {}}
for name, lo, hi in [('70_to_80', .7, .8), ('80_to_90', .8, .9), ('70_to_90', .7, .9), ('90_plus', .9, 1.00001)]:
    result['buckets'][name] = summarize([r for r in test if lo <= r['p'] < hi])
for prefix in ('KXNFLRECYDS', 'KXNFLRSHYDS', 'KXNFLREC'):
    result['markets'][prefix] = summarize([r for r in test if r['ticker'].split('-')[0] == prefix])
(HERE/'results.json').write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+'\n')
print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
