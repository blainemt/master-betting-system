import math
import unittest
import numpy as np
import pandas as pd
import study

class TestStudy(unittest.TestCase):
    def test_tail_formulas(self):
        b,c=study.probabilities(2.)
        self.assertAlmostEqual(b,1-math.exp(-2)*3)
        r=1/.15; q=r/(r+2)
        self.assertAlmostEqual(c,1-q**r*(1+r*(1-q)))
        self.assertTrue(0 < c < 1)

    def test_same_week_isolation(self):
        rows=[(2023,w,f'g{w}','A',w%3) for w in range(1,7)]
        rows += [(2024,1,'a','A',0),(2024,1,'b','A',9),(2024,2,'c','A',0)]
        x,_=study.forecasts(pd.DataFrame(rows,columns=['season','week','game_id','team','td']))
        self.assertAlmostEqual(x.iloc[0].base,x.iloc[1].base)
        self.assertNotEqual(x.iloc[1].base,x.iloc[2].base)

    def test_game_bootstrap_and_holm(self):
        rows=pd.DataFrame({'game_id':['a','a','b','b'],'season':[2024]*4,'y':[1,0,1,0],'base':[.5]*4,'candidate':[.6]*4})
        out=study.scores(rows)
        self.assertEqual(out['n_games'],2)
        self.assertAlmostEqual(out['metrics'][0]['difference'],.01)
        self.assertTrue(all(0<=m['holm_p']<=1 for m in out['metrics']))

if __name__ == '__main__': unittest.main()
