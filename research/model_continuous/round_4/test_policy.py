import unittest
from engine.alt_ladder import load_params
from research.model_continuous.round_4.policy import score, from_yes, eligible, paper_candidate

P = load_params()


class PolicyTests(unittest.TestCase):
    def test_sport_family_and_cap(self):
        for sport, market, expected in [('nba', 'PROP:p', .813), ('nhl', 'PROP:p', .835),
                                         ('nfl', 'PROP:p', .8), ('nba', 'SPREAD', .8),
                                         ('nhl', 'TOTAL', .8), ('nfl', 'TOTAL', .8)]:
            with self.subTest(sport=sport, market=market):
                self.assertAlmostEqual(score(.9, .8, sport, market, P, 'leg_prob')['probability'], expected)
        for x in (.95, .99, None):
            self.assertEqual(score(x, .8, 'nba', 'PROP:p', P, 'leg_prob'), {'probability': .8, 'source': 'ask_only'})
        self.assertNotEqual(score(.949, .8, 'nba', 'PROP:p', P, 'leg_prob')['source'], 'ask_only')

    def test_side_cap_and_asymmetric_asks(self):
        yes = from_yes(.96, 'yes', .7, .4, 'nhl', 'PROP:p', P, 'leg_prob')
        no = from_yes(.96, 'no', .7, .4, 'nhl', 'PROP:p', P, 'leg_prob')
        self.assertEqual(yes['probability'], .7)
        self.assertAlmostEqual(no['probability'], .35 * .04 + .65 * .4)
        self.assertIsNone(from_yes(.4, 'no', .6, None, 'nhl', 'PROP:p', P, 'leg_prob'))

    def test_missing_invalid_unknown_and_rollback(self):
        for ask in (None, 0, 1, float('nan'), float('inf'), 'bad'):
            self.assertIsNone(score(.8, ask, 'nba', 'PROP:p', P, 'leg_prob'))
        for p in (-.01, 1.01):
            self.assertIsNone(score(p, .8, 'nba', 'PROP:p', P, 'leg_prob'))
        self.assertIsNone(score(.8, .7, 'cbb', 'PROP:p', P, 'leg_prob'))
        self.assertEqual(score(.99, .8, 'nhl', 'PROP:p', P, 'legacy')['probability'], .99)
        self.assertIsNone(score(None, .8, 'nhl', 'PROP:p', P, 'legacy'))
        with self.assertRaises(ValueError): score(.8, .7, 'nba', 'PROP:p', P, 'other')

    def test_selection_floor_and_ask_fallback(self):
        self.assertFalse(eligible(.749, .75))
        self.assertTrue(eligible(.76, .75))
        self.assertFalse(eligible(.80, .80))
        self.assertFalse(eligible(.85, .75))
        self.assertFalse(eligible(.8, .75, 'exclude'))
        self.assertFalse(eligible(score(.99, .80, 'nba', 'PROP:p', P, 'leg_prob')['probability'], .80))

    def test_paper_optimization_receives_same_score_as_selection(self):
        candidate = dict(model_p=.9, ask=.8, league='nhl', market='PROP:p', inclusion='include')
        new = paper_candidate(candidate, P, 'leg_prob')
        old = paper_candidate(candidate, P, 'legacy')
        self.assertEqual(candidate['model_p'], .9)
        self.assertEqual(new['raw_model_p'], .9)
        self.assertAlmostEqual(new['model_p'], .835)
        self.assertTrue(new['policy_eligible'])
        self.assertFalse(old['policy_eligible'])
        self.assertEqual(old['model_p'], .9)


if __name__ == '__main__':
    unittest.main()
