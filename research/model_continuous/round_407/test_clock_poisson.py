import math
import unittest

from clock_poisson import p_clock_poisson, _prior


class PoissonPrecisionTests(unittest.TestCase):
    def test_positive_underflow_fails_closed(self):
        self.assertEqual(_prior.p_clock_poisson(0, 1, 1e-300, 1e-300, 1), 0)
        with self.assertRaises(ValueError):
            p_clock_poisson(0, 1, 1e-300, 1e-300, 1)

    def test_zero_rate_or_exposure_is_valid(self):
        self.assertEqual(p_clock_poisson(0, 1, 0, 1, 1), 0)
        self.assertEqual(p_clock_poisson(0, 1, 1, 0, 1), 0)

    def test_ordinary_closed_form(self):
        for mean in (0.01, 0.5, 2, 10):
            with self.subTest(mean=mean):
                self.assertAlmostEqual(p_clock_poisson(0, 1, mean, 1, 1),
                                       -math.expm1(-mean), places=14)
                self.assertAlmostEqual(p_clock_poisson(0, 2, mean, 1, 1),
                                       1 - math.exp(-mean) * (1 + mean), places=14)

    def test_achieved_threshold(self):
        self.assertEqual(p_clock_poisson(2, 2, 0.5, 1, 1), 1)
        self.assertEqual(p_clock_poisson(2, 1, 0, 0, 0), 1)
        with self.assertRaises(ValueError):
            p_clock_poisson(2, 2, 1e-300, 1e-300, 1)

    def test_validation_retained(self):
        for args in [(True, 1, 1, 1, 1), (0, 0, 1, 1, 1),
                     (0, 1, -1, 1, 1), (0, 1, 1, 2, 1),
                     (0, 1, math.inf, 1, 1), (0, 1, 1e308, 1e308, 1e308)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                p_clock_poisson(*args)

    def test_shifted_threshold_and_monotonicity(self):
        self.assertEqual(p_clock_poisson(2, 5, 2, 1, 1), p_clock_poisson(0, 3, 2, 1, 1))
        self.assertLess(p_clock_poisson(0, 3, 1, 1, 1), p_clock_poisson(0, 3, 2, 1, 1))
        self.assertGreater(p_clock_poisson(0, 3, 1, 1, 1), p_clock_poisson(0, 4, 1, 1, 1))


if __name__ == '__main__':
    unittest.main()
