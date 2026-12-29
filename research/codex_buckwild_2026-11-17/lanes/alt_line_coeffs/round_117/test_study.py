import importlib.util
from pathlib import Path
import unittest
import numpy as np
import pandas as pd

spec=importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def fixture():
    rows=[]
    for i, day in enumerate(pd.date_range('2022-11-01',periods=14)):
        a,b=60+i,70+i
        for team,opp,score,against in [(1,2,a,b),(2,1,b,a)]:
            rows.append(dict(game_id=i+1,season=2023,season_type=2,game_date=day,team_id=team,opponent_team_id=opp,team_score=score,opponent_team_score=against))
    return pd.DataFrame(rows)

class TestInteraction(unittest.TestCase):
    def test_team_reversal(self):
        a=np.array(m.signed_features(1,.25,0,-.1))
        b=np.array(m.signed_features(0,-.1,1,.25))
        np.testing.assert_allclose(a,-b)
    def test_no_lookahead(self):
        data=fixture(); before,_=m.assemble(data)
        for gid in (13,14):
            data.loc[(data.game_id==gid)&(data.team_id==1),'team_score']=999
            data.loc[(data.game_id==gid)&(data.team_id==2),'opponent_team_score']=999
        after,_=m.assemble(data)
        a=before[(before.game_id==14)&(before.line==-10.5)].iloc[0]
        b=after[(after.game_id==14)&(after.line==-10.5)].iloc[0]
        for key in ['p','form','b2b','interaction']:
            self.assertAlmostEqual(a[key],b[key])
    def test_reciprocal_rejected(self):
        data=fixture();data.loc[(data.game_id==3)&(data.team_id==1),'team_score']=999
        games,_=m.r111.prepare(data)
        self.assertNotIn(3,games.game_id.values)
    def test_nested_complement_and_holm(self):
        f=pd.DataFrame({'p':[.4,.8],'b2b':[0,1],'form':[.2,-.1],'interaction':[0,-.1]})
        np.testing.assert_allclose(m.predict(f,np.array([.1,.2])),m.predict(f,np.array([.1,.2,0])))
        p=m.predict(f,np.array([.1,.2,.3])); y=np.array([1,0]);np.testing.assert_allclose((p-y)**2,((1-p)-(1-y))**2)
        np.testing.assert_allclose(m.r111.holm([.01,.04]),[.02,.04])
    def test_first_month_cannot_train_itself(self):
        events,_=m.assemble(fixture()); result=m.evaluate(events,draws=10,coefficient_draws=2)
        self.assertEqual(result['status'],'unavailable: no eligible folds')
        self.assertEqual(result['folds'][0]['training_events'],0)
    def test_degenerate_fit(self):
        f=pd.DataFrame({'p':[.5,.5],'y':[0,1],'b2b':[0,0],'form':[.1,.2],'interaction':[0,0]})
        with self.assertRaises(ValueError):m.fit(f,True)

if __name__=='__main__':unittest.main()
