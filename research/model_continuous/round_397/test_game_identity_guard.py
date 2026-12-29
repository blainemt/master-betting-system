import copy
import unittest
from game_identity_guard import guarded_scores, _prior


def row(game, sport='NBA', market='pts', ask=.6):
    result = dict(game=game, sport=sport, market=market, period=2, seconds=300,
                  current=0, clock=.7, ignore=.5, y=1)
    if ask is not None:
        result['ask'] = ask
    return result


class IdentityGuardTests(unittest.TestCase):
    def test_collision_prior_merges_games_guard_rejects(self):
        rows = [row('same', 'NBA'), row('same', 'NFL', 'pass')]
        self.assertEqual(_prior.stratified_scores(rows)['pooled']['all']['n_games'], 1)
        with self.assertRaisesRegex(ValueError, 'shared across sports'):
            guarded_scores(rows)

    def test_distinct_cross_sport_games_preserve_scoring_and_bootstrap(self):
        rows = [row('nba-1'), row('nfl-1', 'NFL', 'pass'), row('nba-2', ask=None)]
        expected = _prior.stratified_scores(rows, bootstrap_draws=100, seed=7)
        actual = guarded_scores(rows, bootstrap_draws=100, seed=7)
        self.assertEqual(actual, expected)
        self.assertEqual(actual['pooled']['all']['n_games'], 3)
        self.assertEqual(actual['pooled']['matched_ask']['n'], 2)
        self.assertIn('interval_95', actual['pooled']['matched_ask'])

    def test_same_game_multiple_markets_is_allowed(self):
        rows = [row('one', market='pts'), row('one', market='reb')]
        self.assertEqual(guarded_scores(rows)['pooled']['all']['n_games'], 1)
        self.assertEqual(len(guarded_scores(rows)['strata']), 2)

    def test_malformed_rows_rejected_before_guard(self):
        for bad in ([], [None], [row('x'), {**row('y'), 'y': True}],
                    [{**row('x'), 'sport': 'NHL'}]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                guarded_scores(bad)

    def test_options_validation_and_input_immutability(self):
        rows = [row('one'), row('two', 'NFL', 'pass')]
        old = copy.deepcopy(rows)
        guarded_scores(rows, bootstrap_draws=20, seed=4)
        self.assertEqual(rows, old)
        for options in ({'bootstrap_draws': True}, {'seed': True}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                guarded_scores(rows, **options)
        collision = [row('same'), row('same', 'NFL', 'pass')]
        old = copy.deepcopy(collision)
        with self.assertRaises(ValueError):
            guarded_scores(collision)
        self.assertEqual(collision, old)


if __name__ == '__main__':
    unittest.main()
