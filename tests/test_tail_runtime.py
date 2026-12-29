import unittest
from unittest.mock import patch
from engine import tail_runtime as t

CAL = {'markets': {'nba|player_threes': {'book_strike': {'coef': [1.0, 1.0, 0.0]}, 'market_blend': {'coef': [0.0, 1.0, 0.0]}}}}
PLAY = {'table': {'Questionable': {'n': 10, 'played': 6, 'p_play': .6}, 'Out': {'n': 5, 'played': 0, 'p_play': 0.0}}}


def load(n): return CAL if n == 'tail_calibrator.json' else PLAY


class TailRuntime(unittest.TestCase):
    def test_methods_and_sides(self):
        with patch.object(t, '_load', side_effect=load):
            a = t.adjust('nba', 'PROP:player_threes', 'under', .9, None)
            self.assertEqual(a['method'], 'book_strike'); self.assertAlmostEqual(a['p_if_plays'], .9); self.assertEqual(a['raw'], .9)
            b = t.adjust('nba', 'PROP:player_threes', 'under', .99, .55)           # a=0,b=1 -> market fair
            self.assertEqual(b['method'], 'market_blend'); self.assertAlmostEqual(b['p_if_plays'], .55)
            d = t.adjust('nba', 'PROP:player_points_rebounds_assists', 'over', .9)
            self.assertEqual(d['method'], 'proxy-worst-case:player_threes')
            c = t.adjust('nhl', 'PROP:player_points', 'over', .9)
            self.assertEqual(c['method'], 'raw-uncalibrated'); self.assertEqual(c['p_if_plays'], .9)

    def test_play_prob(self):
        with patch.object(t, '_load', side_effect=load):
            self.assertAlmostEqual(t.adjust('nba', 'PROP:player_threes', 'over', .8, None, 'Day-To-Day')['prob'], .48)
            self.assertEqual(t.play_prob(None)[0], 1.0)
            self.assertIsNone(t.play_prob('Suspended')[0])


class MarketBlendFit(unittest.TestCase):
    def test_recovers_market_weight(self):
        import numpy as np
        from scipy.special import expit, logit
        from engine.tailcal import MarketBlend
        rng = np.random.default_rng(0); m = rng.uniform(.3, .7, 20000); p = rng.uniform(.05, .95, 20000)
        y = rng.random(20000) < expit(1.0 * logit(m))
        a, b, c = MarketBlend().fit(p, m, y.astype(float)).coef_
        self.assertLess(abs(a), .1); self.assertLess(abs(b - 1), .15)


class KalshiFarOvers(unittest.TestCase):
    def test_exact_bias_and_boundaries(self):
        self.assertAlmostEqual(t.kalshi_far_over_shift('nba', 'PROP:player_points', .243, .5), .2027498774085912)
        self.assertAlmostEqual(t.kalshi_far_over_shift('nba', 'player_points', .135, 1), .09991520939999008)
        for distance in (None, -.5, .4999, 1.5, float('nan')):
            self.assertEqual(t.kalshi_far_over_shift('nba', 'player_points', .243, distance), .243)
        self.assertEqual(t.kalshi_far_over_shift('nba', 'TOTAL', .243, 1), .243)
        self.assertAlmostEqual(t.kalshi_far_over_shift('nhl', 'player_shots_on_goal', .135, 1), .10593345671735407)

    def test_precedence_raw_and_side(self):
        original = t._load
        def loaded(name):
            if name == 'tail_calibrator.json':
                return {'markets': {'nba|player_points': CAL['markets']['nba|player_threes']}}
            return original(name)
        with patch.object(t, '_load', side_effect=loaded):
            a = t.adjust('nba', 'PROP:player_points', 'over', .243, distance_sd=.7)
            self.assertEqual(a['method'], 'kalshi-far-over-shift')
            self.assertEqual(a['raw'], .243)
            self.assertAlmostEqual(a['prob'], .2027498774085912)
            b = t.adjust('nba', 'PROP:player_points', 'over', .243, .3, distance_sd=.7)
            self.assertEqual(b['method'], 'market_blend')
            self.assertAlmostEqual(b['prob'], .3)
            c = t.adjust('nba', 'PROP:player_points', 'under', .757, distance_sd=.7)
            self.assertEqual(c['method'], 'book_strike')
