import unittest
import numpy as np
import pandas as pd
import study

class TestStudy(unittest.TestCase):
    def test_pairs_and_fixed_joint(self):
        z=pd.DataFrame({'game':[1,1,2,2,3], 'season':[2024]*5, 'team':[1,2,1,3,4], 'mu':[4.,4.,3.,5.,4.], 'runs':[3,2,3,4,7]})
        p=study.pair(z)
        self.assertEqual(len(p),2)
        self.assertEqual((p.y1*p.y2).tolist(),[0,1])
        result=study.calculate(p,draws=100)
        self.assertGreater(result['candidate_mean'],result['independent_mean'])
        self.assertEqual(result['joint_hit_rate'],.5)
        for s in result['scores']:
            self.assertTrue(0<=s['holm_p']<=1)
            self.assertTrue(np.isfinite(s['difference']))

    def test_duplicate_team_rejected(self):
        z=pd.DataFrame({'game':[1,1], 'season':[2024,2024], 'team':[1,1], 'mu':[4.,4.], 'runs':[3,3]})
        with self.assertRaises(ValueError): study.pair(z)

if __name__=='__main__': unittest.main()
