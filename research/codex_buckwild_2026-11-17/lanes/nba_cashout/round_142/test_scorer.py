#!/usr/bin/env python3
"""Fabricated cases only; never accesses the network or historical cohorts."""
import copy
import unittest
from scorer import fee, game_components, score, selected_ask


def example():
    return {'capture_verified': True, 'finality_verified': True, 'rules_verified': True,
            'terminal_verified': True, 'bid': .60, 'bid_size': 1, 'payout': 0,
            'legs': [{'ticker': 'A', 'side': 'no', 'status': 'won', 'game': 'G1'},
                     {'ticker': 'B', 'side': 'yes', 'status': 'open', 'game': 'G2',
                      'ask': .50, 'ask_size': 1}]}


class FixtureTests(unittest.TestCase):
    def test_both_signs(self):
        r = example()
        self.assertAlmostEqual(score(r)['sale_minus_hold'], .5832)
        r['payout'] = 1
        self.assertAlmostEqual(score(r)['sale_minus_hold'], -.4168)

    def test_costs_stress_and_entry_cancels(self):
        r = example()
        base = score(r)
        self.assertAlmostEqual(base['ceiling_gap'], .0657)
        self.assertAlmostEqual(base['ceiling_gap_stress'], .045574)
        self.assertIsNone(base['sale_roi'])
        r.update(entry_ask=.20, entry_size=1)
        got = score(r)
        self.assertAlmostEqual(got['sale_minus_hold'], base['sale_minus_hold'])
        self.assertAlmostEqual(got['sale_roi'], (.5832-(.2+fee(.2)))/(.2+fee(.2)))
        self.assertAlmostEqual(got['sale_roi_stress'], (.59-fee(.59)-.21-fee(.21))/(.21+fee(.21)))

    def test_complement_and_size(self):
        self.assertEqual(selected_ask(.25, 2), (.75, 2))
        for p, s in [(None, 1), (.25, .5), (1, 1)]:
            with self.assertRaises(ValueError): selected_ask(p, s)

    def test_missing_or_small_depth(self):
        for key, value, reason in [('bid', None, 'missing_or_invalid_bid'),
                                   ('bid_size', .9, 'missing_or_invalid_bid')]:
            r = example(); r[key] = value
            self.assertIn(reason, score(r)['reasons'])
        for key, value in [('ask', None), ('ask_size', .9)]:
            r = example(); r['legs'][1][key] = value
            self.assertIn('missing_or_invalid_open_ask', score(r)['reasons'])

    def test_survivor_states(self):
        for a, b, reason in [('open','open','no_final_winner'),
                             ('won','won','no_open_leg'),
                             ('lost','open','lost_leg'),
                             ('unknown','open','unknown_status')]:
            r = example(); r['legs'][0]['status'] = a; r['legs'][1]['status'] = b
            self.assertIn(reason, score(r)['reasons'])

    def test_terminal_verification_and_invalid_values(self):
        for value in (None, .5, True, float('nan'), float('inf')):
            r = example(); r['payout'] = value
            self.assertIn('nonbinary_payout', score(r)['reasons'])
        for key in ('capture_verified','finality_verified','rules_verified','terminal_verified'):
            r = example(); r[key] = False
            self.assertIn(key+'_missing', score(r)['reasons'])
        for field in ('bid','bid_size'):
            for value in (float('nan'), float('inf'), True):
                r = example(); r[field] = value
                self.assertIn('missing_or_invalid_bid', score(r)['reasons'])

    def test_cheapest_tie_break(self):
        r = example(); r['legs'] += [{'ticker': 'C', 'side': 'no', 'status': 'open',
                                       'game': 'G3', 'ask': .5, 'ask_size': 2}]
        self.assertEqual(score(r)['cheapest']['ticker'], 'B')

    def test_transitive_game_clusters(self):
        self.assertEqual(game_components([['A'], ['A','B'], ['B'], ['C']]), [[0,1,2],[3]])
        with self.assertRaises(ValueError): game_components([[]])

    def test_duplicate_and_entry_rejected(self):
        r = example(); r['legs'].append(copy.deepcopy(r['legs'][1]))
        self.assertIn('invalid_or_duplicate_ticker', score(r)['reasons'])
        r = example(); r.update(entry_ask=.2, entry_size=.5)
        self.assertIn('invalid_entry', score(r)['reasons'])

if __name__ == '__main__':
    unittest.main(verbosity=2)
