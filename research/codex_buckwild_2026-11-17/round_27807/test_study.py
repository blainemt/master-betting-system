import unittest
import pandas as pd
from study import prepare, calculate

class StudyTest(unittest.TestCase):
    def test_prior_only_and_same_day_conflict(self):
        rows=[]
        for i in range(12):
            rows.append(dict(game_pk=i+1,season=2024,official_date=f'2024-04-{i+1:02}',game_type='R',status='Final',sched_innings=9,away_id=2,home_id=1,away_score=2,home_score=4))
        d=pd.DataFrame(rows)
        x,_=prepare(d)
        self.assertEqual(len(x),4)
        one=x[(x.game==11)&(x.team==1)].iloc[0]
        self.assertAlmostEqual(one.mu,4)
        d.loc[10,'home_score']=50
        x2,_=prepare(d)
        self.assertEqual(one.mu,x2[(x2.game==11)&(x2.team==1)].iloc[0].mu)
        duplicate=d.iloc[[10]].copy(); duplicate['game_pk']=100
        x3,c=prepare(pd.concat([d,duplicate],ignore_index=True))
        self.assertNotIn(11,set(x3.game)); self.assertEqual(c['games_removed_for_team_date_conflict'],2)

    def test_scores_and_adjustment(self):
        z=pd.DataFrame([dict(game=i//2,team=i%2,season=2024,runs=i%7,mu=4.) for i in range(20)])
        r=calculate(z,draws=100)
        self.assertEqual(len(r['scores']),4)
        self.assertTrue(all(0<=v['holm_p']<=1 for v in r['scores']))
        self.assertTrue(all(len(v['ci95'])==2 for v in r['scores']))

if __name__=='__main__': unittest.main()
