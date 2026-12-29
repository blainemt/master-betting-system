"""Settlement regressions: missing evidence must never produce a winning under."""
import copy
import json
import unittest
from pathlib import Path
from research.dabble_tracking.grade_dabble import grade_pick, summarize, wilson, break_even


def box(dnp=False):
    return {'header': {'competitions': [{'status': {'type': {'completed': True}}}]},
            'boxscore': {'players': [{'statistics': [{'labels': ['PTS', 'REB', 'AST', '3PT'],
                'athletes': [{'athlete': {'id': '1', 'displayName': 'Example Player'},
                              'didNotPlay': dnp, 'stats': ['12', '3', '4', '2-5']}]}]}]}}


class SettlementTests(unittest.TestCase):
    def setUp(self):
        self.pick = {'league': 'nba', 'player': 'Example Player', 'market': 'threes', 'line': 2.5, 'side': 'less'}
        self.table = json.loads((Path(__file__).resolve().parents[2]/'data/dabble_payouts.json').read_text())
        self.slip = {'slip_id': 'test', 'date': '2026-11-01', 'title': 'test', 'source': 'fixture', 'mode': 'hedge'}

    def test_made_threes_and_direction(self):
        self.assertEqual(grade_pick(self.pick, box())['result'], 'win')
        self.assertEqual(grade_pick(dict(self.pick, side='more'), box())['result'], 'loss')

    def test_missing_athlete_is_unresolved_not_zero(self):
        self.assertEqual(grade_pick(dict(self.pick, player='Other Player'), box())['result'], 'unresolved')

    def test_nonfinal_and_explicit_dnp(self):
        b = box(); b['header']['competitions'][0]['status']['type']['completed'] = False
        self.assertEqual(grade_pick(self.pick, b)['result'], 'unresolved')
        self.assertEqual(grade_pick(self.pick, box(True))['result'], 'void')

    def test_push_drops_leg_before_payout(self):
        self.assertEqual(grade_pick(dict(self.pick, line=2), box())['result'], 'push')
        rows = [{'result': 'win'}]*14 + [{'result': 'loss', 'player': 'X', 'side': 'less', 'line': 1, 'market': 'points', 'actual': 2}] + [{'result': 'push'}]
        s = summarize(self.slip, rows, self.table)
        self.assertEqual((s['hits'], s['active_legs'], s['full_win'], s['standard_table_return_x']), (14, 15, False, 200))

    def test_unknown_leg_does_not_get_a_precise_payout(self):
        rows = [{'result': 'win'}]*15 + [{'result': 'unresolved', 'player': 'X'}]
        s = summarize(self.slip, rows, self.table)
        self.assertFalse(s['full_win']); self.assertIsNone(s['standard_table_return_x'])

    def test_hedge_partial_payout_is_not_full_win(self):
        rows = [{'result': 'win'}]*14 + [{'result': 'loss', 'player': 'X', 'side': 'less', 'line': 1, 'market': 'points', 'actual': 2}]*2
        s = summarize(self.slip, rows, self.table)
        self.assertEqual(s['standard_table_return_x'], 20)
        self.assertFalse(s['full_win']); self.assertTrue(s['standard_table_partial_payout'])

    def test_refund_when_only_one_active_leg(self):
        s = summarize(self.slip, [{'result': 'win'}, {'result': 'void'}], self.table)
        self.assertEqual((s['status'], s['standard_table_return_x'], s['full_win']), ('refund', 1, False))

    def test_wilson_and_hedge_benchmark(self):
        self.assertEqual(wilson(0, 0), [None, None])
        self.assertAlmostEqual(break_even(self.table, 2, 'all_in'), 1/(3**.5))
        self.assertAlmostEqual(break_even(self.table, 16), .529160146698286)
        lo, hi = wilson(50, 100)
        self.assertLess(lo, .5); self.assertGreater(hi, .5)

    def test_first_quarter_requires_pbp(self):
        self.assertEqual(grade_pick(dict(self.pick, period='1q'), box())['result'], 'unresolved')


if __name__ == '__main__':
    unittest.main()
