import math
import unittest
from recal import fit, predict
from datetime import datetime, timedelta, timezone
from study import available_before


class RecalTests(unittest.TestCase):
    def test_identity_for_unseen_sport_and_parent_fallback(self):
        model = fit([dict(sport='nba', market='points', side='NO', p=.8, y=0)] * 20)
        self.assertEqual(predict(.8, 'nfl', 'points', 'NO', model), .8)
        self.assertEqual(predict(1e-15, 'nfl', 'points', 'NO', model), 1e-15)
        q = predict(.8, 'nba', 'missing', 'YES', model)
        self.assertLess(q, .8)
        self.assertGreater(q, 0)

    def test_group_shrink_direction_and_monotonicity(self):
        rows = [dict(sport='nba', market='points', side='NO', p=.8, y=0)] * 100
        rows += [dict(sport='nba', market='assists', side='YES', p=.8, y=1)] * 100
        model = fit(rows)
        self.assertLess(predict(.8, 'nba', 'points', 'NO', model), .8)
        self.assertGreater(predict(.8, 'nba', 'assists', 'YES', model), predict(.8, 'nba', 'missing', 'YES', model))
        self.assertLess(predict(.7, 'nba', 'points', 'NO', model), predict(.9, 'nba', 'points', 'NO', model))
        self.assertEqual(model, fit(rows))

    def test_training_cutoff_uses_only_earlier_grades(self):
        cutoff = datetime(2026, 10, 29, tzinfo=timezone.utc)
        prior = {'issue': cutoff - timedelta(days=2), 'grade': cutoff - timedelta(seconds=1)}
        late = {'issue': cutoff - timedelta(days=2), 'grade': cutoff}
        future = {'issue': cutoff, 'grade': cutoff - timedelta(days=1)}
        self.assertEqual(available_before([prior, late, future], cutoff), [prior])

    def test_validation_and_extremes(self):
        for p in (0, 1, float('nan'), float('inf')):
            with self.assertRaises(ValueError): predict(p, 'nba', 'p', 'YES', fit([]))
        with self.assertRaises(ValueError): fit([dict(sport='nba', market='p', side='YES', p=.5, y=2)])
        self.assertTrue(math.isfinite(predict(1e-15, 'nba', 'p', 'YES', fit([]))))


if __name__ == '__main__': unittest.main()
