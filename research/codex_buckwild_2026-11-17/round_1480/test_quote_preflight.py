"""Synthetic records only; no research cohort or protected outcomes."""
import unittest
from quote_preflight import preflight

class QuotePreflightTest(unittest.TestCase):
    def setUp(self):
        self.forecast = {'game_id': 12, 'known_at': '2026-12-04T16:00:00Z',
                         'start_utc': '2026-12-05T02:00:00Z'}
        self.quote = {'game_id': 12, 'ticker': 'SYNTHETIC', 'event_id': 'E',
            'source': 'test', 'quote_id': 'Q', 'mapping_evidence': 'test',
            'settlement_terms_evidence': 'test', 'independent_archive': True,
            'family': 'spread', 'yes_meaning': 'home_cover', 'strike': -4.5,
            'yes_bid': .41, 'yes_ask': .46, 'observed_at': '2026-12-05T01:59:59Z',
            'matched_start_utc': '2026-12-04T18:00:00-08:00'}

    def test_side_prices(self):
        result = preflight(self.forecast, self.quote)
        self.assertAlmostEqual(result['no_ask'], .59)
        self.assertAlmostEqual(result['yes_midpoint'], .435)
        self.assertAlmostEqual(result['no_midpoint'], .565)

    def test_strict_timing_and_zone(self):
        for key, value in [('observed_at', '2026-12-05T02:00:00Z'),
                           ('observed_at', '2026-12-05T01:00:00'),
                           ('matched_start_utc', '2026-12-05T03:00:00Z')]:
            q = dict(self.quote, **{key:value})
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                preflight(self.forecast, q)
        with self.assertRaises(ValueError):
            preflight(dict(self.forecast, known_at=self.forecast['start_utc']), self.quote)

    def test_bad_quotes_and_identity_fail_closed(self):
        for updates in ({'yes_bid': .5, 'yes_ask': .4}, {'yes_bid': 0},
                        {'strike': 4}, {'game_id': 13}, {'source': ''},
                        {'independent_archive': False}, {'yes_meaning': 'over'},
                        {'settlement': 1}):
            with self.subTest(updates=updates), self.assertRaises(ValueError):
                preflight(self.forecast, dict(self.quote, **updates))

if __name__ == '__main__':
    unittest.main()
