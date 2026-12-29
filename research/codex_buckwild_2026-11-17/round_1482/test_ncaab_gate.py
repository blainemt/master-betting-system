import copy
import unittest
from ncaab_gate import require_ready, SAMPLE, PLAN_SHA256, REQUIRED_EVIDENCE


def facts():
    evidence = {k: {'reference': 'synthetic evidence', 'sha256': 'a' * 64} for k in REQUIRED_EVIDENCE}
    metadata = {'sample_id': SAMPLE, 'plan_sha256': PLAN_SHA256,
                'eligible_settled_games': 200, 'distinct_pt_game_dates': 14,
                'all_eligible_classified': True, 'all_applicable_seals_released': True,
                'overlaps_excluded': True, 'evidence': evidence,
                'verified_at': '2026-12-19T12:00:00-08:00'}
    registration = {'sample_id': SAMPLE, 'plan_sha256': PLAN_SHA256,
                    'status': 'REGISTERED_BEFORE_SCORE', 'look_index': 1,
                    'registered_at': '2026-12-19T12:01:00-08:00',
                    'ledger_evidence': 'synthetic ledger entry'}
    return metadata, registration


class TestGate(unittest.TestCase):
    def setUp(self):
        self.meta, self.reg = facts()
        self.now = '2026-12-19T12:02:00-08:00'

    def test_pass_with_attested_metadata_only(self):
        self.assertTrue(require_ready(self.meta, self.reg, self.now))

    def test_counts_flags_and_schema_fail_closed(self):
        for key, value in [('eligible_settled_games', 199), ('distinct_pt_game_dates', 13),
                           ('all_eligible_classified', False), ('all_applicable_seals_released', False),
                           ('overlaps_excluded', False), ('outcomes', [1])]:
            with self.subTest(key=key):
                meta = copy.deepcopy(self.meta); meta[key] = value
                with self.assertRaises(ValueError): require_ready(meta, self.reg, self.now)

    def test_dates_registration_and_evidence(self):
        with self.assertRaises(ValueError): require_ready(self.meta, self.reg, '2026-12-11T11:59:59-08:00')
        for key, value in [('status', 'PLANNED'), ('look_index', 2), ('registered_at', '2026-12-19T11:59:00-08:00'), ('plan_sha256', 'b' * 64)]:
            with self.subTest(key=key):
                reg = dict(self.reg); reg[key] = value
                with self.assertRaises(ValueError): require_ready(self.meta, reg, self.now)
        meta = copy.deepcopy(self.meta); del meta['evidence']['all_applicable_seals']
        with self.assertRaises(ValueError): require_ready(meta, self.reg, self.now)


if __name__ == '__main__': unittest.main()
