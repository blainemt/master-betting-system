"""Exact bounded-block coverage tests, not sports-model evidence."""
from copy import deepcopy
from fractions import Fraction
from itertools import product
import math
import unittest

from research.harness.finite_sample import NONBINARY, tail_support
from research.harness.kl_tail import bernoulli_kl, hybrid_tail_support, kl_lower


def make_rows(outcomes, sizes=None, p=.95):
    sizes = sizes or [1]*len(outcomes)
    return [dict(row_id=f'{b}:{i}', game_id=f'g{b}:{i}', block=str(b),
                 p=p, state='binary', y=int(i < round(y*size)))
            for b, (y, size) in enumerate(zip(outcomes, sizes)) for i in range(size)]


class KLTests(unittest.TestCase):
    def test_entropy_boundaries(self):
        self.assertEqual(bernoulli_kl(0, 0), 0)
        self.assertEqual(bernoulli_kl(1, 1), 0)
        self.assertEqual(bernoulli_kl(.5, 0), math.inf)
        self.assertAlmostEqual(bernoulli_kl(1, .5), math.log(2))
        self.assertAlmostEqual(bernoulli_kl(0, .5), math.log(2))
        self.assertAlmostEqual(bernoulli_kl(.25, .5), bernoulli_kl(.75, .5))

    def test_inversion(self):
        for x, c in product((.01, .2, .5, .95, .99, 1.), (.001, .02, 1.)):
            q = kl_lower(x, math.log(5760), c)
            self.assertLessEqual(q, x)
            if q:
                self.assertGreaterEqual(bernoulli_kl(x, q)+1e-13, c*math.log(5760))
                if q+1e-9 < x:
                    self.assertLess(bernoulli_kl(x, q+1e-9), c*math.log(5760))
        self.assertEqual(kl_lower(0., 3., 1.), 0)

    def test_all_wins_analytic(self):
        saved = hybrid_tail_support(make_rows([1]*200), comparisons=144)
        self.assertAlmostEqual(saved['kl_lower'], (.05/288)**(1/200), places=10)
        self.assertTrue(saved['numerical_support_gate'])
        self.assertFalse(saved['certified'])
        self.assertFalse(saved['statistical_validity_established'])
        self.assertFalse(tail_support(make_rows([1]*200), comparisons=144)['numerical_support_gate'])

    def test_both_components_prepaid(self):
        rows = make_rows([1]*200)
        saved = hybrid_tail_support(rows, comparisons=10)
        old = tail_support(rows, comparisons=20)
        self.assertEqual(saved['component_comparisons'], 20)
        self.assertAlmostEqual(saved['hoeffding_lower'], old['conditional_expected_hit_lower'], places=10)
        self.assertAlmostEqual(saved['conditional_expected_hit_lower'],
                               max(saved['hoeffding_lower'], saved['kl_lower']))

    def test_low_tail_not_uniform_dominance(self):
        rows = make_rows([1]*100+[0]*100)
        old = tail_support(rows, comparisons=144)['conditional_expected_hit_lower']
        new = hybrid_tail_support(rows, comparisons=144)['conditional_expected_hit_lower']
        self.assertLess(new, old)

    def test_perfect_within_date_dependence(self):
        for ys in product((0, 1), repeat=2):
            saved = hybrid_tail_support(make_rows(ys, [100, 100]), comparisons=144)
            self.assertFalse(saved['numerical_support_gate'])
            self.assertEqual(saved['kl_effective_blocks'], 2)

    def test_replication_invariance(self):
        for ys in ((1, 1, 0), (1, 1, 1)):
            a = hybrid_tail_support(make_rows(ys, [2, 3, 4]), min_games=1)
            b = hybrid_tail_support(make_rows(ys, [20, 30, 40]), min_games=1)
            for key in ('kl_lower', 'hoeffding_lower', 'conditional_expected_hit_lower',
                        'kl_effective_blocks', 'concentration_effective_blocks'):
                self.assertAlmostEqual(a[key], b[key])

    def test_unequal_weight_parameter(self):
        saved = hybrid_tail_support(make_rows([1]*11, [100]+[1]*10), min_games=1)
        self.assertAlmostEqual(saved['max_block_weight'], 100/110)
        self.assertAlmostEqual(saved['kl_effective_blocks'], 1.1)
        self.assertGreater(saved['concentration_effective_blocks'], saved['kl_effective_blocks'])
        self.assertLess(saved['conditional_expected_hit_lower'], .2)

    def test_exact_heterogeneous_finite_support(self):
        # Independent blocks; every path includes its full original row roster.
        sizes = (2, 4, 6)
        supports = ((Fraction(1, 4), Fraction(1, 2), Fraction(1, 4)),
                    (Fraction(1, 2), Fraction(1, 4), Fraction(1, 4)),
                    (Fraction(1, 4), Fraction(1, 4), Fraction(1, 2)))
        values = (Fraction(0), Fraction(1, 2), Fraction(1))
        truth = sum(Fraction(size, sum(sizes))*sum(v*p for v, p in zip(values, ps))
                    for size, ps in zip(sizes, supports))
        failure = Fraction(0)
        total = Fraction(0)
        for indices in product(range(3), repeat=3):
            probability = math.prod(ps[j] for ps, j in zip(supports, indices))
            total += probability
            rows = make_rows([values[j] for j in indices], sizes)
            lower = hybrid_tail_support(rows, min_games=1)['conditional_expected_hit_lower']
            if lower > truth:
                failure += probability
        self.assertEqual(total, 1)
        self.assertLessEqual(failure, Fraction(1, 20))

    def test_nonvacuous_overlapping_family_exact(self):
        failure = Fraction(0)
        for path in product((0, 1), repeat=10):
            bounds = [hybrid_tail_support(make_rows(path[lo:lo+8]), comparisons=2,
                       min_games=1)['conditional_expected_hit_lower'] for lo in (0, 2)]
            if max(bounds) > .5:
                failure += Fraction(1, 1024)
        self.assertEqual(failure, Fraction(7, 1024))
        self.assertLess(failure, Fraction(1, 20))

    def test_mgf_inequality_heterogeneous_blocks(self):
        weights = (Fraction(1, 7), Fraction(2, 7), Fraction(4, 7))
        means = (.1, .7, .9)
        mu = sum(w*m for w, m in zip(weights, means))
        c = float(max(weights))
        for t in (.001, .5, 2., 10.):
            actual = math.prod(1-m+m*math.exp(t*float(w)) for w, m in zip(weights, means))
            bound = (1-mu+mu*math.exp(t*c))**(1/c)
            self.assertLessEqual(actual, bound+1e-10)

    def test_every_nonbinary_state_blocks(self):
        for state in NONBINARY:
            rows = make_rows([1]*200)
            rows[10].update(state=state, y=None)
            saved = hybrid_tail_support(rows, comparisons=144)
            self.assertEqual(saved['selected_n'], 200)
            self.assertEqual(saved['binary_n'], 199)
            self.assertEqual(saved['states'][state], 1)
            self.assertIsNone(saved['conditional_expected_hit_lower'])
            self.assertIsNone(saved['hoeffding_lower'])
            self.assertIsNone(saved['kl_lower'])
            self.assertFalse(saved['numerical_support_gate'])

    def test_empty_and_small(self):
        self.assertIsNone(hybrid_tail_support([])['conditional_expected_hit_lower'])
        self.assertFalse(hybrid_tail_support(make_rows([1]*100), comparisons=1)['numerical_support_gate'])

    def test_duplicate_games_rejected(self):
        rows = make_rows([1, 1])
        rows[1]['game_id'] = rows[0]['game_id']
        with self.assertRaises(ValueError):
            hybrid_tail_support(rows)

    def test_immutable_and_generator(self):
        rows = make_rows([1, 0, 1], [2, 3, 4])
        old = deepcopy(rows)
        a = hybrid_tail_support(rows)
        b = hybrid_tail_support(iter(rows))
        self.assertEqual(a, b)
        self.assertEqual(old, rows)

    def test_invalid_design(self):
        for kwargs in ({'comparisons': True}, {'comparisons': 0}, {'comparisons': 1.5},
                       {'alpha': 0}, {'alpha': 1}, {'alpha': math.nan},
                       {'min_games': 0}, {'tolerance': -1}):
            with self.assertRaises(ValueError):
                hybrid_tail_support([], **kwargs)
        for field, value in (('p', math.nan), ('p', True), ('state', 'win'),
                             ('y', .5), ('game_id', ''), ('block', '')):
            rows = make_rows([1])
            rows[0][field] = value
            with self.assertRaises(ValueError):
                hybrid_tail_support(rows)
        for value in (-.1, 1.1, math.nan, math.inf, True):
            with self.assertRaises(ValueError):
                bernoulli_kl(value, .5)
            with self.assertRaises(ValueError):
                bernoulli_kl(.5, value)


if __name__ == '__main__':
    unittest.main()
