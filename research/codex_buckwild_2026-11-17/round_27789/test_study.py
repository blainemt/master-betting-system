import unittest
import numpy as np
import pandas as pd
from study import prepare, probabilities, holm, calculate

class Tests(unittest.TestCase):
    def test_strict_prior_and_duplicate_date(self):
        d=pd.DataFrame([dict(game_id=i+1,season=2025,season_type=2,game_date=f'2025-01-{i+1:02d}',athlete_id=7,minutes=20,did_not_play=False,assists=i,rebounds=i) for i in range(10)])
        a,_=prepare(d)
        self.assertAlmostEqual(a.iloc[0].p,5/9)
        d.loc[7,['assists','rebounds']]=100
        b,_=prepare(d)
        self.assertEqual(a.iloc[0].p,b.iloc[0].p)
        dup=d.iloc[[8]].copy();dup['game_id']=99
        c,_=prepare(pd.concat([d,dup]));self.assertNotIn(9,c.game_id.tolist());self.assertNotIn(99,c.game_id.tolist())
    def test_joint_bounds_and_holm(self):
        p=np.linspace(0,1,101);a,b=probabilities(p,p[::-1]);self.assertTrue(np.all(a<=b))
        self.assertTrue(np.all(b<=np.minimum(p,p[::-1])))
        np.testing.assert_allclose(holm([.01,.04]),[.02,.04])
    def test_game_bootstrap(self):
        x=pd.DataFrame({'game_id':[1,1,2,2], 'athlete_id':[1,2,3,4], 'season':[2025]*4,
                        'p':[.2,.4,.6,.8], 'q':[.3,.5,.7,.9], 'assist_event':[0,1,1,1], 'rebound_event':[0,1,0,1]})
        r=calculate(x,draws=64);self.assertEqual(r['games'],2);self.assertEqual(len(r['metrics']),2)
        self.assertTrue(all(len(x['game_ci_95'])==2 for x in r['metrics']))

if __name__=='__main__':unittest.main()
