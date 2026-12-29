"""Synthetic examples only; no research data or forward outcomes are read."""
import math
import unittest

import paper_score_math as m


class PaperScoreMathTests(unittest.TestCase):
    def test_selection_includes_negative_edges_and_breaks_ties(self):
        base = {'family': 'winner', 'game_id': 42, 'p': .4, 'ask': .5}
        rows = [{**base, 'ticker': 'B', 'side': 'YES'},
                {**base, 'ticker': 'A', 'side': 'NO'},
                {**base, 'ticker': 'A', 'side': 'YES'}]
        self.assertEqual(m.select_sides(rows), [rows[-1]])

    def test_decimal_equal_edges_follow_ticker_tiebreak(self):
        base = {'family': 'winner', 'game_id': 42, 'side': 'YES'}
        rows = [{**base, 'ticker': 'A', 'p': .7, 'ask': .6},
                {**base, 'ticker': 'B', 'p': .8, 'ask': .7}]
        self.assertEqual(m.select_sides(rows)[0]['ticker'], 'A')

    def test_score_and_calibration(self):
        rows = [{'p': .75, 'ask': .8, 'mid': .7, 'y': 1},
                {'p': .85, 'ask': .9, 'mid': .8, 'y': 0}]
        scores = m.probability_scores(rows)
        self.assertAlmostEqual(scores['model']['log_loss'], -(math.log(.75)+math.log(.15))/2)
        self.assertAlmostEqual(scores['ask']['brier'], (.2**2+.9**2)/2)
        self.assertEqual(m.calibration(rows)['0.70-0.80']['hits'], 1)
        self.assertEqual(m.calibration(rows)['0.80-0.90']['hit_rate'], 0)

    def test_fee_and_holm_with_unavailable_test(self):
        self.assertEqual(m.fee(.5), .02)
        self.assertEqual(m.fee(.1), .01)
        self.assertEqual(m.holm({'winner': .01, 'spread': .04, 'total': None}),
                         {'winner': .03, 'spread': .08, 'total': None})

    def test_date_gate_exact_threshold_and_determinism(self):
        rows = [{'family': 'winner', 'p': .8, 'ask': .75,
                 'date_pt': f'2026-12-{i+1:02}', 'y': i % 2}
                for i in range(14)]
        full = m.entry_tests(rows)
        self.assertEqual(full, m.entry_tests(rows))
        self.assertEqual(full['winner']['entries'], 14)
        self.assertEqual(full['winner']['dates'], 14)
        self.assertIsNotNone(full['winner']['holm_p'])
        self.assertIsNone(m.entry_tests(rows[:-1])['winner']['holm_p'])
        self.assertIsNone(full['spread']['holm_p'])

    def test_degenerate_bootstrap_and_empty(self):
        rows = [{'family': 'winner', 'p': .8, 'ask': .75,
                 'date_pt': f'2026-12-{i+1:02}', 'y': 1} for i in range(14)]
        self.assertIsNone(m.entry_tests(rows)['winner']['holm_p'])
        self.assertIsNone(m.probability_scores([]))
        with self.assertRaises(ValueError):
            m.probability_scores([{'p': 1., 'ask': .5, 'mid': .5, 'y': 1}])


if __name__ == '__main__':
    unittest.main()
