import copy
import unittest
from ladder_guard import guarded_scores, _prior


def row(obs='a', leg='l', **kw):
    result = dict(observation_id=obs, leg_id=leg, player_id='p', game='g', sport='NBA',
                  market='reb', threshold=2, period=2, seconds=500, current=1,
                  clock=.5, ignore=.6, y=1, ask=.4)
    result.update(kw)
    return result


class LadderTests(unittest.TestCase):
    def test_higher_win_lower_loss(self):
        rows = [row(y=0), row('b', 'h', threshold=3, y=1)]
        self.assertEqual(_prior.guarded_scores(rows)['pooled']['all']['n'], 2)
        for case in (rows, rows[::-1]):
            with self.assertRaisesRegex(ValueError, 'contradictory'):
                guarded_scores(case)

    def test_equal_threshold_conflicting_outcome(self):
        rows = [row(), row('b', 'other', y=0)]
        with self.assertRaisesRegex(ValueError, 'contradictory'):
            guarded_scores(rows)

    def test_valid_ladders_preserve_prior(self):
        for rows in ([row(), row('b', 'h', threshold=3, y=0)],
                     [row(), row('b', 'same', y=1)],
                     [row(y=0), row('b', 'h', threshold=3, y=0)]):
            for case in (rows, rows[::-1]):
                self.assertEqual(guarded_scores(case, bootstrap_draws=20, seed=3),
                                 _prior.guarded_scores(case, bootstrap_draws=20, seed=3))

    def test_separate_identities(self):
        for changes in (dict(player_id='other'), dict(game='other'), dict(market='ast')):
            rows = [row(y=0), row('b', 'h', threshold=3, y=1, **changes)]
            self.assertEqual(guarded_scores(rows)['pooled']['all']['n'], 2)

    def test_player_id_is_required_and_canonical(self):
        for player in (None, '', ' p ', 17):
            with self.subTest(player=player), self.assertRaisesRegex(ValueError, 'player_id'):
                guarded_scores([row(player_id=player)])

    def test_inputs_not_mutated(self):
        for rows in ([row(), row('b', 'h', threshold=3, y=0)],
                     [row(y=0), row('b', 'h', threshold=3, y=1)]):
            original = copy.deepcopy(rows)
            try:
                guarded_scores(rows)
            except ValueError:
                pass
            self.assertEqual(rows, original)

    def test_prior_checks_still_apply(self):
        for rows in ([], [row(), row()], [row(current=2, clock=.9, ignore=1)],
                     [row(current=1), row('b', seconds=400, current=0)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                guarded_scores(rows)


if __name__ == '__main__':
    unittest.main(verbosity=2)
