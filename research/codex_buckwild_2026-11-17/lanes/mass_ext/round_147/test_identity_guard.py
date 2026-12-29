#!/usr/bin/env python3
"""Offline synthetic tests only; no cohort inputs are opened."""
import unittest
from identity_guard import inspect_selected

EVENT = 'KXNCAAMBGAME-26DEC01ALPHABETA'
def event():
    return {'event_ticker': EVENT, 'markets': [
        {'ticker': EVENT + '-A', 'event_ticker': EVENT, 'status': 'active', 'yes_sub_title': 'Alpha'},
        {'ticker': EVENT + '-B', 'event_ticker': EVENT, 'status': 'active', 'yes_sub_title': 'Beta'}]}

class GuardTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(inspect_selected(event(), EVENT, EVENT+'-A', 'Alpha'), [])
    def test_duplicate_ticker(self):
        e = event(); e['markets'][1]['ticker'] = EVENT+'-A'
        self.assertIn('duplicate_ticker', inspect_selected(e, EVENT, EVENT+'-A', 'Alpha'))
    def test_wrong_team(self):
        self.assertEqual(inspect_selected(event(), EVENT, EVENT+'-A', 'Beta'), ['chosen_team_ticker_mismatch'])
    def test_missing_event(self):
        e = event(); del e['markets'][0]['event_ticker']
        self.assertIn('market_event_ticker_missing_or_mismatch', inspect_selected(e, EVENT, EVENT+'-A', 'Alpha'))
    def test_duplicate_normalized_label(self):
        e = event(); e['markets'][1]['yes_sub_title'] = 'AL-PHA'
        self.assertIn('duplicate_team_name', inspect_selected(e, EVENT, EVENT+'-A', 'Alpha'))
    def test_missing_selection(self):
        self.assertEqual(inspect_selected(event(), EVENT, EVENT+'-C', 'Alpha'), ['chosen_ticker_missing'])
    def test_bad_ticker_prefix(self):
        e = event(); e['markets'][0]['ticker'] = 'OTHER-A'
        self.assertIn('ticker_prefix_mismatch', inspect_selected(e, EVENT, EVENT+'-A', 'Alpha'))
    def test_invalid_markets(self):
        self.assertIn('markets_not_list', inspect_selected({'event_ticker':EVENT}, EVENT, 'x', 'Alpha'))

if __name__ == '__main__':
    unittest.main()
