"""Synthetic safety tests; no network or game outcomes."""
import unittest
from timing_guard import timing_reason


class TimingGuardTests(unittest.TestCase):
    def setUp(self):
        self.start = '2026-12-02T16:00:00Z'
        self.commit = '2026-12-02T05:10:53Z'
        self.row = {'model_observed_at': '2026-12-02T05:00:00Z',
                    'ask_observed_at': '2026-12-02T05:01:00Z'}
        self.score = {'start_evidence': self.start}

    def test_earlier_timestamps_with_offsets_are_accepted(self):
        self.row['ask_observed_at'] = '2026-12-01T21:01:00-08:00'
        self.assertIsNone(timing_reason(self.row, self.score, self.commit))

    def test_equal_and_later_forecast_or_ask_rejected(self):
        for field, reason in [('model_observed_at', 'model_not_before_start'),
                              ('ask_observed_at', 'ask_not_before_start')]:
            for value in [self.start, '2026-12-02T16:00:01Z']:
                with self.subTest(field=field, value=value):
                    row = dict(self.row, **{field: value})
                    self.assertEqual(timing_reason(row, self.score, self.commit), reason)

    def test_commit_equal_or_after_start_rejected(self):
        for commit in [self.start, '2026-12-02T16:00:01Z']:
            with self.subTest(commit=commit):
                self.assertEqual(timing_reason(self.row, self.score, commit), 'freeze_not_before_start')

    def test_missing_naive_and_malformed_values_rejected(self):
        for field in ['model_observed_at', 'ask_observed_at']:
            for value in [None, '', '2026-12-02T05:00:00', 'invalid']:
                with self.subTest(field=field, value=value):
                    row = dict(self.row, **{field: value})
                    self.assertEqual(timing_reason(row, self.score, self.commit), 'invalid_timing_evidence')
        for value in [None, '', '2026-12-02T16:00:00', 'invalid']:
            with self.subTest(start=value):
                self.assertEqual(timing_reason(self.row, {'start_evidence': value}, self.commit), 'invalid_timing_evidence')
            with self.subTest(commit=value):
                self.assertEqual(timing_reason(self.row, self.score, value), 'invalid_timing_evidence')
        self.assertEqual(timing_reason({}, {}, self.commit), 'invalid_timing_evidence')


if __name__ == '__main__':
    unittest.main()
