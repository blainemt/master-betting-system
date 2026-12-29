import unittest
import numpy as np
import pandas as pd
import study

class Tests(unittest.TestCase):
    def test_prior_only_and_duplicates(self):
        rows=[dict(player_id='p',game_id=str(w),team='X',position='K',season_type='REG',season=2024,week=w,fg_made=w,fg_missed=w%2) for w in range(1,8)]
        d,_=study.prepare(pd.DataFrame(rows)); self.assertEqual(d.iloc[0].prior_fg_made,3)
        changed=[dict(x) for x in rows]; changed[5]['fg_made']=100
        d,_=study.prepare(pd.DataFrame(changed)); self.assertEqual(d.iloc[0].prior_fg_made,3)
        changed.append(dict(changed[5])); d,n=study.prepare(pd.DataFrame(changed)); self.assertEqual(n,2); self.assertNotIn('6',d.game_id.tolist())
    def test_joint_bounds_zero_and_holm(self):
        base,cand,make,miss=study.probabilities(np.array([0.,1.,3.]),np.array([1.,.3,2.]))
        self.assertEqual(cand[0],0)
        self.assertTrue(np.all(cand+1e-14>=base))
        self.assertTrue(np.all(cand<=np.minimum(make,miss)+1e-14))
        self.assertTrue(np.all(cand>=np.maximum(0,make+miss-1)-1e-14))
        np.testing.assert_allclose(study.holm([.01,.04]),[.02,.04])

if __name__=='__main__': unittest.main()
