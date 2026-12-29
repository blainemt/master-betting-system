import unittest
import numpy as np
import pandas as pd
import study

class Tests(unittest.TestCase):
    def fixture(self):
        rows=[]
        for i in range(8):
            rows.append(dict(game_id=f'2024_{i+1:02d}_A_B',season=2024,game_type='REG',week=i+1,pfr_player_id='LS1',position='LS',st_snaps=10,st_pct=.4 if i%2 else .2))
        return pd.DataFrame(rows)
    def test_prior_history_and_duplicate_exclusion(self):
        d=self.fixture(); z,c=study.prepare(d)
        self.assertEqual(len(z),3)
        h=np.array([0,1,0,1,0.]); w=np.exp2(-np.arange(5)/4.)
        self.assertAlmostEqual(z.iloc[0].candidate,(1+w@h)/(2+w.sum()))
        altered=d.copy(); altered.loc[5,'st_pct']=.05
        z2,_=study.prepare(altered)
        self.assertAlmostEqual(z.iloc[0].candidate,z2.iloc[0].candidate)
        dup=pd.concat([d,d.iloc[[0]]],ignore_index=True)
        _,c=study.prepare(dup); self.assertEqual(c['duplicate_rows'],2)
    def test_scores_and_bootstrap(self):
        z=pd.DataFrame({'game_id':['a','a','b','c'],'player':['a','b','c','d'],'season':[2024,2024,2025,2025],'y':[1,0,1,0],'baseline':[.6]*4,'candidate':[.7,.5,.7,.5]})
        o=study.calculate(z,draws=100,seed=2)
        self.assertAlmostEqual(o['scores']['brier']['candidate'],np.mean([.09,.25,.09,.25]))
        self.assertEqual(o['games'],3)
        self.assertTrue(all(0<=x['holm_p']<=1 for x in o['scores'].values()))

if __name__=='__main__': unittest.main()
