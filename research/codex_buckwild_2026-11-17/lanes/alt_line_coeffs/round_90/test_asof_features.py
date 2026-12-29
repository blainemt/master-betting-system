import unittest
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from asof_features import features

D = date(2025, 1, 20)
T = datetime(2025, 1, 20, 22, tzinfo=timezone.utc)


def row(team, n, pf=70, pa=65):
    day = D - timedelta(days=n)
    return {'game_id': f'{team}-{n}', 'team_id': team, 'game_date': day,
            'known_at': datetime.combine(day, datetime.min.time(), timezone.utc) + timedelta(hours=23),
            'points_for': pf, 'points_against': pa}


def build(rows, coaches=()):
    return features(rows, coaches, team='A', opponent='B', game_date=D, decision_at=T)


class AsOfTests(unittest.TestCase):
    def test_no_target_future_or_late_known(self):
        base = [row('A', n, 60 + n) for n in range(1, 7)] + [row('B', n, pa=55 + n) for n in range(1, 7)]
        expected = build(base)
        target = row('A', 0, 999, 999)
        future = row('B', -1, 999, 999)
        late = row('A', 8, 999, 999)
        late['known_at'] = T + timedelta(seconds=1)
        self.assertEqual(build(base + [target, future, late]), expected)
        # Even an allegedly early known-at time cannot authorize same-day data.
        target['known_at'] = T - timedelta(hours=1)
        self.assertEqual(build(base + [target]), expected)

    def test_known_at_equal_and_coach_asof(self):
        prior = row('A', 1)
        prior['known_at'] = T
        coaches = [{'team_id': 'A', 'coach_id': 'old', 'known_at': T - timedelta(days=1)},
                   {'team_id': 'A', 'coach_id': 'future', 'known_at': T + timedelta(seconds=1)}]
        out = build([prior], coaches)
        self.assertEqual(out['coach_id'], 'old')
        self.assertEqual(out['b2b'], 1)
        self.assertEqual(out['games_last_6_days'], 1)

    def test_missing_and_matchup(self):
        out = build([row('A', 2)] + [row('B', n, pa=50 + n) for n in range(1, 6)])
        self.assertIsNone(out['streak_last5_minus_last30'])
        self.assertIsNone(out['f_ewm3_points'])
        self.assertEqual(out['opponent_points_allowed_last15'], 53)
        self.assertEqual(out['b2b'], 0)
        self.assertIsNone(build([])['b2b'])
        self.assertIsNone(build([])['games_last_6_days'])
        self.assertIsNone(build([])['opponent_points_allowed_last15'])

    def test_streak_and_ewm_order(self):
        rows = [row('A', n, 100 - 10*n) for n in range(1, 7)]
        out = build(list(reversed(rows)))
        self.assertEqual(out['games_last_6_days'], 6)
        self.assertEqual(out['streak_last5_minus_last30'], 5)
        self.assertEqual(out['f_ewm3_points'], 80.3125)

    def test_duplicates_and_naive_rejected(self):
        item = row('A', 1)
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            build([item, deepcopy(item)])
        same_day = row('A', 1)
        same_day['game_id'] = 'another'
        with self.assertRaisesRegex(ValueError, 'multiple games'):
            build([item, same_day])
        item['known_at'] = datetime(2025, 1, 19)
        with self.assertRaisesRegex(ValueError, 'timezone'):
            build([item])
        with self.assertRaisesRegex(ValueError, 'timezone'):
            features([], [], team='A', opponent='B', game_date=D, decision_at='2025-01-20T12:00:00')

    def test_coach_timestamp_conflicts_rejected(self):
        rows = [{'team_id': 'A', 'coach_id': c, 'known_at': T} for c in ['one', 'two']]
        with self.assertRaisesRegex(ValueError, 'ambiguous coach'):
            build([], rows)

if __name__ == '__main__':
    unittest.main()
