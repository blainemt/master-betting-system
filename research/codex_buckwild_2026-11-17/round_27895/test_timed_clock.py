import unittest

from timed_clock import compare, walk_forward


def row(game, day, outcome, kickoff, observed, final, **changes):
    data = {'game_id': game, 'state_id': 's1', 'date': day, 'home_win': outcome,
            'kickoff_at': kickoff, 'observed_at': observed, 'final_available_at': final,
            'score_diff': 0, 'seconds_remaining': 3300, 'home_possession': 1,
            'period': 1, 'home_spread': -3.5}
    data.update(changes)
    return data


def fixture():
    return [
        row('a', '2025-01-01', 0, '2025-01-01T01:00:00Z', '2025-01-01T01:10:00Z', '2025-01-01T03:00:00Z'),
        row('b', '2025-01-01', 1, '2025-01-01T04:00:00Z', '2025-01-01T04:10:00Z', '2025-01-01T06:00:00Z'),
        row('late', '2025-01-02', 1, '2025-01-02T23:00:00Z', '2025-01-02T23:10:00Z', '2025-01-03T01:00:00Z'),
        row('c', '2025-01-03', 0, '2025-01-03T00:30:00Z', '2025-01-03T01:00:00Z', '2025-01-03T03:00:00Z'),
        row('d', '2025-01-03', 1, '2025-01-03T02:00:00Z', '2025-01-03T02:10:00Z', '2025-01-03T04:00:00Z'),
    ]


class TimingTests(unittest.TestCase):
    def test_late_final_and_equal_cutoff_excluded(self):
        predictions, folds = walk_forward(fixture(), min_train_games=2)
        fold = next(f for f in folds if f['test_date'] == '2025-01-03')
        self.assertEqual(fold['train_games'], ['a', 'b'])
        self.assertEqual(fold['test_games'], ['c', 'd'])
        self.assertEqual(fold['cutoff'], '2025-01-03T01:00:00+00:00')
        self.assertGreaterEqual(len(predictions), 2)
        self.assertEqual(compare(predictions, draws=100)['n_games'], 3)

    def test_ineligible_outcome_cannot_change_predictions(self):
        first = fixture()
        second = fixture()
        second[2]['home_win'] = 0
        p1, _ = walk_forward(first, min_train_games=2)
        p2, _ = walk_forward(second, min_train_games=2)
        self.assertEqual([p for p in p1 if p['date'] == '2025-01-03'],
                         [p for p in p2 if p['date'] == '2025-01-03'])

    def test_final_before_cutoff_enters_training(self):
        data = fixture()
        data[2]['final_available_at'] = '2025-01-03T00:59:59Z'
        _, folds = walk_forward(data, min_train_games=2)
        self.assertEqual(next(f for f in folds if f['test_date'] == '2025-01-03')['train_games'],
                         ['a', 'b', 'late'])

    def test_bad_timestamps_rejected(self):
        for field, value in [('observed_at', '2025-01-03T01:00:00'),
                             ('observed_at', '2025-01-03T01:00:00-08:00'),
                             ('observed_at', '2025-01-03T03:00:00Z'),
                             ('kickoff_at', '2025-01-02T00:00:00Z'),
                             ('final_available_at', None)]:
            data = fixture()
            data[3][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                walk_forward(data, min_train_games=2)

    def test_inconsistent_game_timing_rejected(self):
        data = fixture()
        second = dict(data[3], state_id='s2', final_available_at='2025-01-03T03:01:00Z')
        with self.assertRaises(ValueError):
            walk_forward(data + [second], min_train_games=2)


if __name__ == '__main__':
    unittest.main()
