import math
import unittest

from scipy.stats import poisson
from clock_negbin import p_clock_negbin as clock


class NegativeBinomialClockTests(unittest.TestCase):
    def test_geometric_closed_form(self):
        # r=1: P(X>=k) = (mean/(1+mean))**k.
        for mean in (.25, 1, 3):
            for k in (1, 2, 5):
                with self.subTest(mean=mean, k=k):
                    self.assertAlmostEqual(clock(0, k, mean, 1, 1, 1),
                                           (mean / (1 + mean)) ** k, places=13)

    def test_integer_shape_finite_sum(self):
        # r=2, mean=2, p=1/2: pmf(x)=(x+1)/2**(x+2).
        for k in (1, 2, 3, 8):
            expected = 1 - sum((x + 1) / 2 ** (x + 2) for x in range(k))
            self.assertAlmostEqual(clock(0, k, 2, 1, 1, 2), expected, places=13)

    def test_already_achieved_and_zero_mean(self):
        self.assertEqual(clock(3, 2, 0, 0, 0, 2), 1)
        self.assertEqual(clock(0, 1, 1, 0, 1, 2), 0)
        self.assertEqual(clock(0, 1, 0, 1, 1, 2), 0)

    def test_current_shifts_threshold(self):
        self.assertEqual(clock(2, 5, 1, 1, 1, 2), clock(0, 3, 1, 1, 1, 2))

    def test_mean_and_threshold_monotonicity(self):
        self.assertLess(clock(0, 3, 1, 1, 1, 2), clock(0, 3, 2, 1, 1, 2))
        self.assertGreater(clock(0, 3, 1, 1, 1, 2), clock(0, 4, 1, 1, 1, 2))

    def test_poisson_limit(self):
        self.assertAlmostEqual(clock(0, 4, 2, 1, 1, 1_000_000),
                               poisson.sf(3, 2), delta=1e-6)

    def test_invalid_physical_inputs(self):
        for rate, player, team, shape in [(-1, 1, 1, 1), (1, -1, 1, 1),
                (1, 2, 1, 1), (1, 0, -1, 1), (1, 1, 1, 0),
                (1, 1, 1, -1), (math.inf, 1, 1, 1), (1, math.nan, 1, 1),
                (1, 1, 1, math.inf), (1e308, 1e308, 1e308, 1),
                (1e-300, 1e-300, 1, 1)]:
            with self.subTest(rate=rate, player=player, team=team, shape=shape):
                with self.assertRaises(ValueError):
                    clock(0, 1, rate, player, team, shape)

    def test_invalid_counts_and_numeric_endpoints(self):
        for current, threshold in [(True, 1), (-1, 1), (0, 0), (0, 1.5)]:
            with self.subTest(current=current, threshold=threshold):
                with self.assertRaises(ValueError):
                    clock(current, threshold, 1, 1, 1, 1)
        for rate, shape in [(1, 1e100), (1e308, 1e-308)]:
            with self.subTest(rate=rate, shape=shape), self.assertRaises(ValueError):
                clock(0, 1, rate, 1, 1, shape)


if __name__ == '__main__':
    unittest.main()
