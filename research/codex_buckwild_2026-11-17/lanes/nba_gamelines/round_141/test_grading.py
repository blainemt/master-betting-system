import math
import unittest
from grading_primitives import SLOTS, adjusted, fee, score


def row(ticker,game,mid=.5,ask=.51,p=.65):
    return {'ticker':ticker,'game':game,'mid':mid,
            'scenarios':{k:{'p': p if k.endswith('YES') else 1-p,
                            'ask':ask if k.endswith('YES') else 1-mid+.01} for k in SLOTS}}


class GradingChecks(unittest.TestCase):
    def test_one_game_many_rungs_is_not_inference(self):
        r=[row(str(i),'g') for i in range(29)]
        out=score(r,{x['ticker']:'yes' for x in r},'+0.08_YES',draws=100)
        self.assertEqual((out['settled_rungs'],out['games']),(29,1))
        self.assertIsNone(out['gain_ci95'])
        self.assertIsNone(out['p_two_sided'])

    def test_game_weighted_and_void(self):
        rows=[row('a','g1'),row('b','g1'),row('c','g2'),row('d','g3')]
        out=score(rows,{'a':'yes','b':'yes','c':'no','d':'void'},'+0.08_YES',draws=200)
        self.assertEqual(out['voids'],1)
        self.assertAlmostEqual(out['y'],.5)
        self.assertAlmostEqual(out['p'],.65)
        self.assertAlmostEqual(out['calibration_forecast_minus_hit'],.15)
        self.assertIsNotNone(out['gain_ci95'])

    def test_fee_and_stress_recompute(self):
        r=[row('a','g1'),row('b','g2')]
        out=score(r,{'a':'yes','b':'yes'},'+0.08_YES',draws=100)
        self.assertAlmostEqual(out['roi'],(1-.51-fee(.51))/(.51+fee(.51)))
        self.assertAlmostEqual(out['stress_roi'],(1-.52-fee(.52))/(.52+fee(.52)))

    def test_missing_or_unknown_settlement_blocks(self):
        r=[row('a','g1'),row('b','g2')]
        for values in ({'a':'yes'}, {'a':'yes','b':'unknown'}, {'a':'yes','b':'yes','c':'no'}):
            with self.assertRaises(ValueError): score(r,values,'+0.08_YES',draws=10)

    def test_duplicate_and_bad_family_block(self):
        r=[row('a','g1'),row('a','g2')]
        with self.assertRaises(ValueError): score(r,{'a':'yes'},'+0.08_YES',draws=10)
        r=[row('a','g1')]; del r[0]['scenarios'][SLOTS[0]]
        with self.assertRaises(ValueError): score(r,{'a':'yes'},'+0.08_YES',draws=10)

    def test_no_screens_is_undefined_roi(self):
        out=score([row('a','g1',p=.50)],{'a':'yes'},'+0.08_YES',draws=10)
        self.assertEqual(out['selected'],0)
        self.assertIsNone(out['roi'])

    def test_correction_includes_untestable_cells(self):
        q=adjusted(dict(zip(SLOTS,[.01,.04,None,None])))
        self.assertAlmostEqual(q[SLOTS[0]]['bh'],.04)
        self.assertAlmostEqual(q[SLOTS[0]]['by'],.04*(1+.5+1/3+.25))
        self.assertEqual(q[SLOTS[2]]['bh'],1)

    def test_stress_at_one_is_not_valid(self):
        out=score([row('a','g1',mid=.98,ask=.99,p=.9999)],{'a':'yes'},'+0.08_YES',draws=10)
        self.assertEqual(out['selected'],1)
        self.assertEqual(out['stress_invalid'],1)
        self.assertIsNone(out['stress_roi'])

if __name__ == '__main__': unittest.main()
