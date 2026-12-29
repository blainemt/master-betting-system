import copy
import unittest

from score_guard import guarded_scores, _prior


def row(observation='o1', leg='l1', **kwargs):
    return dict(dict(observation_id=observation, leg_id=leg, game='g1', sport='NBA',
                     market='reb', threshold=2, period=2, seconds=300, current=0,
                     clock=.7, ignore=.8, y=1, ask=.6), **kwargs)


class ScoreGuardTests(unittest.TestCase):
    def test_valid_same_leg_snapshots_preserve_prior_output(self):
        rows = [row(), row('o2', current=2, clock=1., ignore=1.),
                row('o3', 'l2', game='g2', y=0, ask=.5)]
        expected = _prior.guarded_scores(rows, bootstrap_draws=30, seed=3)
        self.assertEqual(guarded_scores(rows, bootstrap_draws=30, seed=3), expected)
        self.assertEqual(expected['pooled']['all']['n'], 3)

    def test_duplicate_observation_prior_accepts_guard_rejects(self):
        rows = [row(), row()]
        self.assertEqual(_prior.guarded_scores(rows)['pooled']['all']['n'], 2)
        with self.assertRaisesRegex(ValueError, 'duplicate observation'):
            guarded_scores(rows)

    def test_inconsistent_leg_identity_or_outcome(self):
        for field, value in [('game', 'g2'), ('sport', 'NFL'), ('market', 'pts'),
                             ('threshold', 3), ('y', 0)]:
            changes = {field: value}
            if field == 'sport':
                changes['game'] = 'g2'  # The prior scorer already rejects shared cross-sport game IDs.
            rows = [row(), row('o2', **changes)]
            with self.subTest(field=field):
                self.assertEqual(_prior.guarded_scores(rows)['pooled']['all']['n'], 2)
                with self.assertRaisesRegex(ValueError, 'inconsistent leg'):
                    guarded_scores(rows)

    def test_reached_threshold_contradictions(self):
        for changes in ({'clock': .9}, {'ignore': .9}, {'y': 0}):
            base = dict(current=2, clock=1., ignore=1., y=1)
            base.update(changes)
            rows = [row(**base)]
            with self.subTest(changes=changes):
                self.assertEqual(_prior.guarded_scores(rows)['pooled']['all']['n'], 1)
                with self.assertRaisesRegex(ValueError, 'reached threshold'):
                    guarded_scores(rows)

    def test_bad_ids_and_thresholds(self):
        for field, values in [('observation_id', ['', ' a', None, 1]),
                              ('leg_id', ['', 'a ', None, 1]),
                              ('threshold', [0, -1, True, 1.5, None])]:
            for value in values:
                candidate = row()
                candidate[field] = value
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    guarded_scores([candidate])

    def test_input_unchanged_on_success_and_rejection(self):
        for rows in ([row()], [row(), row()]):
            old = copy.deepcopy(rows)
            try:
                guarded_scores(rows)
            except ValueError:
                pass
            self.assertEqual(rows, old)

    def test_prior_validation_retained(self):
        for rows in ([], [None], [row(y=True)], [row(sport='NHL')]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                guarded_scores(rows)
        with self.assertRaises(ValueError):
            guarded_scores([row()], bootstrap_draws=True)


if __name__ == '__main__':
    unittest.main()
