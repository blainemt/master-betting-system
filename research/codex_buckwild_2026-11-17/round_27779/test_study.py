import unittest
from unittest.mock import patch
import numpy as np
import study

class TestStudy(unittest.TestCase):
    def test_minimum_and_probabilities(self):
        with self.assertRaises(ValueError):
            study.fit_calibration([.5]*499, [0,1]*249+[0])
        a,b=study.fit_calibration([.2,.8]*250, [0,1]*250)
        self.assertTrue(np.isfinite([a,b]).all())
        self.assertGreater(b,0)

    def test_walk_forward_excludes_whole_current_day(self):
        rows=[{'date':'2023-10-01','season':2023,'mu':1,'saves':1,'game':'a','goalie':1},
              {'date':'2024-10-01','season':2024,'mu':2,'saves':1,'game':'b','goalie':1},
              {'date':'2024-10-01','season':2024,'mu':3,'saves':0,'game':'c','goalie':2},
              {'date':'2024-10-02','season':2024,'mu':4,'saves':1,'game':'d','goalie':1}]
        lengths=[]
        def fit(raw,y):
            lengths.append(len(y))
            return 0.,1.
        def probability(mu, threshold):
            x=np.repeat(.6,len(mu))
            return x,x
        with patch.object(study,'fit_calibration',side_effect=fit):
            out=study.walk_forward(rows,probability)
        self.assertEqual(lengths,[1,1,3,3])
        self.assertEqual(len(out),3)
        self.assertAlmostEqual(out[0]['forecasts'][25][1],.6)

if __name__ == '__main__':
    unittest.main()
