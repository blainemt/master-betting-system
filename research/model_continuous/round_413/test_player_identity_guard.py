import copy
import unittest

from player_identity_guard import _prior, guarded_scores


def row(obs='a', leg='l', **kw):
    result = dict(observation_id=obs, leg_id=leg, player_id='p', game='g', sport='NBA',
                  market='reb', threshold=2, period=2, seconds=500, current=1,
                  clock=.5, ignore=.6, y=1, ask=.4)
    result.update(kw)
    return result


class PlayerIdentityTests(unittest.TestCase):
    def test_prior_accepts_player_conflict_new_guard_rejects(self):
        rows = [row(), row('b', player_id='other', seconds=400)]
        self.assertEqual(_prior.guarded_scores(rows)['pooled']['all']['n'], 2)
        for case in (rows, rows[::-1]):
            with self.assertRaisesRegex(ValueError, 'inconsistent player identity'):
                guarded_scores(case)

    def test_valid_sequence_preserves_scores(self):
        rows = [row(), row('b', seconds=400)]
        self.assertEqual(guarded_scores(rows, bootstrap_draws=20, seed=3),
                         _prior.guarded_scores(rows, bootstrap_draws=20, seed=3))

    def test_distinct_players_and_legs_are_valid(self):
        rows = [row(), row('b', 'other_leg', player_id='other')]
        self.assertEqual(guarded_scores(rows), _prior.guarded_scores(rows))

    def test_same_player_can_have_distinct_legs(self):
        rows = [row(), row('b', 'other_leg', threshold=3, y=0)]
        self.assertEqual(guarded_scores(rows), _prior.guarded_scores(rows))

    def test_nonmutation_for_valid_and_invalid_batches(self):
        for rows in ([row(), row('b', seconds=400)],
                     [row(), row('b', player_id='other', seconds=400)]):
            before = copy.deepcopy(rows)
            try:
                guarded_scores(rows)
            except ValueError:
                pass
            self.assertEqual(rows, before)

    def test_prior_checks_still_apply(self):
        for rows in ([], [row(), row()], [row(current=2, clock=.9, ignore=1)],
                     [row(y=0), row('b', 'higher', threshold=3, y=1)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                guarded_scores(rows)


if __name__ == '__main__':
    unittest.main(verbosity=2)
