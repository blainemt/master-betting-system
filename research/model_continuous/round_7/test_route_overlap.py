import copy
import unittest
from route_overlap import mean_overlap


def fixture():
    def play(i, a, b):
        return {'play_id': str(i), 'routes': {'a': a, 'b': b}}
    return [dict(game_id=str(i), ended_at='2026-10-01T22:00:00Z',
                 received_at='2026-10-02T00:00:00Z', active={'a': True, 'b': True},
                 pass_plays=[play(1, True, True), play(2, True, False), play(3, False, False)])
            for i in range(3)]


class OverlapTests(unittest.TestCase):
    def test_mean_is_equal_game_weight_not_pooled(self):
        games = fixture()
        games[0]['pass_plays'] = [{'play_id': 'x', 'routes': {'a': True, 'b': True}}]
        self.assertAlmostEqual(mean_overlap(games, 'a', 'b', '2026-10-03T00:00:00Z'), 2/3)

    def test_unknown_route_is_not_zero(self):
        games = fixture()
        del games[0]['pass_plays'][0]['routes']['b']
        with self.assertRaises(ValueError): mean_overlap(games, 'a', 'b', '2026-10-03T00:00:00Z')

    def test_late_or_naive_receipts_rejected(self):
        for time in ('2026-10-04T00:00:00Z', '2026-10-02T00:00:00', '2026-10-01T21:00:00Z'):
            games = fixture(); games[0]['received_at'] = time
            with self.assertRaises(ValueError): mean_overlap(games, 'a', 'b', '2026-10-03T00:00:00Z')

    def test_duplicate_and_inactive_rejected(self):
        games = fixture(); games[1]['game_id'] = games[0]['game_id']
        with self.assertRaises(ValueError): mean_overlap(games, 'a', 'b', '2026-10-03T00:00:00Z')
        games = fixture(); games[1]['active']['b'] = False
        with self.assertRaises(ValueError): mean_overlap(games, 'a', 'b', '2026-10-03T00:00:00Z')
        games = fixture(); games[0]['pass_plays'].append(copy.deepcopy(games[0]['pass_plays'][0]))
        with self.assertRaises(ValueError): mean_overlap(games, 'a', 'b', '2026-10-03T00:00:00Z')

    def test_zero_denominator_and_same_receiver_rejected(self):
        games = fixture()
        games[0]['pass_plays'] = [{'play_id': 'x', 'routes': {'a': False, 'b': False}}]
        with self.assertRaises(ValueError): mean_overlap(games, 'a', 'b', '2026-10-03T00:00:00Z')
        with self.assertRaises(ValueError): mean_overlap(fixture(), 'a', 'a', '2026-10-03T00:00:00Z')

    def test_too_few_and_future_game_rejected(self):
        games = fixture()
        with self.assertRaises(ValueError): mean_overlap(games[:2], 'a', 'b', '2026-10-03T00:00:00Z')
        games[0]['ended_at'] = '2026-10-03T00:00:00Z'
        with self.assertRaises(ValueError): mean_overlap(games, 'a', 'b', '2026-10-03T00:00:00Z')


if __name__ == '__main__':
    unittest.main()
