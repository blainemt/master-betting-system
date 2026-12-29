import math
import unittest
from hurdle import expit, hurdle, logit

class TestHurdle(unittest.TestCase):
    def test_inverse_and_directions(self):
        for q, ask, stress in [(0.5,0.52,0), (0.51,0.49,0.01), (0.01,0.99,0), (0.99,0.01,0.01)]:
            h=hurdle(q,ask,stress); a=ask+stress
            cost=a+0.07*a*(1-a)
            self.assertAlmostEqual(expit(logit(q)+h),cost,12)
            self.assertLess(expit(logit(q)+h-0.001),cost)
            self.assertGreater(expit(logit(q)+h+0.001),cost)
    def test_stress_recomputed(self):
        q,ask=0.5,0.5
        h=hurdle(q,ask,0.01)
        self.assertAlmostEqual(expit(logit(q)+h),0.51+0.07*0.51*0.49)
    def test_boundary_is_impossible(self):
        self.assertIsNone(hurdle(.5,.99,.01))
    def test_bad_inputs(self):
        for q,ask,stress in [(0,.5,0),(.5,1,0),(.5,.5,-.01)]:
            with self.assertRaises(ValueError): hurdle(q,ask,stress)

if __name__ == '__main__': unittest.main()
