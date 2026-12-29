import unittest
import numpy as np
import pandas as pd
from scipy.stats import norm
from study import prepare, probabilities


class StudyTest(unittest.TestCase):
    def test_negative_copula_and_extremes(self):
        p,q,baseline,candidate=probabilities(np.array([0.,2.,5.]),np.array([1.,3.,4.]))
        self.assertTrue(np.isfinite(candidate).all())
        self.assertTrue(np.all(candidate <= baseline))
        self.assertTrue(np.all(candidate >= np.maximum(0,p+q-1)-1e-12))
        # P(X<=0,Y<=0) = 1/4 + asin(rho)/(2*pi), at p=q=0.5.
        mu=2.67406031372356
        _,_,_,joint=probabilities([mu],[mu])
        self.assertAlmostEqual(joint[0], .25+np.arcsin(-.15)/(2*np.pi), places=7)

    def test_prior_only_ranking_and_duplicates(self):
        rows=[]
        for week in range(1,8):
            for player,targets in [('a',8),('b',4),('c',2)]:
                rows.append(dict(player_id=player,game_id=f'g{week}',team='T',season=2024,
                    week=week,season_type='REG',position='WR',targets=targets,
                    receptions=1 if week<6 else (99 if player=='a' else 2)))
        d=pd.DataFrame(rows)
        result,counts=prepare(d)
        first=result[result.week==6].iloc[0]
        self.assertEqual((first.player_id_1,first.player_id_2),('a','b'))
        self.assertEqual(first.prior_receptions_1,1)
        self.assertEqual(first.receptions_1,99)
        self.assertEqual(counts['pairs'],2)
        duplicate=pd.concat([d,d.iloc[[0]]],ignore_index=True)
        _,counts=prepare(duplicate)
        self.assertEqual(counts['duplicate_player_game_rows_removed'],2)

if __name__=='__main__': unittest.main()
