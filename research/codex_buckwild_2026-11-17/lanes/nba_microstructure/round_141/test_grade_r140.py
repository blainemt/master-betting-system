import datetime as dt
import math
import unittest
from unittest.mock import patch
import grade_r140 as g


def row(ticker, event='game', sign=1, signals=None):
    return {'event': event, 'second': {'ticker': ticker, 'ask': .4, 'no_ask': .65},
            'p0_yes': .375, 'pplus_yes': .395, 'pminus_yes': .355,
            'width_change_sign': sign, 'signals': signals or {}}


def market(ticker, result='yes', status='finalized'):
    return {'ticker': ticker, 'status': status, 'result': result}


class GraderTests(unittest.TestCase):
    def test_cutoff_precedes_all_file_and_network_access(self):
        with patch.object(g, 'now', return_value=dt.datetime(2026,12,2,11,59,tzinfo=dt.timezone.utc)), \
             patch.object(g.Path, 'read_bytes', side_effect=AssertionError('file read')), \
             patch.object(g.urllib.request, 'urlopen', side_effect=AssertionError('network')):
            with self.assertRaisesRegex(RuntimeError, 'gate closed'):
                g.main()

    def test_yes_no_scores_and_zero_selections(self):
        rows = [row('a'), row('b')]
        out = g.score(rows, {'a':market('a'), 'b':market('b','no')})
        self.assertEqual(out['cells']['YES_ask']['n'], 2)
        self.assertAlmostEqual(out['cells']['YES_ask']['log_loss'], (-math.log(.4)-math.log(.6))/2)
        self.assertAlmostEqual(out['cells']['NO_ask']['log_loss'], (-math.log(.35)-math.log(.65))/2)
        self.assertAlmostEqual(out['cells']['NO_baseline']['mean_probability'], .625)
        self.assertEqual(out['selection']['YES_plus']['n'], 0)
        self.assertIsNone(out['selection']['YES_plus']['roi_fee_proxy'])
        self.assertIsNone(out['selection']['YES_plus']['roi_plus_1c_fee_proxy'])
        self.assertEqual(out['tests_run'], 0)

    def test_selection_and_stress_use_frozen_sides(self):
        rows = [row('a', signals={'plus_YES': {'probability': .5}}), row('b')]
        out = g.score(rows, {'a':market('a'), 'b':market('b','no')})
        x = out['selection']['YES_plus']
        self.assertEqual(x['n'], 1)
        self.assertAlmostEqual(x['roi_fee_proxy'], (1-.4-g.fee(.4))/(.4+g.fee(.4)))
        self.assertAlmostEqual(x['roi_plus_1c_fee_proxy'], (1-.41-g.fee(.41))/(.41+g.fee(.41)))
        self.assertEqual(out['selection']['NO_plus']['n'], 0)

    def test_partial_and_identity_errors_never_score(self):
        rows = [row('a'),row('b')]
        with self.assertRaisesRegex(ValueError, 'terminal'):
            g.score(rows, {'a':market('a'), 'b':market('b','no','active')})
        with self.assertRaisesRegex(ValueError, 'ticker'):
            g.score(rows, {'a':market('wrong'), 'b':market('b','no')})
        with self.assertRaisesRegex(ValueError, 'complement'):
            g.score(rows, {'a':market('a'), 'b':market('b')})
        with self.assertRaisesRegex(ValueError, 'ticker'):
            g.score(rows, {'a':market('a')})

    def test_void_excludes_both_contracts_not_as_losses(self):
        out = g.score([row('a'),row('b')], {'a':market('a','void'), 'b':market('b','no')})
        self.assertEqual(out['void_or_paired_void_excluded_contracts'], 2)
        self.assertEqual(out['cells']['YES_ask']['n'], 0)
        self.assertIsNone(out['cells']['YES_ask']['hit_rate'])

    def test_single_contract_parity_is_explicitly_unverified(self):
        out = g.score([row('a')], {'a':market('a')})
        self.assertEqual(out['events_with_unverified_opponent_parity'], ['game'])
        self.assertEqual(out['cells']['YES_ask']['n'], 1)

    def test_stress_ineligible_is_counted(self):
        r = row('a', signals={'plus_YES': {'probability': .999}})
        r['second']['ask'] = .99
        out = g.score([r], {'a':market('a')})
        self.assertEqual(out['selection']['YES_plus']['stress_excluded'], 1)
        self.assertIsNone(out['selection']['YES_plus']['roi_plus_1c_fee_proxy'])

if __name__ == '__main__':
    unittest.main()
