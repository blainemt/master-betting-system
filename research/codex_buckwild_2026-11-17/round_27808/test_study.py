import unittest
import numpy as np
import pandas as pd
from study import prepare, probabilities, holm, calculate

class StudyTest(unittest.TestCase):
    def test_prior_only_and_duplicates(self):
        rows=[]
        for week in range(1,9):
            rows.append(dict(player_id='a',position='RB',season=2024,week=week,season_type='REG',game_id=f'g{week}',rushing_yards=40 if week<=4 else 0,receiving_yards=0 if week<=4 else 30))
        frame=pd.DataFrame(rows)
        result,_=prepare(frame)
        week6=result.loc[result.week==6].iloc[0]
        self.assertAlmostEqual(week6.p,5/7)
        self.assertAlmostEqual(week6.q,5/7)
        frame.loc[frame.week==6,'rushing_yards']=999
        frame.loc[frame.week==6,'receiving_yards']=-100
        same,_=prepare(frame)
        self.assertEqual(same.loc[same.week==6,'p'].iloc[0],week6.p)
        self.assertEqual(same.loc[same.week==6,'q'].iloc[0],week6.q)
        dup=pd.concat([frame,frame.loc[frame.week==5]],ignore_index=True)
        after,counts=prepare(dup)
        self.assertEqual(counts['duplicate_player_game_rows_removed'],2)
        self.assertNotIn(6,after.week.tolist())

    def test_probability_and_holm(self):
        a,b=probabilities(np.array([.5,0,1]),np.array([.4,.5,1]))
        np.testing.assert_allclose(a,[.2,0,1])
        np.testing.assert_allclose(b,[.23,0,1])
        np.testing.assert_allclose(holm([.03,.01]),[.03,.02])

    def test_game_clustering_and_empty_band(self):
        x=pd.DataFrame(dict(game_id=['a','a','b'],player_id=['p','q','r'],season=[2024]*3,p=[.5]*3,q=[.5]*3,rush_success=[1,0,1],rec_success=[1,1,0]))
        out=calculate(x,draws=50)
        self.assertEqual(out['n_games'],2)
        self.assertEqual(out['candidate_70_90']['n'],0)
        self.assertIsNone(out['candidate_70_90']['mean'])
        self.assertEqual(len(out['scores']),2)

if __name__=='__main__': unittest.main()
