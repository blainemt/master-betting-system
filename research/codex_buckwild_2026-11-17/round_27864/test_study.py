import unittest
import numpy as np
import pandas as pd
from study import probabilities,prepare,score

def row(day,pts=12,season=2023,gid=None):
    return {'gid':gid or f'g{day}','pid':'p','date':pd.Timestamp('2023-01-01',tz='UTC')+pd.Timedelta(days=day),'season':season,'dnp':0,'min':20,'pts':pts,'reb':2,'ast':2}

class Tests(unittest.TestCase):
    def test_formula(self):
        base,cand=probabilities([(12,2,2)]*10)
        self.assertAlmostEqual(base,121/144)
        # Ten smoothed scores: 10,11,12,13,14,15 each allow R+A=4; 16..19 do not.
        self.assertAlmostEqual(cand,(11/12)*((16/20)*(11/12)+(4/20)*(1/12)))
    def test_history_boundary(self):
        rows=[row(i*3) for i in range(10)]+[row(29,30),row(30,season=2024)]
        a,c=prepare(pd.DataFrame(rows)); self.assertEqual(len(a),1)
        rows[-1]['pts']=50; b,_=prepare(pd.DataFrame(rows))
        self.assertEqual(a.iloc[0]['candidate'],b.iloc[0]['candidate']); self.assertNotEqual(a.iloc[0].y,b.iloc[0].y)
        self.assertAlmostEqual(a.iloc[0]['base'],121/144)
    def test_invalid_and_duplicates(self):
        _,c=prepare(pd.DataFrame([row(0),row(0,gid='other'),row(2,pts=-1)]))
        self.assertEqual(c['excluded_rows'],3); self.assertEqual(c['duplicate_identity_rows'],2)
    def test_scores(self):
        d=pd.DataFrame({'game':['a','a','b'],'player':['p','q','r'],'season':[2024]*3,'y':[0,0,1],'base':[.8]*3,'candidate':[.4]*3})
        res=score(d,1000); self.assertEqual(res['games'],2)
        self.assertAlmostEqual(res['metrics']['brier']['difference'],np.mean((.4-d.y)**2-(.8-d.y)**2))
        self.assertGreaterEqual(res['metrics']['brier']['holm_p'],0)
        with self.assertRaises(ValueError): score(d.assign(y=0),10)
if __name__=='__main__': unittest.main()
