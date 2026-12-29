import unittest
import pandas as pd
from study import prepare, score


def row(week, att, tb, player='p', game=None, season=2024):
    return dict(player_id=player,game_id=game or str(week),season=season,week=week,season_type='REG',position='P',pt_att=att,pt_touchback=tb)

class StudyTest(unittest.TestCase):
    def test_no_current_week_or_future_and_formula(self):
        data=[row(i,4,1 if i==1 else 0) for i in range(1,8)]
        x,_=prepare(pd.DataFrame(data))
        pred=x.loc[x.week==6].iloc[0]
        self.assertAlmostEqual(pred.base,2/7)
        self.assertAlmostEqual(pred.candidate,1-(1-2/40)**4)
        data[5]=row(6,7,6)
        y,_=prepare(pd.DataFrame(data))
        self.assertAlmostEqual(pred.candidate,y.loc[y.week==6,'candidate'].iloc[0])
        self.assertNotEqual(x.loc[x.week==7,'candidate'].iloc[0],y.loc[y.week==7,'candidate'].iloc[0])
    def test_duplicates_and_invalid_are_excluded(self):
        data=[row(i,4,0) for i in range(1,7)]+[row(6,4,1),row(7,1,2)]
        x,c=prepare(pd.DataFrame(data))
        self.assertTrue(x.empty)
        self.assertEqual(c['duplicate_game_rows_removed'],2)
    def test_week_collision_not_ordered(self):
        data=[row(i,3,0) for i in range(1,6)]+[row(6,2,1,game='a'),row(6,3,0,game='b'),row(7,4,0)]
        x,c=prepare(pd.DataFrame(data))
        self.assertEqual(c['duplicate_week_rows_removed'],2)
        self.assertEqual(x.week.tolist(),[7])
        self.assertEqual(x.n_prior.iloc[0],5)
    def test_identical_probabilities(self):
        x=pd.DataFrame({'game_id':['a','b'],'any_tb':[0,1],'base':[.5,.5],'candidate':[.5,.5]})
        self.assertTrue(all(m['holm_p']==1 and m['difference']==0 for m in score(x,draws=100)['metrics']))

if __name__=='__main__': unittest.main()
