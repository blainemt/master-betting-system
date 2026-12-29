import unittest
from stress_diagnostic import compare, fee, SLOTS


def row(name, p, ask=.51, mid=.5):
    return {'ticker': name, 'game': name, 'mid': mid,
            'scenarios': {slot: {'p': p if slot.endswith('YES') else 1-p,
                                  'ask': ask if slot.endswith('YES') else 1-mid+.01}
                          for slot in SLOTS}}


class StressChecks(unittest.TestCase):
    def test_rescreen_removes_marginal_selection(self):
        rows = [row('marginal', .53), row('clear', .65)]
        r = compare(rows, {'marginal':'no', 'clear':'yes'}, '+0.08_YES')
        self.assertEqual((r['original_selected'], r['fixed_entry_stress']['selected'],
                          r['rescreened_stress']['selected']), (2, 2, 1))
        self.assertAlmostEqual(r['rescreened_stress']['roi'],
                               (1-.52-fee(.52))/(.52+fee(.52)))
        self.assertLess(r['fixed_entry_stress']['roi'], r['rescreened_stress']['roi'])

    def test_all_rescreened_out_is_undefined(self):
        r = compare([row('a', .53)], {'a':'yes'}, '+0.08_YES')
        self.assertEqual(r['fixed_entry_stress']['selected'], 1)
        self.assertEqual(r['rescreened_stress'], {'selected':0, 'roi':None})

    def test_one_dollar_stress_is_invalid(self):
        r = compare([row('a', .9999, .99, .98)], {'a':'yes'}, '+0.08_YES')
        self.assertEqual(r['invalid_stressed_original'], 1)
        self.assertIsNone(r['rescreened_stress']['roi'])

    def test_void_and_incomplete_fail_closed(self):
        rows = [row('a', .65), row('b', .65)]
        r = compare(rows, {'a':'void', 'b':'yes'}, '+0.08_YES')
        self.assertEqual(r['original_selected'], 1)
        for results in ({'a':'yes'}, {'a':'unknown','b':'yes'}):
            with self.assertRaises(ValueError):
                compare(rows, results, '+0.08_YES')

    def test_no_side_is_scored_as_complement(self):
        r = compare([row('a', .30)], {'a':'no'}, '-0.08_NO')
        self.assertEqual(r['rescreened_stress']['selected'], 1)
        self.assertGreater(r['rescreened_stress']['roi'], 0)

if __name__ == '__main__':
    unittest.main()
