import unittest
import numpy as np
import pandas as pd
from study import prepare, score


def fixture():
    games=[]; qbs=[]; linemen=[]
    for w in range(1,13):
        gid=f'g{w}'
        games.append(dict(game_id=gid,season=2023,game_type='REG',week=w,home_team='A',away_team='B',home_score=20,away_score=17))
        for team,opp in [('A','B'),('B','A')]:
            qbs.append(dict(game_id=gid,season=2023,season_type='REG',week=w,position='QB',player_id=team+'qb',team=team,sacks_suffered=w%3))
            for j in range(5):
                pid=f'{team}{j if not (w==10 and j==4) else 6}'
                linemen.append(dict(game_id=gid,season=2023,game_type='REG',week=w,position='OL',pfr_player_id=pid,team=team,opponent=opp,offense_snaps=50-j))
    return tuple(map(pd.DataFrame,(games,qbs,linemen)))


class StudyTest(unittest.TestCase):
    def test_prior_only_and_missing_lineup(self):
        g,q,o=fixture(); x,_=prepare(g,q,o)
        a=x.loc[(x.team=='A') & (x.week==10)].iloc[0]
        self.assertEqual(a.disruption,0)
        self.assertAlmostEqual(a.prior_sacks,sum(w%3>=2 for w in range(2,10))/8)
        b=x.loc[(x.team=='A') & (x.week==11)].iloc[0]
        self.assertEqual(b.disruption,1)
        q.loc[(q.team=='A') & (q.week==10),'sacks_suffered']=5
        y,_=prepare(g,q,o)
        self.assertEqual(y.loc[(y.team=='A') & (y.week==10),'prior_sacks'].iloc[0],a.prior_sacks)
        o=o.loc[~((o.team=='A') & (o.week==10))]
        z,_=prepare(g,q,o)
        self.assertFalse(((z.team=='A') & (z.week==11)).any())

    def test_cluster_and_holm(self):
        x=pd.DataFrame({'game_id':['a','a','b','b','c','c'],'hit':[1,0,1,0,1,0], 'baseline':[.4,.6,.4,.6,.4,.6], 'candidate':[.6,.4,.6,.4,.6,.4]})
        result=score(x,draws=100)
        self.assertEqual(result['games'],3)
        self.assertTrue(all(0<=m['holm_p']<=1 for m in result['metrics']))
        self.assertTrue(all(np.isfinite(m['difference']) for m in result['metrics']))

if __name__=='__main__': unittest.main()
