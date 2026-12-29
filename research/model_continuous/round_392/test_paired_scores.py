import math
import unittest
from unittest.mock import patch

from paired_scores import paired_scores


class PairedScoresTests(unittest.TestCase):
    def test_independent_hand_calculation(self):
        rows = [{'game': 'a', 'y': 1, 'clock': .8, 'ignore': .6, 'ask': .5},
                {'game': 'b', 'y': 0, 'clock': .3, 'ignore': .4, 'ask': .2}]
        result = paired_scores(rows)
        self.assertEqual((result['n'], result['n_games'], result['n_ask']), (2, 2, 2))
        self.assertAlmostEqual(result['differences']['clock_minus_ignore']['brier'], ((.2**2-.4**2)+(.3**2-.4**2))/2)
        self.assertAlmostEqual(result['differences']['clock_minus_ignore']['log_loss'], (-math.log(.8/.6)-math.log(.7/.6))/2)
        self.assertAlmostEqual(result['differences']['clock_minus_ask']['brier'], ((.2**2-.5**2)+(.3**2-.2**2))/2)
        self.assertAlmostEqual(result['differences']['clock_minus_ask']['log_loss'], (-math.log(.8/.5)-math.log(.7/.8))/2)
        self.assertAlmostEqual(result['differences']['ignore_minus_ask']['brier'], ((.4**2-.5**2)+(.4**2-.2**2))/2)
        self.assertAlmostEqual(result['differences']['ignore_minus_ask']['log_loss'], (-math.log(.6/.5)-math.log(.6/.8))/2)

    def test_clipping_only_log_loss(self):
        r = paired_scores([{'game': 'a', 'y': 0, 'clock': 1, 'ignore': 0, 'ask': 1}])
        self.assertEqual(r['differences']['clock_minus_ignore']['brier'], 1)
        self.assertAlmostEqual(r['differences']['clock_minus_ignore']['log_loss'], math.log(.999/.001))
        self.assertEqual(r['differences']['clock_minus_ask']['log_loss'], 0)

    def test_unpriced_never_produces_ask_comparison(self):
        r = paired_scores([{'game': 'a', 'y': 1, 'clock': .4, 'ignore': .5}])
        self.assertEqual(r['n_ask'], 0)
        self.assertNotIn('clock_minus_ask', r['differences'])

    def test_partial_ask_rejected_including_none(self):
        a = {'game': 'a', 'y': 1, 'clock': .4, 'ignore': .5}
        for rows in ([a, {**a, 'ask': .4}], [{**a, 'ask': None}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                paired_scores(rows)

    def test_invalid_rows_rejected(self):
        base = {'game': 'a', 'y': 1, 'clock': .4, 'ignore': .5, 'ask': .6}
        for key, value in [('game', ''), ('game', None), ('y', True), ('y', 1.0), ('y', 2),
                           ('clock', float('nan')), ('ignore', float('inf')), ('ask', -0.1), ('ask', True)]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                paired_scores([{**base, key: value}])
        with self.assertRaises(ValueError):
            paired_scores([])

    def test_cluster_interval_is_reproducible_and_has_whole_game_support(self):
        # Game A has two identical rows; game B has one. Bootstrap outcomes can
        # only be A, B, or the original 2:1 weighted mixture, not a 1:1 mix.
        a = {'game': 'a', 'y': 1, 'clock': 1, 'ignore': 0}
        b = {'game': 'b', 'y': 1, 'clock': 0, 'ignore': 1}
        rows = [a, dict(a), b]
        r = paired_scores(rows, bootstrap_draws=1000, seed=5)
        self.assertEqual(r, paired_scores(rows, bootstrap_draws=1000, seed=5))
        self.assertAlmostEqual(r['differences']['clock_minus_ignore']['brier'], -1/3)
        self.assertEqual(r['interval_95']['clock_minus_ignore']['brier'], [-1, 1])
        self.assertNotIn('clock_minus_ask', r['interval_95'])
        with patch('paired_scores.random.Random.randrange', side_effect=[0, 1] * 4):
            fixed = paired_scores(rows, bootstrap_draws=4, seed=3)
        for endpoint in fixed['interval_95']['clock_minus_ignore']['brier']:
            self.assertAlmostEqual(endpoint, -1/3)

    def test_one_game_and_bad_draw_options_fail_closed(self):
        row = {'game': 'a', 'y': 1, 'clock': .4, 'ignore': .5}
        for kwargs in ({'bootstrap_draws': 1}, {'bootstrap_draws': -1},
                       {'bootstrap_draws': True}, {'seed': True}, {'seed': 1.5}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                paired_scores([row], **kwargs)


if __name__ == '__main__':
    unittest.main()
