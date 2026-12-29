import unittest
import pandas as pd
import numpy as np
from study import prepare, holm

class StudyTests(unittest.TestCase):
    def test_prior_only_and_week_isolation(self):
        rows=[]
        for w in range(1,9):
            for player in ('a','b'):
                rows.append(dict(player_id=player,game_id=f'{w}-{player}',season=2024,week=w,
                                 season_type='REG',position='QB',attempts=20,sacks_suffered=2 if player=='a' else 1))
        original=pd.DataFrame(rows)
        a,_=prepare(original)
        changed=original.copy()
        changed.loc[changed.week==8,'sacks_suffered']=99
        b,_=prepare(changed)
        cols=['prior_sacks','prior_attempts','prior_exposure','league_rate','base_lambda','candidate_lambda']
        aa=a[a.week==8].sort_values('player_id')[cols].to_numpy()
        bb=b[b.week==8].sort_values('player_id')[cols].to_numpy()
        np.testing.assert_allclose(aa,bb)
        self.assertEqual(len(aa),2)
        self.assertAlmostEqual(aa[0,3],3/43)
    def test_duplicate_and_holm(self):
        rows=[dict(player_id='a',game_id=str(w),season=2024,week=w,season_type='REG',position='QB',attempts=20,sacks_suffered=2) for w in range(1,8)]
        rows.append(rows[0].copy())
        x,c=prepare(pd.DataFrame(rows))
        self.assertEqual(c['duplicate_game_rows_removed'],2)
        self.assertEqual(len(x),1)
        np.testing.assert_allclose(holm([.01,.03,.8,.02]),[.04,.06,.8,.06])

if __name__=='__main__': unittest.main()
