import math
import unittest
from reliability import reliability


def row(**kw):
    r = dict(sport='NBA', market='reb', game='g1', period=4, seconds=360,
             current=0, y=1, clock=.6, ignore=.8)
    r.update(kw)
    return r


def cells(rows):
    return {r['cell']: r for r in reliability(rows)}


class ReliabilityTests(unittest.TestCase):
    def test_overlap_and_exact_boundary(self):
        result = cells([row()])
        self.assertEqual(set(result), {'Q4', 'Q4_last_6', 'fox'})
        self.assertEqual(result['Q4_last_6']['n'], 1)
        self.assertEqual(result['fox']['hit_rate'], 1)

    def test_exclusive_six_and_fox(self):
        result = cells([row(seconds=361, ignore=.7999), row(seconds=720, current=1)])
        self.assertEqual(set(result), {'Q4'})
        self.assertEqual(result['Q4']['n'], 2)

    def test_arithmetic_and_partial_asks(self):
        result = cells([row(ask=.7), row(game='g2', y=0, clock=.2, ignore=.6)])['Q4']
        self.assertEqual((result['n'], result['n_games'], result['n_ask']), (2, 2, 1))
        self.assertAlmostEqual(result['mean_clock'], .4)
        self.assertAlmostEqual(result['mean_ignore'], .7)
        self.assertAlmostEqual(result['mean_ask'], .7)
        self.assertEqual(result['hit_rate'], .5)

    def test_missing_ask_and_multiple_strata(self):
        out = reliability([row(period=1), row(sport='NFL', market='pts', period=2, seconds=900)])
        self.assertEqual(len(out), 4)
        self.assertTrue(all(x['n_ask'] == 0 and x['mean_ask'] is None for x in out))
        self.assertEqual({(x['sport'], x['market']) for x in out}, {('NBA', 'reb'), ('NFL', 'pts')})

    def test_periods_and_overtime(self):
        result = cells([row(period=p, seconds=0, current=1) for p in (1, 2, 3, 4, 5, 6)])
        self.assertEqual(set(result), {'Q1', 'Q2', 'Q3', 'Q4', 'Q4_last_6', 'OT'})
        self.assertEqual(result['OT']['n'], 2)
        self.assertEqual(result['Q4_last_6']['n'], 1)
        self.assertEqual(set(cells([row(period=5, seconds=300)])), {'OT', 'fox'})

    def test_invalid_clock_or_overtime(self):
        for r in (row(seconds=721), row(period=5, seconds=301), row(sport='NFL', seconds=901),
                  row(sport='NFL', period=5), row(seconds=-1), row(period=0), row(seconds=True)):
            with self.subTest(r=r), self.assertRaises(ValueError):
                reliability([r])

    def test_invalid_probabilities(self):
        for key, value in [('clock', -0.1), ('ignore', math.nan), ('ask', None), ('ask', math.inf), ('ask', 1.01), ('clock', True)]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                reliability([row(**{key: value})])

    def test_invalid_fields(self):
        for r in (row(sport='NHL'), row(market=''), row(game='  '), row(y=2), row(y=True), row(current=-1), row(current=0.5)):
            with self.subTest(r=r), self.assertRaises(ValueError):
                reliability([r])
        for rows in ([], [None], None):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                reliability(rows)


if __name__ == '__main__':
    unittest.main(verbosity=2)
