import unittest
import numpy as np
import pandas as pd
from study import prepare, probabilities, holm, calculate

class StudyTests(unittest.TestCase):
    def data(self):
        rows=[]
        for week in range(1, 9):
            for player, position, attempts, targets in [('qb','QB',30,0),('wr','WR',0,8),('wr2','WR',0,4)]:
                rows.append(dict(player_id=player,position=position,season=2024,week=week,season_type='REG',game_id=f'g{week}',team='T',attempts=attempts,targets=targets,rushing_yards=25 if week<=4 else 0,receiving_yards=10 if week<=4 else 50))
        return pd.DataFrame(rows)

    def test_prior_only_selection_and_duplicates(self):
        frame=self.data(); z,_=prepare(frame); a=z[z.week.eq(6)].iloc[0]
        self.assertEqual(a.wr_id,'wr'); self.assertAlmostEqual(a.p,5/7); self.assertAlmostEqual(a.q,5/7)
        frame.loc[frame.week.eq(6),'rushing_yards']=999
        frame.loc[frame.week.eq(6),'receiving_yards']=-999
        frame.loc[frame.week.eq(6),'targets']=999
        z2,_=prepare(frame); b=z2[z2.week.eq(6)].iloc[0]
        self.assertEqual(b.wr_id,a.wr_id); self.assertEqual(b.p,a.p); self.assertEqual(b.q,a.q)
        dupe=pd.concat([frame,frame[(frame.week==5)&(frame.player_id=='qb')]],ignore_index=True)
        z3,counts=prepare(dupe); self.assertEqual(counts['duplicate_player_game_rows'],2); self.assertNotIn(6,z3.week.tolist())

    def test_probabilities_and_holm(self):
        a,b=probabilities([.5,0,1],[.4,.5,1]); np.testing.assert_allclose(a,[.2,0,1]); np.testing.assert_allclose(b,[.23,0,1]); np.testing.assert_allclose(holm([.03,.01]),[.03,.02])
        with self.assertRaises(ValueError): probabilities([1.2],[.5])

    def test_game_clusters(self):
        z=pd.DataFrame(dict(game_id=['a','a','b'],qb_id=['a','b','c'],wr_id=['d','e','f'],season=[2024]*3,p=[.5]*3,q=[.5]*3,rush_hit=[1,0,1],under_hit=[1,1,0]))
        r=calculate(z,draws=100); self.assertEqual(r['n_games'],2); self.assertEqual(r['candidate_70_90']['n'],0); self.assertEqual(len(r['scores']),2)

if __name__=='__main__': unittest.main()
