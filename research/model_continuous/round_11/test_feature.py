import copy
import unittest
from feature import lost_share

ISSUED = '2026-11-28T20:00:00+00:00'


def fixture():
    return [{'game_id': str(i), 'completed_at': '2026-11-20T00:00:00Z',
             'received_at': '2026-11-20T01:00:00Z', 'complete': True,
             'chances': [{'chance_id': '1', 'defenders': ['a', 'b', 'c', 'd', 'e']},
                         {'chance_id': '2', 'defenders': ['f', 'g', 'h', 'i', 'j']}]} for i in range(10)]


class FeatureTest(unittest.TestCase):
    def test_union_does_not_double_count_overlapping_centers(self):
        self.assertEqual(lost_share(fixture(), ['a', 'b'], ISSUED),
                         {'exposed_chances': 10, 'total_chances': 20, 'lost_share': .5})

    def test_zero_is_valid(self):
        self.assertEqual(lost_share(fixture(), ['z'], ISSUED)['lost_share'], 0)

    def test_missing_game_rejected(self):
        with self.assertRaises(ValueError): lost_share(fixture()[:-1], ['a'], ISSUED)

    def test_duplicate_game_or_chance_rejected(self):
        g = fixture(); g[1]['game_id'] = g[0]['game_id']
        with self.assertRaises(ValueError): lost_share(g, ['a'], ISSUED)
        g = fixture(); g[0]['chances'].append(copy.deepcopy(g[0]['chances'][0]))
        with self.assertRaises(ValueError): lost_share(g, ['a'], ISSUED)

    def test_late_or_ambiguous_timestamps_rejected(self):
        for field, value in [('completed_at', ISSUED), ('received_at', '2026-11-28T20:00:01Z'),
                             ('received_at', '2026-11-20T01:00:00')]:
            g = fixture(); g[0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                lost_share(g, ['a'], ISSUED)

    def test_bad_lineup_and_unknown_completeness_rejected(self):
        for bad in [['a', 'a', 'c', 'd', 'e'], ['a', 'b'], ['a', 'b', 'c', 'd', None]]:
            g = fixture(); g[0]['chances'][0]['defenders'] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError): lost_share(g, ['a'], ISSUED)
        g = fixture(); g[0]['complete'] = False
        with self.assertRaises(ValueError): lost_share(g, ['a'], ISSUED)

    def test_unknown_absences_rejected(self):
        for absent in [[], ['a', 'a'], ['']]:
            with self.subTest(absent=absent), self.assertRaises(ValueError): lost_share(fixture(), absent, ISSUED)

    def test_pooled_not_average_of_game_shares(self):
        g = fixture(); g[0]['chances'].append({'chance_id': '3', 'defenders': ['a', 'b', 'c', 'd', 'e']})
        result = lost_share(g, ['a'], ISSUED)
        self.assertEqual((result['exposed_chances'], result['total_chances']), (11, 21))
        self.assertAlmostEqual(result['lost_share'], 11 / 21)


if __name__ == '__main__': unittest.main()
