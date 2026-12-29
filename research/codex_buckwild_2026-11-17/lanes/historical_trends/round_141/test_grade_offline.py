"""Fabricated inputs only; never reads frozen data."""
import unittest
from decimal import Decimal
from grade_offline import fee, score

def fixture():
    rows = [dict(ticker='FAKE-A',game_id='1',quote={'yes_ask':.5,'no_ask':.6},q=.5/1.1,forecast_plus=.48,forecast_minus=.43),
            dict(ticker='FAKE-B',game_id='2',quote={'yes_ask':.99,'no_ask':.02},q=.99/1.01,forecast_plus=.99,forecast_minus=.98)]
    evidence = {'rules_authenticated':True,'all_contracts_settled':True,'contracts':{
        'FAKE-A':{'status':'settled','yes_payout':1,'no_payout':0,'settlement_evidence':'fake','rules_evidence':'fake'},
        'FAKE-B':{'status':'void','yes_payout':.99,'no_payout':.02,'settlement_evidence':'fake','rules_evidence':'fake'}}}
    return rows,evidence

class GradeTest(unittest.TestCase):
    def test_fee(self):
        self.assertEqual(fee('.50'),Decimal('.02'))
        self.assertEqual(fee('.99'),Decimal('.01'))
    def test_binary_void_stress_ratio(self):
        rows,evidence=fixture(); out=score(rows,evidence)
        self.assertEqual((out['binary'],out['nonbinary_or_void']),(1,1))
        self.assertEqual(out['economy']['yes_stress']['excluded'],1)
        self.assertAlmostEqual(out['economy']['yes']['net'],.47)
        self.assertAlmostEqual(out['economy']['yes']['roi'],.47/1.52)
        self.assertAlmostEqual(out['forecast_metrics']['ask']['calibration_hit_minus_forecast'],.5)
    def test_incomplete_and_duplicate_refused(self):
        rows,evidence=fixture(); evidence['all_contracts_settled']=False
        with self.assertRaises(ValueError): score(rows,evidence)
        rows,evidence=fixture(); evidence['contracts'].pop('FAKE-B')
        with self.assertRaises(ValueError): score(rows,evidence)
        rows,evidence=fixture(); rows[1]['game_id']='1'
        with self.assertRaises(ValueError): score(rows,evidence)
    def test_unverified_or_bad_payout_refused(self):
        rows,evidence=fixture(); evidence['contracts']['FAKE-A']['rules_evidence']=''
        with self.assertRaises(ValueError): score(rows,evidence)
        rows,evidence=fixture(); evidence['contracts']['FAKE-A']['yes_payout']=float('nan')
        with self.assertRaises(ValueError): score(rows,evidence)

if __name__ == '__main__': unittest.main()
