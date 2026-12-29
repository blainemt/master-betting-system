import unittest
import numpy as np
import pandas as pd
import study

class TestStudy(unittest.TestCase):
    def test_prior_only_and_missing(self):
        d=pd.DataFrame([dict(player_id='a',game_id=str(i),season=2022,week=i,season_type='REG',punt_returns=v) for i,v in enumerate([1,2,1,2,1,3],1)])
        a,_=study.prepare(d); self.assertEqual(len(a),1); self.assertAlmostEqual(a.iloc[0].mu,1.4)
        d.loc[5,'punt_returns']=0; b,_=study.prepare(d); self.assertEqual(a.iloc[0].mu,b.iloc[0].mu)
        d.loc[0,'punt_returns']=np.nan; c,_=study.prepare(d); self.assertTrue(c.empty)
    def test_math_and_holm(self):
        b,c=study.probabilities([1],2); self.assertAlmostEqual(b[0],1-2*np.exp(-1)); self.assertAlmostEqual(c[0],1-(2/3)**2-2*(2/3)**2*(1/3))
        np.testing.assert_allclose(study.holm([.01,.04,.03,.5]),[.04,.09,.09,.5])
    def test_duplicate_week(self):
        d=pd.DataFrame([dict(player_id='a',game_id=str(i),season=2022,week=i,season_type='REG',punt_returns=1) for i in range(1,7)])
        d=pd.concat([d,pd.DataFrame([dict(player_id='a',game_id='different',season=2022,week=5,season_type='REG',punt_returns=1)])],ignore_index=True)
        x,c=study.prepare(d); self.assertEqual(c['duplicate_player_week'],2); self.assertTrue(x.empty)
if __name__=='__main__': unittest.main()
