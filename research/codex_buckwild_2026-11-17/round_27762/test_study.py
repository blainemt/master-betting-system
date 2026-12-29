import unittest
import numpy as np
import pandas as pd
from study import prepare, probabilities, holm
class StudyTests(unittest.TestCase):
    def test_prior_and_same_week_exclusion(self):
        rows=[dict(player_id='p',game_id=str(i),season=2024,week=i,season_type='REG',position='WR',receptions=i) for i in range(1,8)]
        x,c=prepare(pd.DataFrame(rows)); self.assertEqual(len(x),2); self.assertEqual(x.iloc[0].mu,3.); self.assertEqual(x.iloc[1].mu,3.5)
        x,c=prepare(pd.DataFrame(rows+[dict(rows[-1],game_id='other')]))
        self.assertEqual(c['duplicate_player_week_rows_removed'],2); self.assertEqual(len(x),1)
    def test_probabilities_and_holm(self):
        a,b=probabilities([0.,2.],1); self.assertTrue(np.allclose([a[0],b[0]],[0.,0.])); self.assertTrue(np.all((a>=0)&(a<=1)&(b>=0)&(b<=1)))
        self.assertTrue(np.allclose(holm([.01,.04,.03]),[.03,.06,.06]))
if __name__=='__main__': unittest.main()
