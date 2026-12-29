import unittest
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from player_features import player_features

DAY = date(2025, 1, 20)
NOW = datetime(2025, 1, 20, 21, tzinfo=timezone.utc)


def row(n, points=None, player='one'):
    d = DAY - timedelta(days=n)
    return {'player_id': player, 'game_id': 'g' + str(n), 'team_id': 'A',
            'game_date': d, 'known_at': datetime.combine(d, datetime.min.time(), timezone.utc),
            'points': n if points is None else points, 'minutes': 30 + n}


def calc(rows):
    return player_features(rows, player_id='one', game_date=DAY, decision_at=NOW)


class PlayerFeatureTests(unittest.TestCase):
    def test_target_future_late_and_unrelated_player_cannot_leak(self):
        rows = [row(i) for i in range(1, 7)]
        expected = calc(rows)
        late = row(7, 999)
        late['known_at'] = NOW + timedelta(microseconds=1)
        target = row(0, 999)
        target['known_at'] = NOW - timedelta(days=3)
        future = row(-1, 999)
        other = row(8, 999, 'other')
        self.assertEqual(calc(rows + [late, target, future, other]), expected)

    def test_equal_timestamp_and_trade(self):
        a = row(2)
        b = row(1)
        b['known_at'] = NOW
        b['team_id'] = 'B'
        out = calc([b, a])
        self.assertEqual(out['player_prior_appearances'], 2)
        self.assertEqual(out['latest_observed_team'], 'B')
        self.assertIsNone(out['player_f_ewm3_points'])
        self.assertIsNone(calc([])['latest_observed_team'])

    def test_ewm_trend_and_explicit_zero(self):
        rows = [row(n, 6-n) for n in range(1, 7)]
        out = calc(rows[::-1])
        self.assertEqual(out['player_f_ewm3_points'], 4.03125)
        self.assertEqual(out['player_f_ewm3_minutes'], 31.96875)
        self.assertEqual(out['player_points_last5_minus_last30'], 0.5)
        self.assertEqual(out['player_prior_appearances'], 6)
        self.assertEqual(calc(rows), out)

    def test_at_most_30_appearances(self):
        rows = [row(n, 1000 if n == 31 else 0) for n in range(1, 32)]
        out = calc(rows)
        self.assertEqual(out['player_prior_appearances'], 31)
        self.assertEqual(out['player_f_ewm3_points'], 0)
        self.assertEqual(out['player_points_last5_minus_last30'], 0)

    def test_duplicates_and_unordered_same_day_rejected(self):
        a = row(1)
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            calc([a, deepcopy(a)])
        b = deepcopy(a)
        b['game_id'] = 'different'
        with self.assertRaisesRegex(ValueError, 'multiple'):
            calc([a, b])

    def test_bad_timestamps_and_numeric_fields(self):
        for field, value in [('known_at', None), ('known_at', datetime(2025, 1, 1)),
                             ('points', -1), ('points', float('nan')), ('points', True),
                             ('minutes', 0), ('minutes', float('inf'))]:
            bad = row(1)
            bad[field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                calc([bad])
        with self.assertRaisesRegex(ValueError, 'timezone'):
            player_features([], player_id='one', game_date=DAY, decision_at='2025-01-20T12:00:00')

    def test_missing_known_at_is_not_assumed(self):
        bad = row(1)
        del bad['known_at']
        with self.assertRaises(KeyError):
            calc([bad])


if __name__ == '__main__':
    unittest.main()
