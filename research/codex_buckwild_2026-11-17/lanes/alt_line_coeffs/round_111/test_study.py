import importlib.util
import unittest
from pathlib import Path
import numpy as np
import pandas as pd

spec=importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'))
s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)

class SyntheticStudy(unittest.TestCase):
    def test_history_lag_target_isolation(self):
        rows=[]
        for i in range(9):
            day=pd.Timestamp('2024-01-01')+pd.Timedelta(days=i)
            for team,opp,score,against in [(1,2,60+i,70+i),(2,1,70+i,60+i)]:
                rows.append(dict(game_id=i+1,team_id=team,opponent_team_id=opp,game_date=day,team_score=score,opponent_team_score=against))
        games=pd.DataFrame(rows); base=s.team_features(games); changed=games.copy()
        changed.loc[changed.game_date>=pd.Timestamp('2024-01-08'),'team_score']=999
        changed.loc[changed.game_date>=pd.Timestamp('2024-01-08'),'opponent_team_score']=999
        other=s.team_features(changed)
        cols=['mean','sd','form','allowed','b2b'];a=base[(base.game_id==9)&(base.team_id==1)][cols];b=other[(other.game_id==9)&(other.team_id==1)][cols]
        pd.testing.assert_frame_equal(a.reset_index(drop=True),b.reset_index(drop=True))
        self.assertEqual(a.iloc[0]['mean'],63.)
        self.assertEqual(a.iloc[0]['b2b'],1.)
    def test_probability_complement_and_holm(self):
        p=np.array([.01,.3,.8]); y=np.array([0.,1.,1.])
        np.testing.assert_allclose((p-y)**2,((1-p)-(1-y))**2)
        np.testing.assert_allclose(s.holm([.01,.04,.03,1]),[.04,.09,.09,1])
    def test_fit_and_paired_game_bootstrap(self):
        df=pd.DataFrame({'game_id':np.repeat(np.arange(12),2),'p':np.repeat(.5,24),'y':np.tile([0,1],12),'form':np.tile([-1.,1.],12)})
        beta=s.fit(df,'form');self.assertGreater(beta,0)
        m=s.compare(df,beta,'form',draws=200);self.assertEqual(len(m),2);self.assertTrue(all(x['delta']<0 for x in m))
    def test_invalid_game_removed(self):
        d=pd.DataFrame([dict(game_id=1,season=2023,season_type=2,game_date='2023-01-01',team_id=1,opponent_team_id=2,team_score=70,opponent_team_score=60),dict(game_id=1,season=2023,season_type=2,game_date='2023-01-01',team_id=2,opponent_team_id=1,team_score=61,opponent_team_score=70)])
        self.assertTrue(s.prepare(d)[0].empty)

if __name__=='__main__': unittest.main()
