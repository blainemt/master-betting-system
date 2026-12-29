import unittest
import numpy as np
import pandas as pd
import study

class StudyTests(unittest.TestCase):
    def test_prior_only_and_game_exclusion(self):
        rows=[(1,2023020000+i,pd.Timestamp('2023-10-01',tz='UTC')+pd.Timedelta(days=i),20232024,i%2,2) for i in range(12)]
        a=pd.DataFrame(rows,columns=['player','game','date','season','goals','shots'])
        result=study.eligible_rows(a,{2023020010})
        self.assertEqual(result.game.tolist(),[2023020011])
        self.assertEqual(result.iloc[0].g,sum(i%2 for i in range(11)))
        a.loc[11,'goals']=0
        self.assertEqual(study.eligible_rows(a,set()).iloc[-1].g,result.iloc[0].g)
    def test_seeded_metrics_finite_and_holm(self):
        z=pd.DataFrame({'game':[1,1,2,2], 'player':[1,2,1,2], 'season':[20232024]*4,'n':[10.]*4,'g':[1.,2.,3.,1.],'s':[20.,30.,40.,25.],'goals':[0,1,0,0]})
        r=study.prior.metrics(z,draws=100,seed=1)
        self.assertEqual(r['n_games'],2)
        self.assertTrue(all(np.isfinite(x['difference']) and 0<=x['holm_p']<=1 for x in r['scores']))
if __name__=='__main__': unittest.main()
