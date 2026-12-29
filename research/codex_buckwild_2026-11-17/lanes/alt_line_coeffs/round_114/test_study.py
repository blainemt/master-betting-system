import importlib.util
from pathlib import Path
import unittest
import numpy as np
import pandas as pd

s=importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'));m=importlib.util.module_from_spec(s);s.loader.exec_module(m)


def synthetic():
    players=[];teams=[]
    for i,day in enumerate(pd.date_range('2023-01-01',periods=14)):
        game=i+1
        for team,opponent in [(1,2),(2,1)]:
            teams.append(dict(game_id=game,season=2024,season_type=2,game_date=day,team_id=team,opponent_team_id=opponent,team_score=70,opponent_team_score=70))
        players.append(dict(game_id=game,season=2024,season_type=2,game_date=day,athlete_id=7,team_id=1,opponent_team_id=2,minutes=25,points=i+2))
    return pd.DataFrame(players),pd.DataFrame(teams)

class StudyTest(unittest.TestCase):
    def test_invalid_historical_player_never_enters_prior_history(self):
        p,t=synthetic(); p.loc[1,'opponent_team_id']=999
        a,_=m.assemble(p,t);p.loc[1,'points']=100000;b,_=m.assemble(p,t)
        x=a[(a.game_id==14)&(a.threshold==10)].iloc[0];z=b[(b.game_id==14)&(b.threshold==10)].iloc[0]
        self.assertEqual(x['mean'],z['mean']);self.assertEqual(x['form'],z['form'])
    def test_target_and_previous_day_scores_are_excluded(self):
        p,t=synthetic();a,_=m.assemble(p,t);p.loc[12:13,'points']=9999;b,_=m.assemble(p,t)
        x=a[(a.game_id==14)&(a.threshold==10)].iloc[0];z=b[(b.game_id==14)&(b.threshold==10)].iloc[0]
        self.assertEqual(x['mean'],z['mean']);self.assertEqual(x['form'],z['form']);self.assertEqual(x['b2b'],1)
    def test_offset_and_complement(self):
        p=pd.DataFrame({'p':[.4,.8],'b2b':[0,1],'form':[.2,-.1],'interaction':[0,-.1]})
        np.testing.assert_allclose(m.predict(p,np.zeros(3)),p.p)
        y=np.array([1.,0.]); q=m.predict(p,np.array([.1,.2,.3]))
        np.testing.assert_allclose((q-y)**2,((1-q)-(1-y))**2)
    def test_fit_rejects_constant_features(self):
        d=pd.DataFrame({'p':[.5,.5],'y':[0,1],'b2b':[0,0],'form':[.1,.2],'interaction':[0,0]})
        with self.assertRaises(ValueError):m.fit(d,True)
    def test_holm(self):
        np.testing.assert_allclose(m.r111.holm([.01,.04]),[.02,.04])

if __name__=='__main__':unittest.main()
