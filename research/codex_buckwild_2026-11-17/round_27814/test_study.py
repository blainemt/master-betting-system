import unittest
import numpy as np
import pandas as pd
from study import prepare,probabilities,holm,calculate

class StudyTests(unittest.TestCase):
    def data(self):
        return pd.DataFrame([dict(player_id=p,position='QB',season=2024,week=w,season_type='REG',game_id=f'g{w}',team='T',attempts=a,rushing_yards=25 if w<=4 else 0,sacks_suffered=3 if w<=4 else 0) for w in range(1,9) for p,a in [('starter',30),('backup',2)]])
    def test_prior_only_and_duplicates(self):
        frame=self.data(); z,_=prepare(frame); a=z[z.week.eq(6)].iloc[0]
        self.assertEqual(a.player_id,'starter');self.assertAlmostEqual(a.p,5/7);self.assertAlmostEqual(a.q,5/7)
        frame.loc[(frame.week==6)&(frame.player_id=='starter'),['attempts','rushing_yards','sacks_suffered']]=[999,999,999]
        z2,_=prepare(frame);b=z2[z2.week.eq(6)].iloc[0]
        self.assertEqual(a.player_id,b.player_id);self.assertEqual(a.p,b.p);self.assertEqual(a.q,b.q)
        frame=pd.concat([frame,frame[(frame.week==5)&(frame.player_id=='starter')]],ignore_index=True)
        z3,c=prepare(frame);self.assertEqual(c['duplicate_player_game_rows'],2);self.assertEqual(z3[z3.week.eq(6)].iloc[0].player_id,'backup')
    def test_arithmetic(self):
        a,b=probabilities([.5,0,1],[.4,.5,1]);np.testing.assert_allclose(a,[.2,0,1]);np.testing.assert_allclose(b,[.23,0,1]);np.testing.assert_allclose(holm([.03,.01]),[.03,.02])
        with self.assertRaises(ValueError):probabilities([1.2],[.5])
    def test_game_clusters(self):
        z=pd.DataFrame(dict(game_id=['a','a','b'],player_id=['a','b','c'],season=[2024]*3,p=[.5]*3,q=[.5]*3,rush_hit=[1,0,1],sack_hit=[1,1,0]))
        r=calculate(z,draws=100);self.assertEqual(r['n_games'],2);self.assertEqual(r['candidate_70_90']['n'],0);self.assertEqual(len(r['scores']),2)

if __name__=='__main__':unittest.main()
