#!/usr/bin/env python3
"""Check that the additional wrapper fails closed with controlled inputs."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import paper_guard

root = Path(__file__).resolve().parents[3]
case = json.loads((root / 'research/model_continuous/round_353/identity_results.json').read_text())['cases'][0]

class GuardTest(unittest.TestCase):
    def setUp(self):
        self.row = dict(case['row'], model_p='0.70', model_observed_at='2026-12-02T04:00:00Z', ask_observed_at='2026-12-02T04:01:00Z')
        self.market = copy.deepcopy(case['market'])
        self.summary = {'header': {'competitions': [{'competitors': [{'homeAway':'home','team':case['home_team']}, {'homeAway':'away','team':case['away_team']}]}]}}
        self.score = {'start_evidence':'2026-12-02T23:30:00Z'}
        self.mock = patch.object(paper_guard.grader, 'grade', return_value=(self.score, 'priced'))
        self.mock.start()
        self.addCleanup(self.mock.stop)

    def test_original_passes_additional_checks(self):
        self.assertEqual(paper_guard.grade_priced(self.row, self.summary, self.market), (self.score, 'priced'))

    def test_contradictory_rule_is_rejected(self):
        self.market['rules_primary'] += ' However, this market always resolves to No.'
        self.assertEqual(paper_guard.grade_priced(self.row, self.summary, self.market), (None, 'strict_identity_unsupported_rule'))

    def test_saturated_and_flagged_are_rejected(self):
        for value in ('0.05', '0.95', 'nan'):
            with self.subTest(value=value):
                self.row['model_p'] = value
                self.assertEqual(paper_guard.grade_priced(self.row, self.summary, self.market), (None, 'saturated_probability_excluded'))
        self.row.update(model_p='0.70', model_p_capped='true')
        self.assertEqual(paper_guard.grade_priced(self.row, self.summary, self.market), (None, 'flagged_probability_excluded'))
        self.row.update(model_p_capped='false', model_p_raw='0.99')
        self.assertEqual(paper_guard.grade_priced(self.row, self.summary, self.market), (None, 'saturated_raw_probability_excluded'))

    def test_at_start_and_missing_timing_are_rejected(self):
        self.row['ask_observed_at'] = self.score['start_evidence']
        self.assertEqual(paper_guard.grade_priced(self.row, self.summary, self.market), (None, 'ask_not_before_start'))
        del self.row['ask_observed_at']
        self.assertEqual(paper_guard.grade_priced(self.row, self.summary, self.market), (None, 'invalid_timing_evidence'))

    def test_prior_rejection_and_unpriced_do_not_pass(self):
        with patch.object(paper_guard.grader, 'grade', return_value=(None, 'market_not_terminal_binary')):
            self.assertEqual(paper_guard.grade_priced(self.row, self.summary, self.market), (None, 'market_not_terminal_binary'))
        with patch.object(paper_guard.grader, 'grade', return_value=(self.score, 'unpriced')):
            self.assertEqual(paper_guard.grade_priced(self.row, self.summary, self.market), (None, 'not_priced'))

if __name__ == '__main__':
    unittest.main()
