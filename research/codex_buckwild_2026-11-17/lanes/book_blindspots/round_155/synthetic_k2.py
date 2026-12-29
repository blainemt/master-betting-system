"""Fabricated-only K2 reference. No input files, external connections, or venue client."""
import math
import unittest
from collections import defaultdict


def fee(p, rounded):
    raw = 0.07 * p * (1 - p)
    return math.ceil(100 * raw - 1e-9) / 100 if rounded else raw


def score(rows, side, rounded=True, stress=0.0):
    if side not in ('yes', 'no') or stress not in (0.0, 0.01):
        raise ValueError('unsupported side or stress')
    groups = defaultdict(list)
    hits = []
    asks = []
    costs = []
    for row in rows:
        event, yes_ask, no_ask, outcome = row
        if not isinstance(event, str) or not event.strip():
            raise ValueError('missing event')
        if isinstance(outcome, bool) or outcome not in (0, 1):
            raise ValueError('invalid or unresolved outcome')
        for ask in (yes_ask, no_ask):
            if isinstance(ask, bool) or not isinstance(ask, (int, float)) or not math.isfinite(ask) or not 0 < ask < .99:
                raise ValueError('invalid original ask')
        ask = (yes_ask if side == 'yes' else no_ask) + stress
        if not 0 < ask < 1:
            raise ValueError('invalid stressed ask')
        hit = outcome if side == 'yes' else 1 - outcome
        cost = ask + fee(ask, rounded)
        groups[event].append(hit - cost)
        hits.append(hit)
        asks.append(ask)
        costs.append(cost)
    n = len(hits)
    if not n:
        return {'n': 0, 'games': 0, 'hit_rate': None, 'ask': None, 'calibration': None,
                'net': None, 'roi': None, 'se': None, 'endpoint_1645': None}
    mean = sum(sum(v) for v in groups.values()) / n
    g = len(groups)
    se = (math.sqrt(g / (g - 1) * sum((sum(v) - mean * len(v)) ** 2 for v in groups.values())) / n) if g > 1 else None
    return {'n': n, 'games': g, 'hit_rate': sum(hits) / n, 'ask': sum(asks) / n,
            'calibration': sum(hits) / n - sum(asks) / n, 'net': mean,
            'roi': sum(hits) / sum(costs) - 1, 'se': se,
            'endpoint_1645': mean - 1.645 * se if se is not None else None}


class SyntheticTests(unittest.TestCase):
    def setUp(self):
        self.rows = [('A', .5, .5, 1), ('A', .5, .5, 0), ('B', .5, .5, 1)]

    def test_unequal_clusters_and_both_sides(self):
        yes = score(self.rows, 'yes')
        no = score(self.rows, 'no')
        self.assertEqual((yes['n'], yes['games']), (3, 2))
        self.assertAlmostEqual(yes['net'], 11/75)
        self.assertAlmostEqual(no['net'], -14/75)
        self.assertAlmostEqual(yes['se'], 2/9)
        self.assertAlmostEqual(yes['endpoint_1645'], 11/75 - 1.645*2/9)
        self.assertAlmostEqual(yes['calibration'], 1/6)
        self.assertAlmostEqual(yes['roi'], 2/1.56 - 1)

    def test_permutation_and_all_rows_duplicated_within_games(self):
        a = score(self.rows, 'yes')
        b = score(list(reversed(self.rows)), 'yes')
        c = score(self.rows + self.rows, 'yes')
        for key in ('net', 'roi', 'se', 'endpoint_1645', 'calibration'):
            self.assertAlmostEqual(a[key], b[key])
            self.assertAlmostEqual(a[key], c[key])

    def test_analytic_and_stress_recompute(self):
        self.assertAlmostEqual(fee(.5, False), .0175)
        self.assertAlmostEqual(fee(.5, True), .02)
        baseline = score(self.rows, 'yes', rounded=False)
        stressed = score(self.rows, 'yes', rounded=False, stress=.01)
        self.assertAlmostEqual(baseline['net'] - stressed['net'], .009993)
        self.assertAlmostEqual(score(self.rows, 'yes')['net'] - score(self.rows, 'yes', stress=.01)['net'], .01)

    def test_empty_and_single_cluster(self):
        self.assertIsNone(score([], 'yes')['roi'])
        self.assertIsNone(score([], 'yes')['se'])
        one = score(self.rows[:2], 'no')
        self.assertIsNone(one['se'])
        self.assertIsNone(one['endpoint_1645'])
        self.assertEqual(one['games'], 1)

    def test_invalid_inputs_fail_closed(self):
        bad = [('', .5, .5, 1), ('A', .5, .5, None), ('A', .5, .5, 2),
               ('A', .5, .5, True), ('A', float('nan'), .5, 1),
               ('A', .99, .5, 1), ('A', .5, 0, 1), ('A', True, .5, 1),
               ('A', .995, .5, 1)]
        for row in bad:
            with self.subTest(row=row), self.assertRaises(ValueError):
                score([row], 'yes')
        with self.assertRaises(ValueError):
            score(self.rows, 'neither')
        with self.assertRaises(ValueError):
            score(self.rows, 'yes', stress=.02)


if __name__ == '__main__':
    unittest.main(verbosity=2)
