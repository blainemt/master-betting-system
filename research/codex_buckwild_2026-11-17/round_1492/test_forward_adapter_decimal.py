"""Synthetic tests only; no cohort or database access."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('adapter_decimal', Path(__file__).with_name('forward_adapter_decimal.py'))
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)


def ready():
    gate = a._module('round_1482', 'ncaab_gate.py')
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


def quote(ticker, bid, ask):
    return dict(game_id='1', ticker=ticker, event_id='E', source='archive',
                mapping_evidence='map', settlement_terms_evidence='terms',
                quote_id=ticker, independent_archive=True, family='winner',
                yes_meaning='home_win', matched_start_utc='2026-12-20T20:00:00Z',
                observed_at='2026-12-20T19:00:00Z', yes_bid=bid, yes_ask=ask)


FORECAST = dict(game_id='1', model_id='frozen', start_utc='2026-12-20T20:00:00Z', known_at='2026-12-20T10:00:00Z')
NOW = '2026-12-20T12:02:00-08:00'


class DecimalAdapterTest(unittest.TestCase):
    def test_decimal_tie_selects_alphabetical_before_grading(self):
        meta, reg = ready()
        seen = []
        def grades(keys):
            seen.append(keys)
            return {('1', 'A'): 1}
        result = a.run(meta, reg, NOW, lambda: [FORECAST],
                       lambda: [quote('B', .69, .7), quote('A', .59, .6)],
                       lambda f, q: {'A': .7, 'B': .8}[q['ticker']], grades)
        self.assertEqual(seen, [(('1', 'A'),)])
        self.assertEqual(result['selection'][0]['ticker'], 'A')
        self.assertEqual(result['summary']['winner']['n'], 1)

    def test_no_complement_counts_exact_five_cent_entry(self):
        meta, reg = ready()
        result = a.run(meta, reg, NOW, lambda: [FORECAST], lambda: [quote('A', .25, .3)],
                       lambda f, q: .2, lambda keys: {('1', 'A'): 0})
        self.assertEqual(result['selection'][0]['side'], 'NO')
        self.assertEqual(result['summary']['winner']['entries'], 1)

    def test_gate_refuses_before_any_providers(self):
        meta, reg = ready()
        meta['all_applicable_seals_released'] = False
        calls = []
        def provider(*args):
            calls.append(True)
            raise AssertionError('provider called')
        with self.assertRaises(ValueError):
            a.run(meta, reg, NOW, provider, provider, provider, provider)
        self.assertEqual(calls, [])


if __name__ == '__main__':
    unittest.main()
