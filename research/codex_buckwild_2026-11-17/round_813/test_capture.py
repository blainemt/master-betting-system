import math
import unittest
from capture import side, transform

class CaptureTest(unittest.TestCase):
    def source(self):
        return {'pilot_excluded':False,'errors':[], 'selected':[{'schedule_id':'1','start':'2026-12-02T18:00:00+00:00','target':{'ticker':'x','bid':.19,'ask':.21}}]}
    def test_forecast_and_screens(self):
        x=transform(self.source())[0]
        p=1/(1+math.exp(-.85*math.log(.2/.8)))
        self.assertAlmostEqual(x['p1_yes'],p)
        self.assertAlmostEqual(x['yes_margin_fee_proxy'],p-.21-.07*.21*.79)
        self.assertAlmostEqual(x['no_margin_fee_proxy'],1-p-.81-.07*.81*.19)
        self.assertFalse(x['no_screen'])
    def test_reject_pilot_and_duplicate(self):
        s=self.source();s['pilot_excluded']=True
        with self.assertRaises(ValueError): transform(s)
        s=self.source();s['selected'].append(s['selected'][0])
        with self.assertRaises(ValueError): transform(s)
    def test_stress_fee_recomputed(self):
        _, v=side(.5,.4)
        self.assertAlmostEqual(v,.5-.41-.07*.41*.59)
        self.assertIsNone(side(.99,.99)[1])

if __name__=='__main__':unittest.main()
