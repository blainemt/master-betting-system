"""Synthetic only: no saved forecasts, prices, or outcomes."""
import unittest
from datetime import date, timedelta
from ncaab_score_math import fee, holm, select_sides, summarize


def row(game='g', family='winner', ticker='A', side='YES', model=.75, ask=.70, midpoint=.68, outcome=1, day='2026-12-01'):
    return dict(game_id=game, family=family, ticker=ticker, side=side, model=model,
                ask=ask, midpoint=midpoint, outcome=outcome, date_pt=day)

class ScoreMathTest(unittest.TestCase):
    def test_selection_is_outcome_blind_and_ties_are_deterministic(self):
        rows = [row(ticker='B', side='YES', outcome=1), row(ticker='A', side='NO', outcome=0), row(ticker='A', side='YES', outcome=1)]
        self.assertEqual(select_sides(rows)[0]['side'], 'YES')
        rows[2]['outcome'] = 0
        self.assertEqual(select_sides(rows)[0]['side'], 'YES')
        with self.assertRaises(ValueError):
            select_sides([rows[0], rows[0]])

    def test_fee_and_holm_with_unavailable_test(self):
        self.assertAlmostEqual(fee(.5), .02)
        self.assertAlmostEqual(fee(.7), .02)
        self.assertEqual(holm([.01, None, .03]), [.03, None, .06])

    def test_scores_selection_fee_and_date_gate(self):
        rows = [row(game=str(i), day=(date(2026,12,1)+timedelta(days=i)).isoformat(), outcome=i % 2) for i in range(14)]
        result = summarize(rows, replicates=1000)
        a = result['winner']
        self.assertEqual((a['n'], a['entries'], a['entry_dates']), (14, 14, 14))
        self.assertAlmostEqual(a['scores']['model']['brier'], .3125)
        self.assertAlmostEqual(a['entry_net'], 7 - 14 * .72)
        self.assertIsNotNone(a['roi_holm_p'])
        self.assertIsNone(result['spread']['roi_holm_p'])
        self.assertEqual(result['pooled']['n'], 14)
        self.assertIsNone(summarize(rows[:-1], replicates=1000)['winner']['roi_holm_p'])

    def test_refuses_bad_inputs_and_degenerate_clusters(self):
        with self.assertRaises(ValueError):
            summarize([row(outcome=2)])
        with self.assertRaises(ValueError):
            summarize([row(day='not-a-date')])
        rows = [row(game=str(i), day=(date(2026,12,1)+timedelta(days=i)).isoformat()) for i in range(14)]
        self.assertIsNone(summarize(rows)['winner']['roi_holm_p'])

if __name__ == '__main__':
    unittest.main()
