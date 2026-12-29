"""Exact two-game synthetic ROI bootstrap demonstration; no external input."""
from itertools import product
import json


def quantile(xs, q):
    xs = sorted(xs)
    t = (len(xs) - 1) * q
    i = int(t)
    return xs[i] + (xs[min(i + 1, len(xs) - 1)] - xs[i]) * (t - i)


def audit(asks, hits, stress=0):
    # Each game has two identical contracts, each sampled with its whole game.
    clusters = [[(ask + stress, hit)] * 2 for ask, hit in zip(asks, hits)]
    fixed_avg = sum(a for c in clusters for a, _ in c) / 4
    out = []
    for ids in product(range(2), repeat=2):
        rows = [r for i in ids for r in clusters[i]]
        cost = sum(a for a, _ in rows)
        net = sum(y - a - .07 * a * (1-a) for a, y in rows)
        out.append({'games': list(ids), 'cost': cost, 'net': net,
                    'ratio': net / cost,
                    'fixed_denominator': (net / len(rows)) / fixed_avg})
    return {'resamples': out,
            'roi_ci95': [quantile([x['ratio'] for x in out], q) for q in (.025, .975)],
            'fixed_denominator_ci95': [quantile([x['fixed_denominator'] for x in out], q) for q in (.025, .975)]}


if __name__ == '__main__':
    cases = {'unequal_cost': [.2, .8], 'equal_cost': [.5, .5]}
    result = {name: {'original': audit(asks, [0, 1]),
                     'plus_one_cent': audit(asks, [0, 1], .01)}
              for name, asks in cases.items()}
    print(json.dumps(result, indent=2, sort_keys=True))
