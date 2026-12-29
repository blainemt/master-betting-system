import unittest
import numpy as np
import pandas as pd
import study

class Tests(unittest.TestCase):
    def test_reversal_and_complement(self):
        rows=pd.DataFrame({'p':[.8,.2], 'matchup':[.6,-.6]})
        rows=study.add_interaction(rows)
        self.assertEqual(rows.interaction.tolist(),[.6,-.6])
        for beta in (np.array([.4,-.2,.3]),np.array([-.6,.1])):
            prediction=study.predict(rows,beta)
            self.assertAlmostEqual(float(prediction[0]+prediction[1]),1.)

    def test_outcome_isolation(self):
        data=[]
        for i,day in enumerate(pd.date_range('2021-11-01',periods=16)):
            for team,opp,score,allowed in [(1,2,60+i,70+i),(2,1,70+i,60+i)]:
                data.append(dict(game_id=i+1,season=2022,season_type=2,game_date=day,team_id=team,opponent_team_id=opp,team_score=score,opponent_team_score=allowed))
        raw=pd.DataFrame(data); changed=raw.copy()
        mask=changed.game_id.isin([15,16]);changed.loc[mask,'team_score']+=50;changed.loc[mask,'opponent_team_score']+=50
        a,_=study.assemble(raw);b,_=study.assemble(changed)
        a=a[a.game_id.eq(16)].sort_values('line');b=b[b.game_id.eq(16)].sort_values('line')
        self.assertGreater(len(a),0)
        for c in ('p','matchup','orientation','interaction'):np.testing.assert_allclose(a[c],b[c])

    def test_fit_and_holm(self):
        rng=np.random.default_rng(5); n=500
        rows=pd.DataFrame({'p':rng.uniform(.1,.9,n),'matchup':rng.normal(size=n),'y':rng.integers(0,2,n)})
        rows=study.add_interaction(rows)
        self.assertTrue(np.isfinite(study.fit(rows,True)).all())
        np.testing.assert_allclose(study.r111.holm([.01,.04]),[.02,.04])
        boundary=pd.Timestamp('2022-02-01')-pd.Timedelta(days=1)
        self.assertEqual((pd.to_datetime(pd.Series(['2022-01-30','2022-01-31']))<boundary).tolist(),[True,False])

if __name__=='__main__':unittest.main()
