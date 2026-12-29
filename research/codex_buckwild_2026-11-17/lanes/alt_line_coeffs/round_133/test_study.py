import importlib.util
from pathlib import Path
import unittest
import numpy as np
import pandas as pd

s = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
m = importlib.util.module_from_spec(s)
s.loader.exec_module(m)

def synthetic():
    rows=[]
    for i, day in enumerate(pd.date_range('2022-11-01', periods=14)):
        a,b=60+i, 70+i
        for team, opp, score, against in [(1,2,a,b),(2,1,b,a)]:
            rows.append(dict(game_id=i+1,season=2021,season_type=2,game_date=day,team_id=team,opponent_team_id=opp,team_score=score,opponent_team_score=against))
    return pd.DataFrame(rows)

class TestStudy(unittest.TestCase):
    def test_target_and_previous_day_score_excluded(self):
        data=synthetic(); a,_=m.assemble(data)
        for gid in (13,14):
            data.loc[(data.game_id==gid)&(data.team_id==1),'team_score']=999
            data.loc[(data.game_id==gid)&(data.team_id==2),'opponent_team_score']=999
        b,_=m.assemble(data)
        x=a[(a.game_id==14)&(a.team_id==1)&(a.threshold==65)].iloc[0]
        z=b[(b.game_id==14)&(b.team_id==1)&(b.threshold==65)].iloc[0]
        self.assertEqual(x['mean'],z['mean']); self.assertEqual(x['matchup'],z['matchup']);self.assertEqual(x['p'],z['p']);self.assertEqual(x['b2b'],1)
    def test_bad_reciprocal_game_excluded(self):
        data=synthetic(); data.loc[(data.game_id==3)&(data.team_id==1),'team_score']=999
        games,_=m.r111.prepare(data)
        self.assertNotIn(3,games.game_id.values)
    def test_nested_and_complement(self):
        frame=pd.DataFrame({'p':[.4,.8],'matchup':[.2,-.1],'orientation':[-1,1],'interaction':[-.2,-.1]})
        np.testing.assert_allclose(m.predict(frame,np.array([.1,.2])),m.predict(frame,np.array([.1,.2,0])))
        y=np.array([1.,0.]);q=m.predict(frame,np.array([.1,.2,.3]))
        np.testing.assert_allclose((q-y)**2,((1-q)-(1-y))**2)
    def test_fit_degenerate_and_holm(self):
        frame=pd.DataFrame({'p':[.5,.5],'y':[0,1],'matchup':[.1,.2],'orientation':[1,1],'interaction':[.1,.2]})
        with self.assertRaises(ValueError):m.fit(frame,True)
        np.testing.assert_allclose(m.r111.holm([.01,.04]),[.02,.04])
    def test_training_boundary_and_game_cluster(self):
        import inspect
        source=inspect.getsource(m.evaluate)
        self.assertIn("rows.game_date < first-pd.Timedelta(days=1)",source)
        self.assertIn("pd.factorize(ev.game_id,sort=True)",source)
        first=pd.Timestamp('2021-02-01')
        dates=pd.to_datetime(['2021-01-30','2021-01-31','2021-02-01'])
        self.assertEqual(list(dates < first-pd.Timedelta(days=1)),[True,False,False])

    def test_earliest_fold_unavailable(self):
        data=synthetic(); events,_=m.assemble(data)
        result=m.evaluate(events,draws=10,coefficient_draws=2)
        self.assertEqual(result['status'],'unavailable: no eligible folds')
        self.assertEqual(result['folds'][0]['training_events'],0)

if __name__=='__main__':unittest.main()
