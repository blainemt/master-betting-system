#!/usr/bin/env python3
"""Synthetic-only tests: no live sources, network, or real settlements."""
import copy
import importlib.util
import sys
import unittest
from pathlib import Path
import history_guard as guard

base = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(base / 'round_371'))
sys.path.insert(0, str(base / 'round_383'))
# Avoid importing the other test module, which runs tests and writes its own result.
spec = importlib.util.spec_from_file_location('synthetic_base', base / 'round_371/test_paper_batch.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
EVAL = '2026-12-03T02:05:00Z'


def fixture():
    x = mod.fixture()
    x['receipt_times'] = {'summary_observed_at': '2026-12-03T01:59:00Z',
                          'market_observed_at': '2026-12-03T02:01:00Z'}
    return x


class HistoryGuard(unittest.TestCase):
    def setUp(self):
        self.x = fixture()
        self.id = self.x['row']['game_id']
        self.assertIsInstance(self.id, str)

    def grade(self, items, history):
        return guard.grade_batch(items, EVAL, previously_scored_ids=history)

    def test_new_and_empty_history(self):
        for history in ([], ['999999999']):
            with self.subTest(history=history):
                self.assertEqual(len(self.grade([self.x], history)['scores']), 1)

    def test_old_adapter_repeats_and_new_rejects(self):
        first = guard.receipt_guard.grade_batch([self.x], EVAL)
        second = guard.receipt_guard.grade_batch([copy.deepcopy(self.x)], EVAL)
        self.assertEqual((len(first['scores']), len(second['scores'])), (1, 1))
        with self.assertRaisesRegex(ValueError, 'already scored'):
            self.grade([self.x], [self.id])

    def test_history_is_explicit_and_valid(self):
        with self.assertRaises(TypeError):
            guard.grade_batch([self.x], EVAL)
        for history in (None, '123', {}, [None], [123], [' 123'], ['0123'], ['0'], ['١٢٣'], ['123', '123']):
            with self.subTest(history=history), self.assertRaises(ValueError):
                self.grade([self.x], history)

    def test_current_id_validation(self):
        for value in (None, '', 123, ' 123', '123 ', '0123', '0', '١٢٣'):
            with self.subTest(value=value):
                x = fixture(); x['row']['game_id'] = value
                with self.assertRaises(ValueError):
                    self.grade([x], [])
        x = fixture(); del x['row']['game_id']
        with self.assertRaises(ValueError):
            self.grade([x], [])

    def test_duplicate_and_mixed_batch_fail_atomically(self):
        with self.assertRaisesRegex(ValueError, 'duplicate batch'):
            self.grade([self.x, copy.deepcopy(self.x)], [])
        new = fixture(); new['row']['game_id'] = '999999999'
        with self.assertRaisesRegex(ValueError, 'already scored'):
            self.grade([new, self.x], [self.id])

    def test_receipt_and_probability_rejections_survive(self):
        x = fixture(); del x['receipt_times']['summary_observed_at']
        self.assertEqual(self.grade([x], [])['decisions'][0]['reason'], 'invalid_receipt_chronology')
        x = fixture(); x['row']['model_p_saturated'] = 'unknown'
        self.assertEqual(self.grade([x], [])['decisions'][0]['reason'], 'true_or_ambiguous_probability_flag')

    def test_caller_inputs_unmodified(self):
        x = fixture(); items = [x]; history = ['999999999']; before = copy.deepcopy((items, history))
        self.grade(items, history)
        self.assertEqual((items, history), before)

if __name__ == '__main__':
    unittest.main(verbosity=2)
