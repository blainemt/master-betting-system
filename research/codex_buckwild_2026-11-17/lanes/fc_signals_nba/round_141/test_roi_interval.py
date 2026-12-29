import unittest
from roi_interval import roi_intervals
from roi_audit import audit


def row(game, ticker, ask, y):
    return dict(game=game, ticker=ticker, y=y, consensus_bid=ask-.02,
                consensus_ask=ask, consensus_size=2, opposite_bid=1-ask,
                opposite_ask=1-(ask-.02), opposite_size=2)


class TestRoiIntervals(unittest.TestCase):
    def test_unequal_asks_against_exact_two_game_distribution(self):
        rows = [row('g1', 'a', .2, 0), row('g1', 'b', .2, 0),
                row('g2', 'c', .8, 1), row('g2', 'd', .8, 1)]
        observed = roi_intervals(rows, draws=50000)['directions']['follow']
        exact = audit([.2, .8], [0, 1])
        self.assertAlmostEqual(observed['roi'], -.0224)
        self.assertAlmostEqual(observed['roi_ci95'][0], exact['resamples'][0]['ratio'])
        self.assertAlmostEqual(observed['roi_ci95'][1], exact['resamples'][-1]['ratio'])
        self.assertEqual(observed, roi_intervals(rows, draws=50000)['directions']['follow'])

    def test_reject_duplicate_ticker_and_sparse_input(self):
        with self.assertRaises(ValueError):
            roi_intervals([row('g1', 'same', .2, 0), row('g2', 'same', .8, 1)])
        with self.assertRaises(ValueError):
            roi_intervals([row('g1', 'x', .2, 0)])

    def test_equal_cost_control(self):
        exact = audit([.5, .5], [0, 1])
        self.assertEqual(exact['roi_ci95'], exact['fixed_denominator_ci95'])
        unequal = audit([.2, .8], [0, 1])
        self.assertNotEqual(unequal['roi_ci95'], unequal['fixed_denominator_ci95'])

if __name__ == '__main__': unittest.main()
