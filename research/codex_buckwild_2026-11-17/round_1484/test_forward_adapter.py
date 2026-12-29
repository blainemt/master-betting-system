import importlib.util
import pathlib
import unittest

p = pathlib.Path(__file__).with_name('forward_adapter.py')
spec = importlib.util.spec_from_file_location('adapter', p)
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)

class AdapterTest(unittest.TestCase):
    def ready(self):
        gate = adapter._module('round_1482', 'ncaab_gate.py')
        refs = {k: {'reference': k, 'sha256': 'a'*64} for k in gate.REQUIRED_EVIDENCE}
        meta = dict(sample_id=gate.SAMPLE, plan_sha256=gate.PLAN_SHA256,
                    eligible_settled_games=200, distinct_pt_game_dates=14,
                    all_eligible_classified=True, all_applicable_seals_released=True,
                    overlaps_excluded=True, evidence=refs,
                    verified_at='2026-12-20T12:00:00-08:00')
        reg = dict(sample_id=gate.SAMPLE, plan_sha256=gate.PLAN_SHA256,
                   status='REGISTERED_BEFORE_SCORE', look_index=1,
                   registered_at='2026-12-20T12:01:00-08:00', ledger_evidence='ledger')
        return meta, reg

    def test_failed_gate_prevents_all_providers(self):
        meta, reg = self.ready(); meta['eligible_settled_games'] = 199
        calls = []
        def provider(*args): calls.append(1); raise AssertionError('accessed')
        with self.assertRaises(ValueError):
            adapter.run(meta, reg, '2026-12-20T12:02:00-08:00', provider, provider, provider, provider)
        self.assertEqual(calls, [])

    def test_blind_selection_precedes_settlement_and_uses_last_quote(self):
        meta, reg = self.ready(); seen = []
        forecast = dict(game_id='1', model_id='frozen', start_utc='2026-12-20T20:00:00Z', known_at='2026-12-20T10:00:00Z')
        quote = dict(game_id='1', ticker='T', event_id='E', source='archive', mapping_evidence='map', settlement_terms_evidence='terms', quote_id='q', independent_archive=True, family='winner', yes_meaning='home_win', matched_start_utc=forecast['start_utc'], observed_at='2026-12-20T19:00:00Z', yes_bid=.35, yes_ask=.4)
        old = {**quote, 'quote_id':'old', 'observed_at':'2026-12-20T18:00:00Z', 'yes_ask':.5}
        def settlement(keys):
            seen.append(keys); return {('1','T'):1}
        result = adapter.run(meta, reg, '2026-12-20T12:02:00-08:00', lambda:[forecast], lambda:[old,quote], lambda f,q:.7, settlement)
        self.assertEqual(seen, [(('1','T'),)])
        self.assertEqual(result['selection'][0]['quote_id'], 'q')
        self.assertEqual(result['selection'][0]['side'], 'YES')
        self.assertEqual(result['summary']['winner']['n'], 1)

    def test_outcomes_rejected_before_settlement(self):
        meta, reg = self.ready(); calls=[]
        forecast=dict(game_id='1', model_id='frozen', start_utc='2026-12-20T20:00:00Z', known_at='2026-12-20T10:00:00Z', outcome=1)
        with self.assertRaises(ValueError):
            adapter.run(meta, reg, '2026-12-20T12:02:00-08:00', lambda:[forecast], lambda:[], lambda f,q:.5, lambda keys:calls.append(keys))
        self.assertEqual(calls, [])

if __name__ == '__main__': unittest.main()
