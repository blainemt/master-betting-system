import unittest
import numpy as np
import pandas as pd
from study import prepare, probabilities, calculate

class StudyTests(unittest.TestCase):
    def test_history_is_strictly_prior(self):
        rows=[dict(player_id='p',game_id=f'g{i}',season=2024,week=i,season_type='REG',position='P',pt_att=4,pt_inside_20=(4 if i==6 else 1)) for i in range(1,7)]
        x,_=prepare(pd.DataFrame(rows));self.assertEqual(len(x),1)
        self.assertEqual(x.iloc[0].prior_att,20);self.assertEqual(x.iloc[0].prior_in,5)
        base,candidate=probabilities(x)
        self.assertAlmostEqual(base[0],1-np.exp(-4*.35));self.assertAlmostEqual(candidate[0],1-np.exp(-4*8.5/30))
    def test_invalid_and_duplicate_rows_are_excluded(self):
        a=dict(player_id='p',game_id='g',season=2024,week=1,season_type='REG',position='P',pt_att=2,pt_inside_20=1)
        b=dict(a,player_id='q',game_id='g2',pt_inside_20=3)
        _,counts=prepare(pd.DataFrame([a,a,b]))
        self.assertEqual(counts['invalid_or_other_rows'],1);self.assertEqual(counts['duplicate_player_game_rows_removed'],2)
    def test_cluster_and_holm(self):
        d=pd.DataFrame(dict(game_id=['g1','g1','g2'],player_id=['a','b','c'],season=[2024]*3,pt_inside_20=[0,1,1],prior_att=[20]*3,prior_n=[5]*3,prior_in=[4,5,8]))
        r=calculate(d,draws=200);self.assertEqual(r['games'],2)
        self.assertTrue(all(0<=m['holm_p']<=1 and len(m['ci95'])==2 for m in r['metrics']))

if __name__=='__main__':unittest.main()
