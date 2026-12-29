import unittest
import numpy as np
import pandas as pd
import study

class TestStudy(unittest.TestCase):
    def test_prior_means_and_duplicate_week_exclusion(self):
        rows = [dict(player_id='p',game_id=str(i),season=2023,week=i,season_type='REG',position='WR',receptions=i) for i in range(1,8)]
        rows += [dict(player_id='p',game_id='x',season=2023,week=8,season_type='REG',position='WR',receptions=100),dict(player_id='p',game_id='y',season=2023,week=8,season_type='REG',position='WR',receptions=200)]
        x,c = study.prepare(pd.DataFrame(rows))
        self.assertEqual(c['duplicate_week_rows_removed'],2)
        self.assertEqual(x.loc[x.week.eq(6),'mu'].iloc[0],3.)
        self.assertEqual(x.loc[x.week.eq(7),'mu'].iloc[0],3.5)
    def test_same_week_target_changes_cannot_change_predictions(self):
        rows=[]
        for i in range(150):
            rows.append(dict(player_id=str(i),game_id=str(i),season=2023,week=1,receptions=i%2,mu=1.+i%3))
        for i in range(10):
            rows.append(dict(player_id='t'+str(i),game_id='t'+str(i),season=2024,week=1,receptions=i%2,mu=1.+i%3))
        x=pd.DataFrame(rows)
        p,_=study.forecast(x,1)
        x.loc[x.season.eq(2024),'receptions']=1-x.loc[x.season.eq(2024),'receptions']
        q,_=study.forecast(x,1)
        np.testing.assert_allclose(p.cal,q.cal,rtol=0,atol=0)
        self.assertTrue((p.train_rows==150).all())
    def test_holm(self):
        np.testing.assert_allclose(study.holm([.04,.01,.03]),[.06,.03,.06])

if __name__=='__main__': unittest.main()
