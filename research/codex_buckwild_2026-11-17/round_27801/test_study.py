import unittest
import numpy as np
import pandas as pd
from study import forecasts, prepare

class StudyTests(unittest.TestCase):
    def test_joint_bounds(self):
        a,b=forecasts(np.array([.2,.8,1.]),np.array([.4,.7,1.]))
        self.assertTrue(np.all(b<=a))
        self.assertTrue(np.all(b>=np.maximum(0,np.array([.2,.8,1.])+np.array([.4,.7,1.])-1)))
    def test_strict_prior_and_missing(self):
        rows=[dict(player_id='a',game_id=str(i),season=2022,week=i,season_type='REG',punt_returns=1,kickoff_returns=i%2) for i in range(1,8)]
        rows[6]['kickoff_returns']=np.nan
        x,counts=prepare(pd.DataFrame(rows))
        self.assertEqual(len(x),1)
        self.assertAlmostEqual(x.iloc[0].pa,6/7)
        self.assertAlmostEqual(x.iloc[0].pb,4/7)
        self.assertEqual(counts['invalid_or_missing'],1)
    def test_duplicate_week_excluded(self):
        rows=[dict(player_id='a',game_id=str(i),season=2022,week=i,season_type='REG',punt_returns=1,kickoff_returns=1) for i in range(1,7)]
        rows.append(dict(rows[-1],game_id='other'))
        x,counts=prepare(pd.DataFrame(rows))
        self.assertTrue(x.empty)
        self.assertEqual(counts['duplicate_player_week'],2)

if __name__=='__main__': unittest.main()
