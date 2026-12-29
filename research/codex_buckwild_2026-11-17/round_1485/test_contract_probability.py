import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch
from contract_probability import load_engine, yes_probability


class ContractProbabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = load_engine()

    def setUp(self):
        self.f = dict(game_id=123, model_id='cbb_eff_presafe_v1', paper_only=True,
                      rating_input_cutoff_et_exclusive='2026-11-26',
                      mean_home_margin=4.0, sd_home_margin=12.0,
                      mean_total=145.0, sd_total=15.0)
        self.q = dict(game_id='123', family='spread', yes_meaning='home_cover',
                      strike=-3.5, strike_convention='signed_home_handicap')

    def test_spread_sign_and_winner_consistency(self):
        p = yes_probability(self.f, self.q, self.engine)
        self.assertAlmostEqual(p, self.engine.gt_probability(4, 12, 3.5, no_ties=True))
        winner = dict(self.q, family='winner', yes_meaning='home_win')
        win_p = yes_probability(self.f, winner, self.engine)
        self.assertAlmostEqual(win_p, yes_probability(self.f, dict(self.q, strike=-0.5), self.engine))
        self.assertGreater(yes_probability(self.f, dict(self.q, strike=3.5), self.engine), p)

    def test_total_at_actual_half_point(self):
        quote = dict(self.q, family='total', yes_meaning='over', strike=140.5,
                     strike_convention='total_points')
        p = yes_probability(self.f, quote, self.engine)
        self.assertAlmostEqual(p, self.engine.gt_probability(145, 15, 140.5))
        self.assertGreater(p, yes_probability(self.f, dict(quote, strike=150.5), self.engine))

    def test_ambiguous_invalid_or_wrong_model_refused(self):
        for changes in ({'strike_convention': 'margin_threshold'}, {'strike': 3},
                        {'strike': float('nan')}, {'game_id': 999}, {'yes_meaning': 'away_cover'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                yes_probability(self.f, dict(self.q, **changes), self.engine)
        for changes in ({'sd_home_margin': 0}, {'mean_home_margin': True},
                        {'rating_input_cutoff_et_exclusive': '2026-12-01'}, {'model_id': 'other'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                yes_probability(dict(self.f, **changes), self.q, self.engine)

    def test_frozen_digest_is_checked_before_execution(self):
        with patch('contract_probability.ENGINE_SHA256', '0' * 64):
            with self.assertRaisesRegex(ValueError, 'digest mismatch'):
                load_engine()

    def test_adapter_calls_mapping_only_after_gate(self):
        path = Path(__file__).resolve().parent.parent / 'round_1484' / 'forward_adapter.py'
        spec = importlib.util.spec_from_file_location('round1484_adapter', path)
        adapter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(adapter)
        gate = adapter._module('round_1482', 'ncaab_gate.py')
        refs = {k: {'reference': k, 'sha256': 'a' * 64} for k in gate.REQUIRED_EVIDENCE}
        meta = dict(sample_id=gate.SAMPLE, plan_sha256=gate.PLAN_SHA256,
                    eligible_settled_games=200, distinct_pt_game_dates=14,
                    all_eligible_classified=True, all_applicable_seals_released=True,
                    overlaps_excluded=True, evidence=refs, verified_at='2026-12-20T12:00:00-08:00')
        reg = dict(sample_id=gate.SAMPLE, plan_sha256=gate.PLAN_SHA256,
                   status='REGISTERED_BEFORE_SCORE', look_index=1,
                   registered_at='2026-12-20T12:01:00-08:00', ledger_evidence='ledger')
        f = dict(self.f, known_at='2026-12-20T10:00:00Z', start_utc='2026-12-20T20:00:00Z')
        q = dict(self.q, event_id='E', ticker='T', quote_id='Q', source='synthetic',
                 mapping_evidence='map', settlement_terms_evidence='terms', independent_archive=True,
                 matched_start_utc=f['start_utc'], observed_at='2026-12-20T19:00:00Z',
                 yes_bid=.2, yes_ask=.25)
        seen = []
        def settle(keys):
            seen.append(keys)
            return {('123', 'T'): 1}
        result = adapter.run(meta, reg, '2026-12-20T12:02:00-08:00', lambda: [f], lambda: [q],
                             lambda forecast, quote: yes_probability(forecast, quote, self.engine), settle)
        self.assertEqual(seen, [(('123', 'T'),)])
        self.assertEqual(result['selection'][0]['side'], 'YES')
        self.assertAlmostEqual(result['selection'][0]['model'], yes_probability(f, q, self.engine))


if __name__ == '__main__':
    unittest.main()
