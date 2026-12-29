"""Invented observations only, never cohort data."""
import math
import unittest
import analysis_core as c

def row(game='g',day='2026-12-01',y=1,h=.4,a=.6):
    p=h/(h+a)
    def shift(x):return 1/(1+math.exp(-(math.log(p/(1-p))+x)))
    return dict(game=game,date=day,y=y,home_ask=h,away_ask=a,p0=p,plus=shift(.15),minus=shift(-.15))

class Tests(unittest.TestCase):
    def test_fixed_formulas(self):
        r=row();c.validate([r]);s=c.summarize([r],'plus')
        self.assertGreater(r['plus'],r['p0']);self.assertLess(r['minus'],r['p0'])
        self.assertAlmostEqual(s['ll_gain_p0'],math.log(r['plus']/r['p0']))
        self.assertAlmostEqual(s['hit_minus_forecast'],1-r['plus'])
    def test_selection_and_stress(self):
        self.assertEqual(c.choose(.575,.55,.60)[2],'home')
        self.assertIsNone(c.choose(.575,.55,.60,.01))
        self.assertEqual(c.choose(.4,.65,.55)[2],'away')
        self.assertIsNone(c.choose(.5,.99,.99,.01))
        self.assertEqual(c.choose(.5,.45,.45)[2],'home')
    def test_roi(self):
        rows=[row('a',y=1),row('b',y=0,h=.35,a=.65)];s=c.summarize(rows,'plus')
        self.assertEqual(s['selected'],2)
        self.assertAlmostEqual(s['roi'],((1-.4-c.fee(.4))+(0-.35-c.fee(.35)))/(.4+.35))
    def test_validation(self):
        self.assertIsNone(c.summarize([row(h=.9,a=.9)],'plus')['roi'])
        with self.assertRaises(ValueError):c.validate([row(),row()])
        r=row();r['plus']=.8
        with self.assertRaises(ValueError):c.validate([r])
        r=row();r['y']=True
        with self.assertRaises(ValueError):c.validate([r])
    def test_multiplicity(self):
        a=c.adjusted([.001,.02,1,1,1,1])
        self.assertAlmostEqual(a['BH'][0],.006);self.assertAlmostEqual(a['BH'][1],.06)
        self.assertAlmostEqual(a['BY'][0],.006*2.45)
    def test_cluster_gates_and_determinism(self):
        self.assertTrue(all(v is None for v in c.infer([row()],'plus').values()))
        data=[row(str(i),f'2026-12-{1+i%15:02}',i%2) for i in range(210)]
        a=c.infer(data,'plus',boot=25,flips=100)
        self.assertEqual(a,c.infer(data,'plus',boot=25,flips=100))
        self.assertIsNotNone(a['predictive_ci']);self.assertIsNotNone(a['roi_ci'])
        self.assertTrue(0<a['p_two_sided']<=1)

if __name__=='__main__':unittest.main()
