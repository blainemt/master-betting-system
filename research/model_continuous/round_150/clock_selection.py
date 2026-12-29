#!/usr/bin/env python3
"""Sensitivity of the already-scored, unpriced replay to Q1 event-ID evidence."""
import collections, csv, datetime, gzip, json, math
from pathlib import Path
import numpy as np

root = Path('research/model_continuous')
source = root / 'round_125/live_clock_rows.csv.gz'
players = collections.defaultdict(set)
with gzip.open(source, 'rt', newline='') as f:
    for r in csv.DictReader(f):
        players[r['gid']].add(r['pid'])
eligible = set()
late = set()
for gid, ids in players.items():
    plays = json.loads((Path('data/nba_factors/summary_slim') / (gid + '.json')).read_text())['plays']
    end = next(i for i, e in enumerate(plays) if e.get('p') == 1 and e.get('t') == 'End Period')
    prefix = {str(pid) for e in plays[:end + 1] for pid in (e.get('ath') or [])}
    first = {}
    for i, e in enumerate(plays):
        for pid in e.get('ath') or []:
            first.setdefault(str(pid), i)
    for pid in ids:
        assert pid in first
        assert (pid in prefix) == (first[pid] <= end)
        (eligible if pid in prefix else late).add((gid, pid))
assert len(eligible) == 22260 and len(late) == 3786
assert len(players) == 1232
# Each list is per game, so both total and bootstrap calculations retain game clusters.
data = {name: collections.defaultdict(lambda: {'b': [], 'l': [], 'hits': 0, 'dates': set(), 'players': set()}) for name in ('all', 'q1_id')}
with gzip.open(source, 'rt', newline='') as f:
    for r in csv.DictReader(f):
        key = (r['gid'], r['pid']); assert key in eligible or key in late
        y = int(r['y']); pi = float(r['p_ignore']); pc = float(r['p_clock'])
        assert y in (0, 1) and 0 <= pi <= 1 and 0 <= pc <= 1
        b = (pc-y)**2-(pi-y)**2
        ci = min(.999, max(.001, pi)); cc = min(.999, max(.001, pc))
        ll = (-math.log(cc if y else 1-cc)) - (-math.log(ci if y else 1-ci))
        for name in (('all', 'q1_id') if key in eligible else ('all',)):
            v = data[name][r['gid']]; v['b'].append(b); v['l'].append(ll); v['hits'] += y; v['dates'].add(r['date']); v['players'].add(key)

def summarize(groups, seed):
    games = sorted(groups); bs = np.array([math.fsum(groups[g]['b']) for g in games]); ls = np.array([math.fsum(groups[g]['l']) for g in games]); ns = np.array([len(groups[g]['b']) for g in games])
    n = int(ns.sum()); b = math.fsum(bs) / n; ll = math.fsum(ls) / n
    # Independent direct row summation checks the grouped arithmetic.
    assert abs(b - math.fsum(x for g in games for x in groups[g]['b']) / n) < 1e-14
    assert abs(ll - math.fsum(x for g in games for x in groups[g]['l']) / n) < 1e-14
    rng = np.random.default_rng(seed); draws = np.empty((2000, 2))
    for i in range(2000):
        ix = rng.integers(0, len(games), len(games)); draws[i] = [bs[ix].sum()/ns[ix].sum(), ls[ix].sum()/ns[ix].sum()]
    return {'n': n, 'games': len(games), 'dates': len(set().union(*(groups[g]['dates'] for g in games))), 'player_games': len(set().union(*(groups[g]['players'] for g in games))), 'hits': sum(groups[g]['hits'] for g in games), 'brier_clock_minus_ignore': b, 'll_clock_minus_ignore': ll, 'game_bootstrap_95_brier': np.quantile(draws[:,0], [.025,.975]).tolist(), 'game_bootstrap_95_ll': np.quantile(draws[:,1], [.025,.975]).tolist()}
out = {'checked_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(), 'all':summarize(data['all'], 150), 'q1_id':summarize(data['q1_id'], 150), 'excluded_player_games':len(late), 'n_ask':0, 'bootstrap_draws':2000, 'bootstrap_seed':150, 'note':'Previously exposed historical replay; no authentic live receipt or live ask. Subset remains conditioned on final participation and final-stat reconciliation; event IDs do not prove on-floor status.'}
assert out['all']['n'] == 484280 and out['all']['player_games'] == 26046
(root/'round_150/clock_selection.json').write_text(json.dumps(out, indent=2)+'\n')
print(json.dumps(out, indent=2))
