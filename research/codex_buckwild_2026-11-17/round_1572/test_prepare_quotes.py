import copy
import unittest
from prepare_quotes import candidates


def row():
    return {'family': 'total', 'game_id': '1', 'ticker': 'T1', 'quote_source': 'archive',
            'quote_receipt_sha256': 'a'*64, 'identity_evidence': 'event receipt',
            'settlement_rule_evidence': 'market terms', 'model_id': 'frozen',
            'start_utc': '2026-12-05T03:00:00Z', 'forecast_known_at': '2026-12-04T12:00:00Z',
            'quote_observed_at': '2026-12-04T20:00:00Z', 'strike': 150.5,
            'yes_model_probability': .8, 'yes_bid': .6, 'yes_ask': .7}


class QuoteTests(unittest.TestCase):
    def test_latest_pretip_and_side(self):
        old = row(); new = copy.deepcopy(old); new['quote_observed_at'] = '2026-12-04T21:00:00Z'; new['yes_ask'] = .75
        late = copy.deepcopy(new); late['quote_observed_at'] = late['start_utc']
        selected, reasons = candidates([old, new, late])
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]['side'], 'YES')
        self.assertEqual(selected[0]['side_ask'], .75)
        self.assertEqual(reasons['not pretip'], 1)

    def test_no_side_uses_complement_of_bid(self):
        r = row(); r['yes_model_probability'] = .1
        selected, _ = candidates([r])
        self.assertEqual(selected[0]['side'], 'NO')
        self.assertAlmostEqual(selected[0]['side_ask'], .4)

    def test_uses_actual_no_ask(self):
        r = row(); r.update(yes_model_probability=.1, no_bid=.2, no_ask=.35)
        selected, _ = candidates([r])
        self.assertAlmostEqual(selected[0]['side_ask'], .35)

    def test_conflicting_forecasts_rejected(self):
        a = row(); b = row(); b['quote_observed_at'] = '2026-12-04T21:00:00Z'; b['yes_model_probability'] = .9
        selected, reasons = candidates([a, b])
        self.assertEqual(selected, [])
        self.assertEqual(reasons['inconsistent market or forecast identity'], 1)

    def test_ticker_cannot_map_to_two_events(self):
        a = row(); b = row(); b['game_id'] = '2'
        selected, reasons = candidates([a, b])
        self.assertEqual(selected, [])
        self.assertEqual(reasons['ticker maps to multiple events or families'], 2)

    def test_reject_ambiguity_bad_strike_and_missing_evidence(self):
        a = row(); b = row(); b['yes_bid'] = .55
        bad = row(); bad['ticker'] = 'T2'; bad['strike'] = 151
        missing = row(); missing['ticker'] = 'T3'; missing['identity_evidence'] = ''
        selected, reasons = candidates([a, b, bad, missing])
        self.assertEqual(selected, [])
        self.assertEqual(reasons['ambiguous latest quote'], 1)
        self.assertEqual(reasons['non half-point strike'], 1)
        self.assertEqual(reasons['missing provenance'], 1)

    def test_tie_breaks_ticker_then_yes(self):
        a = row(); a.update(yes_model_probability=.5, yes_bid=.4, yes_ask=.6)
        b = copy.deepcopy(a); b['ticker'] = 'T0'
        selected, _ = candidates([a, b])
        self.assertEqual((selected[0]['ticker'], selected[0]['side']), ('T0', 'YES'))


if __name__ == '__main__':
    unittest.main()
