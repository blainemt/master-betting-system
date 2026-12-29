import math
import unittest

from clock_math import remaining_team_minutes, p_ignore, p_clock_poisson


class ClockMathTests(unittest.TestCase):
    def test_regulation_period_boundaries(self):
        for sport, n, q in [('NBA', 4, 12), ('NFL', 4, 15)]:
            for period in range(1, n + 1):
                with self.subTest(sport=sport, period=period):
                    self.assertEqual(remaining_team_minutes(sport, period, q * 60), q * (n - period + 1))
                    self.assertEqual(remaining_team_minutes(sport, period, 0), q * (n - period))

    def test_nba_overtime(self):
        self.assertEqual(remaining_team_minutes('NBA', 5, 300), 5)
        self.assertEqual(remaining_team_minutes('NBA', 6, 90), 1.5)

    def test_invalid_clock(self):
        for args in [('NBA', 1, 721), ('NBA', 5, 301), ('NFL', 5, 1), ('NFL', 1, -1), ('CBB', 1, 1), ('NBA', True, 1), ('NBA', 1, float('nan'))]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                remaining_team_minutes(*args)

    def test_conditioning_and_achievement(self):
        pmf = [.1, .2, .3, .4]
        self.assertAlmostEqual(p_ignore(pmf, 1, 2), .7 / .9)
        self.assertAlmostEqual(p_ignore(pmf, 0, 2), .7)
        self.assertEqual(p_ignore(pmf, 2, 2), 1)
        self.assertEqual(p_ignore(pmf, 1, 8), 0)

    def test_impossible_conditioning(self):
        for current, threshold in [(4, 2), (4, 5)]:
            with self.subTest(current=current), self.assertRaises(ValueError):
                p_ignore([.1, .2, .3, .4], current, threshold)

    def test_invalid_pmf_and_count(self):
        for pmf, current, threshold in [([], 0, 1), ([.2, .2], 0, 1), ([-.1, 1.1], 0, 1), ([float('nan')], 0, 1), ([1], True, 1), ([1], 0, 0)]:
            with self.subTest(pmf=pmf, current=current, threshold=threshold), self.assertRaises(ValueError):
                p_ignore(pmf, current, threshold)

    def test_poisson_analytic_values(self):
        # Mean one: P(X>=1)=1-e^-1 and P(X>=2)=1-2e^-1.
        self.assertAlmostEqual(p_clock_poisson(0, 1, .1, 10, 12), 1 - math.exp(-1))
        self.assertAlmostEqual(p_clock_poisson(0, 2, .1, 10, 12), 1 - 2 * math.exp(-1))
        self.assertAlmostEqual(p_clock_poisson(1, 2, .1, 10, 12), 1 - math.exp(-1))

    def test_zero_exposure_and_achieved(self):
        self.assertEqual(p_clock_poisson(0, 1, .1, 0, 12), 0)
        self.assertEqual(p_clock_poisson(3, 2, .1, 0, 0), 1)

    def test_large_mean_survival(self):
        # sf avoids subtracting a rounded CDF for a rare upper tail.
        p = p_clock_poisson(0, 20, 1, 1, 1)
        self.assertGreater(p, 0)
        self.assertLess(p, 1e-15)

    def test_invalid_exposure(self):
        for rate, player, team in [(-1, 1, 1), (1, -1, 1), (1, 2, 1), (1, 0, -1), (float('inf'), 0, 1), (1, float('nan'), 1), (1e308, 1e308, 1e308)]:
            with self.subTest(rate=rate, player=player, team=team), self.assertRaises(ValueError):
                p_clock_poisson(0, 1, rate, player, team)


if __name__ == '__main__':
    unittest.main()
