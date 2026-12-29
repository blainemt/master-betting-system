import unittest
import numpy as np
import pandas as pd
import study

class Tests(unittest.TestCase):
    def test_prior_only_and_duplicates(self):
        rows=[]
        for w in range(1,8):
            rows.append(dict(player_id='p',game_id=str(w),team='X',position='K',season_type='REG',season=2024,week=w,fg_made=w,pat_made=2))
        d,_=study.prepare(pd.DataFrame(rows))
        self.assertEqual(d.iloc[0].prior_fg_made,3)
        changed=[dict(x) for x in rows]; changed[5]['fg_made']=100
        d2,_=study.prepare(pd.DataFrame(changed)); self.assertEqual(d2.iloc[0].prior_fg_made,3)
        changed.append(dict(changed[5])); d3,n=study.prepare(pd.DataFrame(changed)); self.assertEqual(n,2); self.assertNotIn('6',d3.game_id.tolist())
    def test_copula_and_holm(self):
        p=np.array([.2,.8]); q=np.array([.3,.7]); v=study.copula(p,q)
        self.assertTrue(np.all(v<p*q)); self.assertTrue(np.all(v>=np.maximum(0,p+q-1)))
        np.testing.assert_allclose(study.copula(p,q,0),p*q)
        np.testing.assert_allclose(study.holm([.01,.04]),[.02,.04])
if __name__ == '__main__': unittest.main()
