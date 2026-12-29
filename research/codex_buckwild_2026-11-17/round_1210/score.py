#!/usr/bin/env python3
"""Exposed chronological NFL recent-form test on published R199 rows."""
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PATHS = {
    'rows': ROOT / 'research/model_continuous/round_199/rows.jsonl',
    'games': ROOT / 'data/_guardian_backfill/2026-11-30_allsports/nfl/games.csv',
    'stats': ROOT / 'data/_guardian_backfill/2026-11-30_allsports/nfl/stats_player_week_2026.csv',
    'protocol': HERE / 'PREREG.md',
}
rows = [json.loads(line) for line in PATHS['rows'].read_text().splitlines() if line]
assert len(rows) == 94 and all(r['game_date'] <= '2026-11-27' for r in rows)
assert len({(r['ticket_date_pt'], r['ticker'], r['side']) for r in rows}) == len(rows)
game_ids = {g for r in rows for g in r['prior_games']}
games = defaultdict(list)
with PATHS['games'].open(newline='') as f:
    for g in csv.DictReader(f):
        if g['game_id'] in game_ids:
            games[g['game_id']].append(g)
keys = {(g, r['player_id']) for r in rows for g in r['prior_games']}
stats = defaultdict(list)
with PATHS['stats'].open(newline='') as f:
    for record in csv.DictReader(f):
        key = (record['game_id'], record['player_id'])
        if key in keys:
            stats[key].append(record)

excluded = Counter()
selected = []
columns = {'KXNFLRECYDS': 'receiving_yards', 'KXNFLRSHYDS': 'rushing_yards', 'KXNFLREC': 'receptions'}
for r in rows:
    parts = r['ticker'].split('-')
    if len(parts) != 4 or parts[0] not in columns or not parts[-1].isdigit() or r['side'] not in ('yes', 'no'):
        excluded['invalid_ticker_or_side'] += 1
        continue
    assert len(r['prior_games']) == 3 and len(set(r['prior_games'])) == 3
    valid_games = all(len(games[g]) == 1 and games[g][0]['gameday'] < r['game_date'] and
                      r['team'] in (games[g][0]['home_team'], games[g][0]['away_team']) for g in r['prior_games'])
    if not valid_games:
        excluded['missing_or_invalid_prior_game'] += 1
        continue
    if any(len(stats[(g, r['player_id'])]) != 1 for g in r['prior_games']):
        excluded['missing_or_duplicate_player_game'] += 1
        continue
    if any(stats[(g, r['player_id'])][0]['team'] != r['team'] or
           stats[(g, r['player_id'])][0]['season'] != '2026' or
           stats[(g, r['player_id'])][0]['season_type'] != 'REG' for g in r['prior_games']):
        excluded['invalid_player_game_team_or_season'] += 1
        continue
    try:
        values = [float(stats[(g, r['player_id'])][0][columns[parts[0]]]) for g in r['prior_games']]
        if not all(math.isfinite(v) for v in values):
            raise ValueError('nonfinite')
    except (ValueError, TypeError, KeyError):
        excluded['missing_stat'] += 1
        continue
    assert 0 <= r['p'] <= 1 and 0 < r['ask'] < 1 and r['hit'] in (0, 1)
    k = sum(v >= int(parts[-1]) for v in values)
    r['x'] = (2*k/3-1) * (1 if r['side'] == 'yes' else -1)
    selected.append(r)
assert len(selected) + sum(excluded.values()) == len(rows)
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
for prefix in columns:
    result['markets'][prefix] = summarize([r for r in test if r['ticker'].split('-')[0] == prefix])
(HERE/'results.json').write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+'\n')
print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
