import math
import unittest

from matched_scores import matched_scores


def row(game='a', y=1, clock=.6, ignore=.8, **extra):
    return dict(game=game, y=y, clock=clock, ignore=ignore, **extra)


class MatchedScoreTests(unittest.TestCase):
    def test_partial_ask_uses_same_rows_for_each_comparison(self):
        got = matched_scores([row(ask=.7), row('b', y=0, clock=.2, ignore=.5)])
        self.assertEqual((got['all']['n'], got['all']['n_games'], got['all']['n_ask']), (2, 2, 0))
        self.assertAlmostEqual(got['all']['differences']['clock_minus_ignore']['brier'], -.045)
        matched = got['matched_ask']
        self.assertEqual((matched['n'], matched['n_games'], matched['n_ask']), (1, 1, 1))
        self.assertAlmostEqual(matched['differences']['clock_minus_ask']['brier'], .07)
        self.assertAlmostEqual(matched['differences']['ignore_minus_ask']['brier'], -.05)
        self.assertAlmostEqual(matched['differences']['clock_minus_ask']['log_loss'], math.log(.7/.6))

    def test_no_and_complete_asks(self):
        self.assertIsNone(matched_scores([row()])['matched_ask'])
        result = matched_scores([row(ask=.7), row('b', y=0, ask=.4)])
        self.assertEqual(result['matched_ask']['n'], 2)
        self.assertEqual(result['matched_ask']['differences']['clock_minus_ignore'], result['all']['differences']['clock_minus_ignore'])

    def test_one_game_subset_retains_other_interval(self):
        result = matched_scores([row(ask=.7), row('b'), row('b')], bootstrap_draws=50, seed=42)
        self.assertIn('interval_95', result['all'])
        self.assertNotIn('interval_95', result['matched_ask'])
        single = matched_scores([row(ask=.7)], bootstrap_draws=50)
        self.assertNotIn('interval_95', single['all'])
        self.assertNotIn('interval_95', single['matched_ask'])

    def test_game_cluster_bootstrap_and_determinism(self):
        # First game has two identical rows and second one row. A bootstrap
        # sample repeats entire clusters, giving possible means .32, .32*2/3, 0.
        rows = [row(clock=.4, ignore=.8, ask=.8), row(clock=.4, ignore=.8, ask=.8),
                row('b', clock=.8, ignore=.8, ask=.8)]
        first = matched_scores(rows, bootstrap_draws=1000, seed=19)
        self.assertEqual(first, matched_scores(rows, bootstrap_draws=1000, seed=19))
        self.assertAlmostEqual(first['all']['differences']['clock_minus_ignore']['brier'], .64/3)
        self.assertAlmostEqual(first['all']['interval_95']['clock_minus_ignore']['brier'][0], 0)
        self.assertAlmostEqual(first['all']['interval_95']['clock_minus_ignore']['brier'][1], .32)
        self.assertEqual(first['matched_ask']['n_games'], 2)

    def test_priced_interval_uses_priced_games_only(self):
        priced = [row('a', clock=.4, ask=.7), row('b', clock=.8, ask=.7)]
        priced_only = matched_scores(priced, bootstrap_draws=100, seed=9)['matched_ask']
        with_unpriced = matched_scores(priced + [row('c', y=0)], bootstrap_draws=100, seed=9)
        self.assertEqual(with_unpriced['all']['n_games'], 3)
        self.assertEqual(with_unpriced['matched_ask'], priced_only)

    def test_invalid_unpriced_and_priced_rows_rejected(self):
        for bad in (row('b', y=2), row('b', clock=math.nan), row('', y=0)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                matched_scores([row(ask=.7), bad])
        for ask in (None, True, math.nan, -1, 1.1):
            with self.subTest(ask=ask), self.assertRaises(ValueError):
                matched_scores([row(ask=ask), row('b')])

    def test_invalid_options_and_empty_input(self):
        for draws in (-1, True, 1.5):
            with self.subTest(draws=draws), self.assertRaises(ValueError):
                matched_scores([row()], bootstrap_draws=draws)
        for seed in (True, 1.5):
            with self.subTest(seed=seed), self.assertRaises(ValueError):
                matched_scores([row()], seed=seed)
        for rows in ([], None, [None]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                matched_scores(rows)


if __name__ == '__main__':
    unittest.main(verbosity=2)
