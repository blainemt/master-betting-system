import unittest
import numpy as np
import pandas as pd
import study

class StudyTest(unittest.TestCase):
    def test_lag_and_pair_selection(self):
        rows=[]
        for p in ('a','b','c'):
            for w in range(1,8):
                rows.append(dict(player_id=p,game_id='g'+str(w),team='H',season=2024,week=w,
                  season_type='REG',position='LB',def_tackles_solo=10 if w==7 else (3 if p!='c' else 1),def_tackle_assists=0))
        x,c=study.prepare(pd.DataFrame(rows)); pair,_=study.pairs(x)
        z=pair[pair.game_id=='g7'].iloc[0]
        self.assertEqual((z.player_id_1,z.player_id_2),('a','b'))
        self.assertEqual(z.prior_under_1,6)
        self.assertEqual(z.prior_n_1,6)
        self.assertEqual(z.tackles_1,10)
    def test_duplicate_week_excluded(self):
        rows=[dict(player_id='a',game_id='g'+str(w),team='H',season=2024,week=w,season_type='REG',position='LB',def_tackles_solo=1,def_tackle_assists=0) for w in range(1,7)]
        rows.append(dict(rows[-1],game_id='other'))
        x,c=study.prepare(pd.DataFrame(rows))
        self.assertEqual(c['duplicate_week_rows_removed'],2)
        self.assertEqual(len(x),0)
    def test_joint_and_holm(self):
        a,b=study.probabilities([.5,0,1],[.5,.9,1])
        np.testing.assert_allclose(a,[.25,0,1])
        np.testing.assert_allclose(b,[.28125,0,1])
        np.testing.assert_allclose(study.holm([.01,.04]),[.02,.04])
        with self.assertRaises(ValueError): study.probabilities([-1],[.5])

if __name__=='__main__': unittest.main()
