#!/usr/bin/env python3
"""Synthetic end-to-end tests; no settlement, score, or network input."""
import copy
import json
import unittest
from pathlib import Path
import paper_batch

ROOT = Path(__file__).resolve().parents[3]
CASE = json.loads((ROOT / 'research/model_continuous/round_353/identity_results.json').read_text())['cases'][0]


def fixture():
    row = dict(CASE['row'], model_p='0.70', model_observed_at='2026-12-02T04:00:00Z',
               ask='0.65', ask_observed_at='2026-12-02T04:01:00Z', bucket='70-90')
    competition = {'status': {'type': {'completed': True, 'state': 'post', 'name': 'STATUS_FINAL'}},
        'date': row['tip_pt'], 'competitors': [
            {'homeAway': 'home', 'team': copy.deepcopy(CASE['home_team']), 'score': '80'},
            {'homeAway': 'away', 'team': copy.deepcopy(CASE['away_team']), 'score': '75'}]}
    summary = {'header': {'id': row['game_id'], 'competitions': [competition]},
               'plays': [{'text': 'Start game', 'period': {'number': 1},
                          'clock': {'displayValue': '20:00'}, 'wallclock': '2026-12-02T23:31:00Z'}]}
    market = dict(CASE['market'], status='settled', result='yes', settlement_ts='2026-12-03T02:00:00Z')
    return {'row': row, 'summary': summary, 'market': market}


class EndToEnd(unittest.TestCase):
    def check(self, item, reason):
        result = paper_batch.grade_batch([item])
        self.assertEqual(result['decisions'][0]['reason'], reason)
        self.assertEqual(len(result['scores']), int(reason == 'priced'))
        return result

    def test_complete_synthetic_valid_case(self):
        result = self.check(fixture(), 'priced')
        self.assertEqual((result['scores'][0]['model_p'], result['scores'][0]['ask'], result['scores'][0]['y']), (.7, .65, 1))

    def test_exchange_settlement(self):
        x = fixture(); x['market']['status'] = 'active'
        self.check(x, 'market_not_terminal_binary')
        x = fixture(); x['market']['result'] = 'no'
        self.check(x, 'market_score_disagree')
        x = fixture(); x['market']['settlement_ts'] = '2026-12-02T23:30:00Z'
        self.check(x, 'settlement_time_unverified')

    def test_rule_text(self):
        x = fixture(); x['market']['rules_primary'] += ' However, this market always resolves to No.'
        self.check(x, 'strict_identity_unsupported_rule')

    def test_timing(self):
        for key in ('model_observed_at', 'ask_observed_at'):
            x = fixture(); x['row'][key] = '2026-12-02T23:31:00Z'
            # Shared grader rejects post-freeze observations before the additional guard.
            self.check(x, 'model_after_commit' if key == 'model_observed_at' else 'invalid_ask_or_time')
        x = fixture(); x['summary']['plays'] = []
        self.check(x, 'missing_unique_start_play')

    def test_saturation(self):
        x = fixture(); x['row']['model_p'] = '.95'
        self.check(x, 'saturated_probability_excluded')
        x = fixture(); x['row']['model_p_raw'] = '.99'
        self.check(x, 'saturated_raw_probability_excluded')
        x = fixture(); x['row']['model_p_saturated'] = 'true'
        self.check(x, 'flagged_probability_excluded')
        x = fixture(); x['row']['model_p_capped'] = 'true'
        self.check(x, 'flagged_probability_excluded')

    def test_batch_is_fail_closed_on_duplicates_or_missing_id(self):
        x = fixture(); bad = fixture(); bad['market']['status'] = 'active'
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            paper_batch.grade_batch([x, bad])
        bad['row']['game_id'] = ''
        with self.assertRaisesRegex(ValueError, 'missing'):
            paper_batch.grade_batch([x, bad])

    def test_mixed_batch_keeps_rejections_separate(self):
        x = fixture(); bad = fixture(); bad['row']['game_id'] = 'synthetic-other'
        # Identity mismatch is intentional: no actual second outcome is read.
        result = paper_batch.grade_batch([x, bad])
        self.assertEqual(len(result['scores']), 1)
        self.assertEqual([d['reason'] for d in result['decisions']], ['priced', 'game_identity_mismatch'])

if __name__ == '__main__':
    unittest.main(verbosity=2)
