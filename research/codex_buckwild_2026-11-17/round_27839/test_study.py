import unittest
import numpy as np
import pandas as pd
import study


class StudyTest(unittest.TestCase):
    def test_pair_equation_and_no_cross_game(self):
        x=pd.DataFrame({'game_id':['g1','g1','g2'],'team':['a','a','a'],'season':[2024]*3,
                        'pfr_player_id':['one','two','three'],'candidate':[.8,.7,.9],'y':[1,1,0]})
        a=study.pairs(x)
        self.assertEqual(len(a),1)
        self.assertAlmostEqual(a.baseline.iloc[0],.56)
        self.assertAlmostEqual(a.candidate.iloc[0],.56*(1+.25*.2*.3))
        self.assertEqual(a.y.iloc[0],1)
        with self.assertRaises(ValueError):
            study.pairs(pd.concat([x,x.iloc[[0]]]))

    def test_loss_direction_holm_and_determinism(self):
        x=pd.DataFrame({'game_id':['a','a','b','b'],'team':['x','x','x','x'],'season':[2024]*4,
                        'baseline':[.4,.4,.4,.4],'candidate':[.5,.5,.5,.5],'y':[1,1,0,1]})
        a=study.calculate(x,draws=100,seed=11)
        self.assertEqual(a,study.calculate(x,draws=100,seed=11))
        self.assertEqual(a['n_games'],2)
        self.assertAlmostEqual(a['scores'][0]['difference'],np.mean((x.candidate-x.y)**2-(x.baseline-x.y)**2))
        for row in a['scores']:
            self.assertTrue(0<=row['holm_p']<=1)

    def test_history_is_shifted(self):
        helper=study.helper_module()
        base=pd.DataFrame({'game_id':[f'g{i}' for i in range(7)], 'season':[2024]*7,'game_type':['REG']*7,
            'week':range(1,8),'pfr_player_id':['p']*7,'position':['C']*7,'team':['A']*7,'opponent':['B']*7,
            'offense_snaps':[50]*7,'offense_pct':[1,0.5,1,1,.5,1,1]})
        first,_=helper.prepare(base)
        changed=base.copy(); changed.loc[6,'offense_pct']=.5
        second,_=helper.prepare(changed)
        self.assertAlmostEqual(first.loc[first.week==7,'candidate'].iloc[0],second.loc[second.week==7,'candidate'].iloc[0])

if __name__=='__main__':
    unittest.main()
