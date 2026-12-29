import math
import unittest
from paired_reliability import paired_reliability


def row(**changes):
    r = dict(sport='NBA', market='reb', game='a', period=4, seconds=360,
             current=0, y=1, clock=.6, ignore=.8)
    r.update(changes)
    return r


def cell(rows, name='Q4'):
    return next(x for x in paired_reliability(rows) if x['cell'] == name)


class PairedReliabilityTests(unittest.TestCase):
    def test_partial_asks_use_same_rows(self):
        result = cell([row(ask=.7), row(game='b', y=0, clock=.2, ignore=.6)])
        self.assertEqual(result['all']['n'], 2)
        self.assertAlmostEqual(result['all']['hit_rate'], .5)
        self.assertEqual(result['matched_ask'], dict(n=1, n_games=1, mean_clock=.6,
                         mean_ignore=.8, mean_ask=.7, hit_rate=1.0))

    def test_no_asks_reports_nulls(self):
        matched = cell([row(), row(game='b')])['matched_ask']
        self.assertEqual(matched, dict(n=0, n_games=0, mean_clock=None,
                         mean_ignore=None, mean_ask=None, hit_rate=None))

    def test_complete_asks_and_game_counts(self):
        result = cell([row(ask=.7), row(game='a', ask=.5, y=0, clock=.2, ignore=.6),
                       row(game='b', ask=.6, y=0, clock=.4, ignore=.7)])
        self.assertEqual(result['matched_ask']['n'], 3)
        self.assertEqual(result['matched_ask']['n_games'], 2)
        for name in ('mean_clock', 'mean_ignore', 'hit_rate'):
            self.assertAlmostEqual(result['matched_ask'][name], result['all'][name])
        self.assertAlmostEqual(result['matched_ask']['mean_ask'], .6)
        self.assertAlmostEqual(result['matched_ask']['hit_rate'], 1/3)

    def test_overlapping_cells_select_independently(self):
        rows = [row(ask=.7), row(game='b', seconds=361, ignore=.7, ask=.4),
                row(game='c', current=1)]
        self.assertEqual(cell(rows)['matched_ask']['n'], 2)
        self.assertEqual(cell(rows, 'Q4_last_6')['matched_ask']['n'], 1)
        self.assertEqual(cell(rows, 'fox')['matched_ask']['n'], 1)
        self.assertEqual(cell(rows, 'fox')['all']['n'], 1)

    def test_invalid_unpriced_rows_cannot_hide(self):
        with self.assertRaises(ValueError):
            paired_reliability([row(ask=.7), row(game='b', y=2)])

    def test_invalid_asks_are_rejected(self):
        for ask in (None, math.nan, -0.1, 1.1, True):
            with self.subTest(ask=ask), self.assertRaises(ValueError):
                paired_reliability([row(ask=ask)])

    def test_multiple_sports_and_no_ask_in_one_cell(self):
        out = paired_reliability([row(ask=.7), row(sport='NFL', market='yards', period=1, seconds=900)])
        nfl = next(x for x in out if x['sport'] == 'NFL' and x['cell'] == 'Q1')
        self.assertEqual(nfl['matched_ask']['n'], 0)
        self.assertEqual(nfl['all']['n'], 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
