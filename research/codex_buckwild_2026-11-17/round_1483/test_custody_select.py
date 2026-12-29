import unittest
from custody_select import first_forecast, last_quotes


class CustodyTests(unittest.TestCase):
    def setUp(self):
        self.f = {'game_id': '1', 'model_id': 'frozen', 'known_at': '2026-12-04T10:00:00Z',
                  'start_utc': '2026-12-04T12:00:00Z'}
        self.q = {'game_id': '1', 'event_id': 'e', 'ticker': 't', 'quote_id': 'q',
                  'source': 'archive', 'mapping_evidence': 'map', 'settlement_terms_evidence': 'terms',
                  'independent_archive': True, 'family': 'spread', 'yes_meaning': 'home_cover',
                  'strike': -3.5, 'matched_start_utc': '2026-12-04T12:00:00Z',
                  'observed_at': '2026-12-04T11:00:00Z', 'yes_bid': .4, 'yes_ask': .5}

    def test_first_forecast_and_ambiguous_ties(self):
        later = dict(self.f, known_at='2026-12-04T11:00:00Z')
        self.assertEqual(first_forecast([later, self.f]), self.f)
        with self.assertRaises(ValueError):
            first_forecast([self.f, dict(self.f, probability=.8)])
        with self.assertRaises(ValueError):
            first_forecast([self.f, dict(self.f, start_utc='2026-12-04T12:01:00Z')])
        self.assertEqual(first_forecast([dict(self.f, game_id=1)])['game_id'], 1)
        self.assertEqual(len(last_quotes(dict(self.f, game_id=1), [self.q])), 1)

    def test_last_quote_and_strict_tip(self):
        last = dict(self.q, observed_at='2026-12-04T11:59:00Z', quote_id='q2', yes_bid=.45)
        tipped = dict(self.q, observed_at='2026-12-04T12:00:00Z', quote_id='q3')
        selected = last_quotes(self.f, [self.q, tipped, last])
        self.assertEqual(selected[0]['quote']['quote_id'], 'q2')
        self.assertAlmostEqual(selected[0]['no_ask'], .55)

    def test_reject_ties_changed_strike_and_outcomes(self):
        with self.assertRaises(ValueError):
            last_quotes(self.f, [self.q, dict(self.q, yes_bid=.41)])
        with self.assertRaises(ValueError):
            last_quotes(self.f, [self.q, dict(self.q, strike=-4.5)])
        with self.assertRaises(ValueError):
            last_quotes(self.f, [dict(self.q, extra={'final_score': '100-90'})])

    def test_missing_provenance_or_bad_market_excluded(self):
        for update in ({'independent_archive': False}, {'yes_bid': .6},
                       {'strike': -3}, {'observed_at': '2026-12-04T11:00:00'}):
            self.assertEqual(last_quotes(self.f, [dict(self.q, **update)]), [])


if __name__ == '__main__':
    unittest.main()
