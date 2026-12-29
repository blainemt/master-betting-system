import unittest
import numpy as np
import pandas as pd
from study import prepare, probabilities

class TestStudy(unittest.TestCase):
    def test_copula_bounds_and_positive_dependence(self):
        p,q,ind,cand = probabilities([0, 10, 30], [0, 3, 7])
        self.assertTrue(np.all(cand >= ind - 1e-12))
        self.assertTrue(np.all(cand <= np.minimum(p,q) + 1e-12))
        self.assertTrue(np.all(cand >= np.maximum(0,p+q-1) - 1e-12))

    def test_prior_only_and_opposing_match(self):
        rows=[]
        for w in range(1,8):
            for player,pos,team,opp,carries,rec,tgt in [('a','RB','A','B',w,0,0), ('b','WR','B','A',0,w,w)]:
                rows.append(dict(player_id=player, position=pos, team=team, opponent_team=opp,
                    game_id='g'+str(w), season=2024, week=w, season_type='REG', carries=carries,
                    receptions=rec, targets=tgt))
        pairs, counts=prepare(pd.DataFrame(rows))
        self.assertEqual(counts['pairs'], 2)
        last=pairs.loc[pairs.week.eq(7)].iloc[0]
        self.assertEqual(last.prior_carries_rb, 3.5)
        self.assertEqual(last.prior_receptions_wr, 3.5)
        rows[-1]['opponent_team']='C'
        pairs,_=prepare(pd.DataFrame(rows))
        self.assertEqual(len(pairs), 1)

if __name__ == '__main__': unittest.main()
