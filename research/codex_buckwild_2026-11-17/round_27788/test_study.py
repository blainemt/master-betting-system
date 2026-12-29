import unittest
import numpy as np
import pandas as pd
from study import prepare,probabilities,holm,calculate

class Tests(unittest.TestCase):
    def test_prior_only_and_duplicate_date(self):
        d=pd.DataFrame([dict(game_id=i+1,season=2025,season_type=2,game_date=f'2025-01-{i+1:02d}',athlete_id=7,minutes=20,did_not_play=False,assists=i) for i in range(10)])
        a,_=prepare(d)
        self.assertEqual(a.iloc[0].mu,3)
        d.loc[7,'assists']=100
        b,_=prepare(d)
        self.assertEqual(a.iloc[0].mu,b.iloc[0].mu)
        dup=d.iloc[[8]].copy();dup['game_id']=99
        c,_=prepare(pd.concat([d,dup]))
        self.assertNotIn(9,c.game_id.tolist());self.assertNotIn(99,c.game_id.tolist())
    def test_probability_and_adjustment(self):
        a,b=probabilities([0,2],3)
        self.assertEqual(a[0],0);self.assertEqual(b[0],0)
        self.assertTrue(np.all((a>=0)&(a<=1)));self.assertTrue(np.all((b>=0)&(b<=1)))
        np.testing.assert_allclose(holm([.01,.04,.03,1]),[.04,.09,.09,1])
    def test_bootstrap_game_clusters(self):
        x=pd.DataFrame({'game_id':[1,1,2,2], 'athlete_id':[1,2,3,4], 'season':[2025]*4,'mu':[1.,2.,3.,4.],'assists':[0,2,5,6]})
        result=calculate(x,draws=64)
        self.assertEqual(result['games'],2);self.assertEqual(len(result['metrics']),4)
        self.assertTrue(all(len(row['game_ci_95'])==2 for row in result['metrics']))

if __name__=='__main__': unittest.main()
