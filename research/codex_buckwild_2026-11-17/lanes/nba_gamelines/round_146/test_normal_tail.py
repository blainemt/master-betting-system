import math
import unittest
import numpy as np
from scipy.special import ndtr
from normal_tail import normal_tail


class TailChecks(unittest.TestCase):
    def test_projection_and_covariance(self):
        expected = {'home_margin': (10, 184), 'total': (210, 304),
                    'home_total': (110, 100), 'away_total': (100, 144)}
        for kind, (mu, var) in expected.items():
            with self.subTest(kind=kind):
                out = normal_tail([110, 100], [[100, 30], [30, 144]], kind, mu + math.sqrt(var))
                self.assertAlmostEqual(out['mean'], mu)
                self.assertAlmostEqual(out['variance'], var)
                self.assertAlmostEqual(out['yes'], ndtr(-1))
                self.assertAlmostEqual(out['yes'] + out['no'], 1)

    def test_extreme_log_tails_remain_finite(self):
        out = normal_tail([0, 0], [[1, 0], [0, 1]], 'home_total', 40)
        self.assertTrue(math.isfinite(out['log_yes']))
        self.assertLess(out['log_yes'], -800)
        self.assertEqual(out['yes'], 0.)  # floating-point underflow, not impossible
        opposite = normal_tail([0, 0], [[1, 0], [0, 1]], 'home_total', -40)
        self.assertAlmostEqual(opposite['log_no'], out['log_yes'])

    def test_singular_and_deterministic_equality(self):
        out = normal_tail([110, 100], [[25, 25], [25, 25]], 'home_margin', 10)
        self.assertEqual((out['yes'], out['no'], out['log_yes']), (0, 1, -math.inf))
        out = normal_tail([110, 100], [[25, 25], [25, 25]], 'home_margin', 9)
        self.assertEqual((out['yes'], out['no'], out['log_no']), (1, 0, -math.inf))

    def test_ladder_monotonic(self):
        out = [normal_tail([110, 100], [[100, 20], [20, 100]], 'total', k)['yes']
               for k in [190, 200, 210, 220, 230]]
        self.assertTrue(all(a > b for a, b in zip(out, out[1:])))

    def test_known_monte_carlo_fixture(self):
        rng = np.random.default_rng(146)
        sample = rng.multivariate_normal([110, 100], [[100, 30], [30, 144]], 100000)
        actual = np.mean(sample[:, 0] - sample[:, 1] > 5)
        expected = normal_tail([110, 100], [[100, 30], [30, 144]], 'home_margin', 5)['yes']
        self.assertLess(abs(actual - expected), 0.007)

    def test_invalid_inputs_fail_closed(self):
        invalid = [([1], [[1, 0], [0, 1]], 'total', 1),
                   ([1, 2], [[1, 2], [0, 1]], 'total', 1),
                   ([1, 2], [[1, 2], [2, 1]], 'total', 1),
                   ([1e308, 1e308], [[1, 0], [0, 1]], 'total', 1),
                   ([1, 2], [[1, 0], [0, 1]], 'unknown', 1),
                   ([1, 2], [[1, 0], [0, 1]], 'total', math.inf)]
        for args in invalid:
            with self.subTest(args=args), self.assertRaises(ValueError):
                normal_tail(*args)


if __name__ == '__main__':
    unittest.main()
