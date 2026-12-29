import copy
import unittest
from sequence_guard import guarded_scores, _prior


def row(obs='a', leg='l', **kw):
    r = dict(observation_id=obs, leg_id=leg, game='g', sport='NBA', market='reb',
             threshold=5, period=2, seconds=500, current=1, clock=.5, ignore=.6, y=1, ask=.4)
    r.update(kw)
    return r


class SequenceTests(unittest.TestCase):
    def test_decrease_within_period(self):
        rows = [row(current=2), row('b', seconds=200, current=1)]
        self.assertEqual(_prior.guarded_scores(rows)['pooled']['all']['n'], 2)
        with self.assertRaisesRegex(ValueError, 'decreases'):
            guarded_scores(rows)

    def test_decrease_across_period_and_overtime(self):
        for p1, p2, s2 in [(2, 3, 720), (4, 5, 300), (5, 6, 300)]:
            rows = [row(period=p1, seconds=0, current=3), row('b', period=p2, seconds=s2, current=2)]
            with self.subTest(p1=p1):
                self.assertEqual(_prior.guarded_scores(rows)['pooled']['all']['n'], 2)
                with self.assertRaisesRegex(ValueError, 'decreases'):
                    guarded_scores(rows)

    def test_same_clock_ambiguous(self):
        rows = [row(), row('b', current=2)]
        self.assertEqual(_prior.guarded_scores(rows)['pooled']['all']['n'], 2)
        for order in (rows, rows[::-1]):
            with self.assertRaisesRegex(ValueError, 'ambiguous'):
                guarded_scores(order)

    def test_valid_ties_and_reversed_input_preserve_prior(self):
        rows = [row('c', period=3, seconds=720, current=3), row('b', current=1), row('a')]
        self.assertEqual(guarded_scores(rows, bootstrap_draws=20, seed=2),
                         _prior.guarded_scores(rows, bootstrap_draws=20, seed=2))

    def test_independent_legs(self):
        rows = [row(current=3), row('b', 'other', seconds=200, current=1)]
        self.assertEqual(guarded_scores(rows)['pooled']['all']['n'], 2)

    def test_input_unchanged(self):
        for rows in ([row(), row('b', seconds=400, current=2)],
                     [row(current=2), row('b', seconds=400, current=1)]):
            original = copy.deepcopy(rows)
            try:
                guarded_scores(rows)
            except ValueError:
                pass
            self.assertEqual(rows, original)

    def test_prior_guards_retained(self):
        for rows in ([], [row(), row()], [row(current=5, clock=.9, ignore=1)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                guarded_scores(rows)


if __name__ == '__main__':
    unittest.main(verbosity=2)
