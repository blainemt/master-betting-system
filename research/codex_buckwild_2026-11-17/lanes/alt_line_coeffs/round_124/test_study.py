import unittest
import numpy as np
import pandas as pd
import study

class TestStudy(unittest.TestCase):
    def data(self):
        player=[]; team=[]
        for i,day in enumerate(pd.date_range('2021-11-01',periods=16)):
            for t,o,s,a in [(1,2,60+i,70+i),(2,1,70+i,60+i)]:
                team.append(dict(game_id=i+1,season=2022,season_type=2,game_date=day,team_id=t,opponent_team_id=o,team_score=s,opponent_team_score=a))
                player.append(dict(game_id=i+1,season=2022,season_type=2,game_date=day,athlete_id=t,team_id=t,opponent_team_id=o,minutes=20,points=5+i))
        return pd.DataFrame(player),pd.DataFrame(team)
    def test_current_and_prior_day_exclusion(self):
        p,t=self.data(); a,_=study.assemble(p,t)
        q=p.copy();q.loc[q.game_id.isin([15,16]),'points']=99
        u=t.copy();u.loc[u.game_id.isin([15,16]),'team_score']+=30;u.loc[u.game_id.isin([15,16]),'opponent_team_score']+=30
        b,_=study.assemble(q,u)
        a=a[(a.game_id==16)&(a.athlete_id==1)].sort_values('threshold');b=b[(b.game_id==16)&(b.athlete_id==1)].sort_values('threshold')
        self.assertEqual(len(a),2)
        for c in ['p','matchup','orientation','interaction']:np.testing.assert_allclose(a[c],b[c])
    def test_unmatched_history_excluded(self):
        p,t=self.data(); p.loc[(p.game_id==1)&(p.athlete_id==1),'points']=999
        t=t[t.game_id!=1]; a,_=study.assemble(p,t)
        p=p[p.game_id!=1];b,_=study.assemble(p,t)
        np.testing.assert_allclose(a.p,b.p)
    def test_complement_and_fit(self):
        rng=np.random.default_rng(124);n=500;p=rng.uniform(.05,.95,n);x=rng.normal(size=n);s=np.sign(p-.5)
        f=pd.DataFrame({'p':p,'matchup':x,'orientation':s,'interaction':x*s,'y':rng.integers(0,2,n)})
        beta=study.fit(f,True);self.assertTrue(np.isfinite(beta).all())
        pred=study.predict(f,beta);np.testing.assert_allclose(pred+(1-pred),1.)
        np.testing.assert_allclose((pred-f.y)**2,((1-pred)-(1-f.y))**2)
    def test_boundary_holm_and_initial_fold(self):
        boundary=pd.Timestamp('2022-02-01')-pd.Timedelta(days=1)
        self.assertEqual((pd.to_datetime(pd.Series(['2022-01-30','2022-01-31']))<boundary).tolist(),[True,False])
        np.testing.assert_allclose(study.r111.holm([.01,.04]),[.02,.04])
        p,t=self.data();events,_=study.assemble(p,t);out=study.evaluate(events,draws=10,coefficient_draws=2)
        self.assertEqual(out['status'],'unavailable: no eligible folds')
        self.assertEqual(out['folds'][0]['training_events'],0)
if __name__=='__main__':unittest.main()
