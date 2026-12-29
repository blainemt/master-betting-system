import copy
import unittest
from evidence_gate import validate


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.f = dict(sport='nba', event_id='game1', home='H', away='A', model_version='test',
                      frozen_at='2026-11-29T12:00:00Z', start_utc='2026-11-29T20:00:00Z',
                      mean=[110., 108.], covariance=[[100., 5.], [5., 100.]],
                      source_receipts=[dict(sha256='a'*64, received_at='2026-11-29T11:00:00Z')])
        self.q = dict(sport='nba', event_id='game1', start_utc='2026-11-29T12:00:00-08:00',
                      observed_at='2026-11-29T13:00:00Z', received_at='2026-11-29T13:01:00Z',
                      ticker='example', market='TOTAL', yes_sub_title='Over', rules_primary='rule',
                      yes_bid=.45, yes_ask=.46, no_bid=.53, no_ask=.55,
                      yes_ask_size=2, no_ask_size=None)

    def test_valid_fixture_and_equivalent_timezones(self):
        self.assertEqual(validate(self.f, self.q), [])

    def test_chronology_rejects_equal_or_post_start(self):
        for field, value in [('observed_at', self.f['frozen_at']), ('received_at', self.f['start_utc'])]:
            q = copy.deepcopy(self.q); q[field] = value
            self.assertIn('invalid_forecast_quote_receipt_start_order', validate(self.f, q))

    def test_late_source_and_identity_mismatch(self):
        self.f['source_receipts'][0]['received_at'] = '2026-11-29T12:01:00Z'
        self.q['event_id'] = 'different'
        self.assertIn('source_after_freeze', validate(self.f, self.q))
        self.assertIn('event_id_mismatch_or_missing', validate(self.f, self.q))

    def test_ambiguous_time_and_invalid_distribution(self):
        self.q['observed_at'] = '2026-11-29T13:00:00'
        self.assertEqual(validate(self.f, self.q), ['timestamp_timezone_missing'])
        self.q['observed_at'] += 'Z'
        self.f['covariance'] = [[1., 2.], [2., 1.]]
        self.assertIn('invalid_covariance', validate(self.f, self.q))

    def test_missing_rules_bad_prices_and_depth(self):
        self.q.update(rules_primary='', yes_bid=.8, yes_ask=.7, no_ask_size=0)
        errors = validate(self.f, self.q)
        for e in ('quote_rules_primary_missing', 'invalid_yes_book', 'invalid_no_ask_size'):
            self.assertIn(e, errors)


if __name__ == '__main__':
    unittest.main()
