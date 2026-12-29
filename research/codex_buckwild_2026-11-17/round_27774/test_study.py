import unittest
import numpy as np
import pandas as pd
from study import joint, prepare

class StudyTests(unittest.TestCase):
    def test_copula(self):
        a,b=joint(np.array([.5]),np.array([.5]))
        self.assertAlmostEqual(a[0],.25)
        self.assertAlmostEqual(b[0],.25+np.arcsin(.15)/(2*np.pi),places=12)
    def test_prior_and_duplicate_exclusion(self):
        rows=[]
        for week in range(1,11):
            rows.append(dict(player_id='p',game_id=f'g{week}',team='O',opponent_team='D',
                             season=2024,week=week,season_type='REG',sacks_suffered=3 if week%2 else 0,
                             passing_interceptions=1 if week%2 else 0))
        x,c=prepare(pd.DataFrame(rows))
        self.assertEqual(len(x),2)
        self.assertAlmostEqual(x.iloc[0].p_sack,.5)
        rows[-1]['sacks_suffered']=99
        y,_=prepare(pd.DataFrame(rows))
        self.assertAlmostEqual(x.iloc[-1].p_sack,y.iloc[-1].p_sack)
        x,c=prepare(pd.DataFrame(rows+[rows[0]]))
        self.assertEqual(c['duplicate_player_game_rows_removed'],2)
        self.assertEqual(len(x),1)

if __name__=='__main__': unittest.main()
