import unittest
import numpy as np
import pandas as pd
import study

class StudyTest(unittest.TestCase):
    def test_probabilities_and_holm(self):
        b,c=study.probs(np.array([0.,1.]),1)
        self.assertEqual(b[0],0); self.assertEqual(c[0],0)
        self.assertLess(c[1],b[1]); self.assertTrue(np.all((c>=0)&(c<=1)))
        np.testing.assert_allclose(study.holm([.03,.01,.04,.2]),[.09,.04,.09,.2])
    def test_strict_prior_and_duplicates(self):
        rows=[]
        for week in range(1,9):
            rows.append(dict(player_id='x',game_id=str(week),team='A',position='K',season_type='REG',season=2024,week=week,fg_made_40_49=1,fg_made_50_59=0,fg_made_60_=0))
        a,_=study.prepare(pd.DataFrame(rows)); rows[-1]['fg_made_40_49']=9
        b,_=study.prepare(pd.DataFrame(rows))
        self.assertEqual(a.iloc[-1].mu,b.iloc[-1].mu)
        rows.append(dict(rows[-1])); c,counts=study.prepare(pd.DataFrame(rows))
        self.assertEqual(counts['duplicate_rows_removed'],2)
        self.assertNotIn(8,c.week.values)
if __name__=='__main__': unittest.main()
