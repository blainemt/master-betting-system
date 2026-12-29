import unittest
from dataclasses import replace
from decimal import Decimal as D
from synthetic_score import Example, adjust, cost, pair, run_synthetic


def ex(i, w=1, s=0, wa='.4', sn='.5', wn='.5', sy='.3'):
    return Example(f'SYNTH-{i}', w, s, wa, sn, wn, sy)


def run(rows, **kw):
    return run_synthetic(rows, marker='SYNTHETIC FIXTURE ONLY', **kw)


class SyntheticScoreTests(unittest.TestCase):
    def test_outcomes_and_costs(self):
        for w, s, a, b in [(0,0,1,1), (1,0,2,0), (1,1,1,1)]:
            r=ex(1,w,s)
            for d, pay in [('A',a),('B',b)]:
                profit, investment=pair(r,d)
                self.assertAlmostEqual(profit+investment,pay)
        self.assertEqual(cost('.4')+cost('.5'), D('.9343'))
        self.assertEqual(cost('.4',D('.01'))+cost('.5',D('.01')), D('.954426'))
        self.assertEqual(cost('.4',rounded=True)+cost('.5',rounded=True), D('.94'))

    def test_invalid_or_null_outcomes(self):
        self.assertIsNone(pair(ex(1,None,0), 'A'))
        for w,s in [(0,1), (True,0), (2,0), (1,-1)]:
            with self.assertRaises(ValueError): pair(ex(1,w,s),'A')

    def test_stress_boundary_and_exclusion(self):
        r=run([ex(1,wa='.99'),ex(2,wa='1')],draws=50)['A']
        self.assertEqual(r['n'],2)
        self.assertEqual(r['stress_n'],1)
        self.assertEqual(r['stress_excluded'],1)
        self.assertEqual(cost('.99',D('.01')),D('1.0000'))

    def test_two_slot_family_with_missing(self):
        a,b=adjust([.01,1.])
        self.assertAlmostEqual(a[0],.02)
        self.assertAlmostEqual(b[0],.03)
        self.assertEqual(a[1],1.)
        r=run([ex(i,w=1,s=i%2) for i in range(19)],draws=20)
        self.assertEqual(r['A']['p'],1.)
        self.assertEqual(r['B']['p'],1.)
        self.assertEqual(r['family_size'],2)

    def test_nulls_duplicate_and_marker(self):
        self.assertEqual(run([ex(0,None,0)],draws=20)['A']['missing'],1)
        with self.assertRaises(ValueError): run([ex(1),ex(1)],draws=20)
        with self.assertRaises(ValueError): run_synthetic([ex(1)],marker='real')
        with self.assertRaises(ValueError): run([replace(ex(1),game='real-1')])

    def test_bootstrap_exact_constant_data(self):
        r=run([ex(i) for i in range(20)],draws=100)['A']
        self.assertEqual(r['n'],20)
        self.assertAlmostEqual(r['roi'],r['roi_ci'][0])
        self.assertAlmostEqual(r['roi'],r['roi_ci'][1])
        self.assertEqual(r['p'],1.)  # conservative for zero variance

    def test_bootstrap_and_t_against_independent_manual(self):
        rows=[ex(i,1,i%2) for i in range(22)]
        result=run(rows,seed=17,draws=1000)
        self.assertAlmostEqual(result['A']['mean_profit'], .5657)
        self.assertGreater(result['A']['roi_ci'][0], 0.)
        self.assertLess(result['A']['p'], .001)
        self.assertLess(result['A']['p'],result['A']['BY'][0] if 'BY' in result['A'] else result['BY'][0])
        self.assertLess(result['B']['mean_profit'],0.)


if __name__ == '__main__':
    unittest.main()
