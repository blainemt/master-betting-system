"""Game-cluster ratio bootstrap for round 138; input provenance is external.

Not a collector or eligibility gate. Caller must establish all preregistered
source, schedule, quote, contract, forecast and settlement requirements.
"""
from collections import defaultdict
from random import Random
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location('round_138_scoring', Path(__file__).resolve().parent.parent / 'round_138' / 'scoring.py')
_scoring = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_scoring)


def percentile(values, q):
    values = sorted(values)
    t = (len(values) - 1) * q
    i = int(t)
    return values[i] + (values[min(i + 1, len(values) - 1)] - values[i]) * (t - i)


def roi_intervals(rows, seed=138, draws=2000):
    if not isinstance(draws, int) or draws < 1:
        raise ValueError('positive integer draws required')
    groups = defaultdict(list)
    tickers = set()
    for row in rows:
        ticker = row.get('ticker')
        if ticker in tickers:
            raise ValueError('duplicate ticker across games')
        tickers.add(ticker)
        values = _scoring.score(row)
        groups[row['game']].append(values)
    if len(groups) < 2:
        raise ValueError('at least two games required; more needed for credible inference')
    games = [groups[k] for k in sorted(groups)]
    summary = {}
    for direction in ('follow', 'fade'):
        aggregates = []
        for game in games:
            cases = [case[direction] for case in game]
            aggregates.append((sum(x['net'] for x in cases), sum(x['ask'] for x in cases),
                               sum(x['stressed_net'] for x in cases), sum(x['ask'] + .01 for x in cases)))
        total = [sum(g[i] for g in aggregates) for i in range(4)]
        if total[1] <= 0 or total[3] <= 0:
            raise ValueError('nonpositive total cost')
        rng = Random(seed)
        original, stressed = [], []
        for _ in range(draws):
            sampled = [aggregates[rng.randrange(len(games))] for _ in games]
            c, sc = sum(g[1] for g in sampled), sum(g[3] for g in sampled)
            if c <= 0 or sc <= 0:
                raise ValueError('nonpositive bootstrap cost')
            original.append(sum(g[0] for g in sampled) / c)
            stressed.append(sum(g[2] for g in sampled) / sc)
        summary[direction] = {'roi': total[0] / total[1],
                              'roi_ci95': [percentile(original, .025), percentile(original, .975)],
                              'stressed_roi': total[2] / total[3],
                              'stressed_roi_ci95': [percentile(stressed, .025), percentile(stressed, .975)]}
    return {'games': len(games), 'contracts': len(tickers), 'draws': draws, 'seed': seed, 'directions': summary}
