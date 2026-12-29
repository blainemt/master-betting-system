import unittest
import pandas as pd
import numpy as np
from study import prepare, evaluate, holm

class StudyTests(unittest.TestCase):
    def fixture(self):
        return pd.DataFrame([dict(player_id='a',game_id=f'g{i}',team='T',season=2024,week=i,season_type='REG',position='QB',attempts=30,completions=20 if i%2 else 19,passing_interceptions=i%2) for i in range(1,9)])
    def test_prior_only_and_selection(self):
        d=self.fixture(); x,_=prepare(d); self.assertEqual(len(x),3)
        row=x[x.week==6].iloc[0]; self.assertAlmostEqual(row.p,4/7); self.assertAlmostEqual(row.q,4/7)
        d.loc[d.week==6,'completions']=29
        x2,_=prepare(d); self.assertEqual(x2[x2.week==6].iloc[0].p,row.p)
        d2=pd.concat([d,d[d.week==7]],ignore_index=True)
        self.assertNotIn(7,prepare(d2)[0].week.tolist())
    def test_scores_and_holm(self):
        x,_=prepare(self.fixture()); result=evaluate(x,draws=100)
        p=x.p.to_numpy(); q=x.q.to_numpy(); y=(x.a.to_numpy() & x.b.to_numpy()); c=p*q*(1+.5*(1-p)*(1-q))
        self.assertAlmostEqual(result['metrics'][0]['candidate'],float(np.mean((c-y)**2)))
        np.testing.assert_allclose(holm([.01,.03]),[.02,.03])

if __name__=='__main__': unittest.main()
