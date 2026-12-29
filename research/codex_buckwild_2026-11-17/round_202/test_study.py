import unittest
import study

class TestJoint(unittest.TestCase):
 def test_symmetry_and_zero(self):
  self.assertAlmostEqual(study.feature(.8,.9),study.feature(.9,.8))
  self.assertAlmostEqual(study.prob(.8,.9,[0,0]),.72)
 def test_bounds(self):
  for a,b in [(.75,.98),(.9,.8),(.5,.5)]:
   for theta in [-2,0,2]:
    p=study.prob(a,b,[theta,0]);self.assertGreaterEqual(p,max(0,a+b-1)-1e-12);self.assertLessEqual(p,min(a,b)+1e-12)
 def test_direction(self):
  self.assertLess(study.prob(.8,.9,[-1,0]),study.prob(.8,.9,[1,0]))
 def test_optimizer_on_synthetic(self):
  groups=[((str(i),'g'),[(.8,.9,int((i+j)%5!=0)) for j in range(4)]) for i in range(12)]
  for hetero in [False,True]:
   b=study.fit(groups,hetero,10);self.assertEqual(len(b),2)
 def test_empty_and_missing_coverage_rejected(self):
  with self.assertRaises(ValueError):study.fit([],True,10)
 def test_time_requires_timezone(self):
  with self.assertRaises(ValueError):study.parse('2026-11-25T10:00:00')
if __name__=='__main__':unittest.main()
