import unittest
import numpy as np
import pandas as pd
from study import prepare, score


def row(day, points=12, reb=2, ast=2, season=2023, game=None):
    return {'gid': game or f'g{day}', 'pid':'p', 'date':pd.Timestamp('2023-01-01',tz='UTC')+pd.Timedelta(days=day), 'season':season,'dnp':0,'min':20,'pts':points,'reb':reb,'ast':ast}

class StudyTest(unittest.TestCase):
    def test_history_boundary_and_joint(self):
        rows = [row(i*3) for i in range(10)] + [row(29,points=30),row(30,season=2024)]
        z, _ = prepare(pd.DataFrame(rows))
        self.assertEqual(len(z), 1)
        self.assertAlmostEqual(z.iloc[0]['base'], 11/12)
        self.assertAlmostEqual(z.iloc[0]['candidate'], (11/12)*(11/12))
        rows[-1]['pts'] = 50
        z2, _ = prepare(pd.DataFrame(rows))
        self.assertEqual(z.iloc[0]['base'], z2.iloc[0]['base'])
        self.assertEqual(z.iloc[0]['candidate'], z2.iloc[0]['candidate'])
        self.assertNotEqual(z.iloc[0]['y'], z2.iloc[0]['y'])
    def test_duplicate_and_invalid_exclusion(self):
        x = row(0); y = row(0,game='other')
        z, counts = prepare(pd.DataFrame([x,y,row(2,points=-1)]))
        self.assertEqual(len(z),0)
        self.assertEqual(counts['duplicate_identity_rows'],2)
        self.assertEqual(counts['excluded_rows'],3)
    def test_scores_and_cluster(self):
        d=pd.DataFrame({'game':['a','a','b'], 'player':['p','q','r'], 'season':[2024]*3, 'y':[0,0,1], 'base':[.8,.8,.8], 'candidate':[.4,.4,.4]})
        result=score(d,draws=1000)
        self.assertAlmostEqual(result['metrics']['brier']['difference'], np.mean((np.array([.4]*3)-d.y)**2-(np.array([.8]*3)-d.y)**2))
        self.assertEqual(result['games'],2)
        self.assertTrue(0 <= result['metrics']['brier']['holm_p'] <= 1)
        with self.assertRaises(ValueError):
            score(d.assign(y=0),draws=10)

if __name__=='__main__': unittest.main()
