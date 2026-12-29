import unittest
import numpy as np
import pandas as pd
from study import probabilities, prepare, score


def row(day, pts=12, season=2023, gid=None):
    return {'gid': gid or f'g{day}', 'pid':'p', 'date':pd.Timestamp('2023-01-01',tz='UTC')+pd.Timedelta(days=day), 'season':season, 'dnp':0, 'min':20, 'pts':pts, 'reb':2, 'ast':2}

class Tests(unittest.TestCase):
    def test_grouped_probability(self):
        hist=[(12,2,2)]*10
        base,candidate=probabilities(hist)
        self.assertAlmostEqual(base,(11/12)*((16/20)*(11/12)+(4/20)*(1/12)))
        # x=10..14 has a populated group, x=15..19 has no group and equals pooled.
        expected=(11/12)*((15/20)*((10+4*11/12)/14)+(1/20)*(11/12)+(4/20)*(1/12))
        self.assertAlmostEqual(candidate,expected)
    def test_history_boundary_and_target_isolation(self):
        rows=[row(i*3) for i in range(10)]+[row(29,30),row(30,season=2024)]
        a,_=prepare(pd.DataFrame(rows)); self.assertEqual(len(a),1)
        rows[-1]['pts']=50; b,_=prepare(pd.DataFrame(rows))
        self.assertEqual(a.iloc[0]['candidate'],b.iloc[0]['candidate']); self.assertNotEqual(a.iloc[0].y,b.iloc[0].y)
    def test_invalid_duplicates(self):
        _,c=prepare(pd.DataFrame([row(0),row(0,gid='other'),row(2,pts=-1)]))
        self.assertEqual(c['excluded_rows'],3); self.assertEqual(c['duplicate_identity_rows'],2)
    def test_scoring(self):
        d=pd.DataFrame({'game':['a','a','b'],'player':['p','q','r'],'season':[2024]*3,'y':[0,0,1],'base':[.8]*3,'candidate':[.4]*3})
        res=score(d,1000); self.assertEqual(res['games'],2)
        self.assertAlmostEqual(res['metrics']['brier']['difference'],np.mean((.4-d.y)**2-(.8-d.y)**2))
        self.assertGreaterEqual(res['metrics']['brier']['holm_p'],0)
        with self.assertRaises(ValueError): score(d.assign(y=0),10)
if __name__=='__main__': unittest.main()
