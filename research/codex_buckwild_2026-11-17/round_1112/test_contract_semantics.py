#!/usr/bin/env python3
"""Fictional R789C subtitle acceptance; no venue requests or cohort inputs."""
import importlib.util
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
p = Path(__file__).resolve().parent.parent / 'round_789' / 'capture_future.py'
spec = importlib.util.spec_from_file_location('r789c_fictional_only', p)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
EVENT = 'KXNCAAMBTOTAL-26DEC03FAKE'

def accepted(k, subtitle):
    event = {'event_ticker': EVENT, 'markets': [
        {'ticker': EVENT+'-FAKE', 'event_ticker': EVENT, 'status': 'active',
         'yes_sub_title': subtitle, 'strike_type': 'greater', 'cap_strike': None,
         'floor_strike': k, 'yes_bid_dollars': '.40', 'yes_ask_dollars': '.60'}]}
    return len(mod.ladder(event)) == 1

class ContractMeaning(unittest.TestCase):
    def test_integer_writing_is_accepted_for_both(self):
        self.assertTrue(accepted(130, 'Over 130 points'))
        self.assertTrue(accepted(130, '130 or more'))
    def test_integer_equality_differs_as_plain_language(self):
        score, rung = 130, 130
        self.assertFalse(score > rung)
        self.assertTrue(score >= rung)
    def test_half_integer_plain_language_agrees_on_integer_scores(self):
        for score in range(0, 260):
            self.assertEqual(score > 130.5, score >= 130.5)
    def test_half_integer_writing_is_accepted_for_both(self):
        self.assertTrue(accepted(130.5, 'Over 130.5 points'))
        self.assertTrue(accepted(130.5, '130.5 or more'))
    def test_different_floor_and_subtitle_rejected(self):
        self.assertFalse(accepted(130, '131 or more'))

if __name__ == '__main__':
    unittest.main(verbosity=2)
