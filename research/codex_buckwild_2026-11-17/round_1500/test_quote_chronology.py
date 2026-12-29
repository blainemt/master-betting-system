"""Synthetic timestamps only; no actual cohort or market data."""
import unittest
from quote_chronology import annotate


class ChronologyTest(unittest.TestCase):
    def check(self, forecast, quote, start='2026-12-20T20:00:00Z'):
        return annotate(game_id='1', forecast_known_at=forecast,
                        quote_observed_at=quote, scheduled_start=start)

    def test_quote_before_forecast_and_same_time(self):
        a = self.check('2026-12-20T19:00:00Z', '2026-12-20T18:59:59Z')
        b = self.check('2026-12-20T19:00:00Z', '2026-12-20T11:00:00-08:00')
        self.assertEqual(a['chronology'], 'quote_before_forecast')
        self.assertEqual(b['chronology'], 'same_timestamp_order_unknown')
        self.assertTrue(a['forecast_strictly_pretip'] and a['quote_strictly_pretip'])

    def test_quote_after_forecast_and_at_tip(self):
        a = self.check('2026-12-20T19:00:00Z', '2026-12-20T20:00:00Z')
        self.assertEqual(a['chronology'], 'forecast_before_quote')
        self.assertFalse(a['quote_strictly_pretip'])
        self.assertTrue(a['requires_independent_source_and_order_verification'])

    def test_missing_timezone_rejected(self):
        with self.assertRaises(ValueError):
            self.check('2026-12-20T19:00:00', '2026-12-20T19:30:00Z')


if __name__ == '__main__':
    unittest.main()
