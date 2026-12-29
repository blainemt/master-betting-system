"""Fixed synthetic cases only; never reads cohort records or network data."""
from dataclasses import replace
from datetime import datetime, timezone
import unittest
from eligibility import EMBARGO_UTC, Evidence, blockers


class TestGate(unittest.TestCase):
    def setUp(self):
        self.ok = Evidence(EMBARGO_UTC, 60, True, True, 60, True, True, True)

    def test_all_evidence_at_embargo_boundary(self):
        self.assertEqual(blockers(self.ok), ())

    def test_missing_and_invalid_thresholds(self):
        for value in (None, 0, -1, float('nan'), float('inf'), True):
            with self.subTest(value=value):
                self.assertIn('no_frozen_numerical_freshness_rule', blockers(replace(self.ok, threshold_seconds=value)))

    def test_post_capture_threshold_not_accepted(self):
        self.assertIn('no_frozen_numerical_freshness_rule', blockers(replace(self.ok, threshold_frozen_before_capture=False)))

    def test_generic_update_does_not_prove_side_timestamp(self):
        self.assertIn('no_side_specific_quote_timestamp', blockers(replace(self.ok, side_quote_timestamp_proven=False)))

    def test_quote_age_validation(self):
        for value in (None, -1, float('nan'), float('inf'), True):
            with self.subTest(value=value):
                self.assertIn('no_valid_quote_age', blockers(replace(self.ok, quote_age_seconds=value)))
        self.assertIn('quote_too_old', blockers(replace(self.ok, quote_age_seconds=60.01)))
        self.assertNotIn('quote_too_old', blockers(replace(self.ok, quote_age_seconds=60)))

    def test_selector_not_implemented_or_late(self):
        self.assertIn('selector_not_frozen_before_capture', blockers(replace(self.ok, selector_implemented_before_capture=False)))

    def test_just_before_embargo(self):
        before = datetime(2026, 12, 4, 19, 59, 59, tzinfo=timezone.utc)
        self.assertIn('embargo_active', blockers(replace(self.ok, now=before)))

    def test_naive_time_rejected(self):
        self.assertIn('time_not_timezone_aware', blockers(replace(self.ok, now=datetime(2026, 12, 5))))

    def test_all_blockers_reported(self):
        bad = Evidence(datetime(2026, 12, 1, tzinfo=timezone.utc), None, False, False, None, False, False, False)
        self.assertEqual(set(blockers(bad)), {'no_frozen_numerical_freshness_rule', 'no_side_specific_quote_timestamp', 'no_valid_quote_age', 'selector_not_frozen_before_capture', 'embargo_active', 'market_not_terminal', 'settlement_terms_not_authenticated'})

    def test_incomplete_terminal_or_terms(self):
        self.assertIn('market_not_terminal', blockers(replace(self.ok, market_terminal=False)))
        self.assertIn('settlement_terms_not_authenticated', blockers(replace(self.ok, settlement_terms_authenticated=False)))


if __name__ == '__main__':
    unittest.main(verbosity=2)
