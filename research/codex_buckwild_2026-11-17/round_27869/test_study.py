import unittest
from datetime import date,timedelta
import numpy as np
from study import forecasts,score

class StudyTests(unittest.TestCase):
    def test_same_date_isolation(self):
        d=date(2023,1,1); rows=[]
        for i in range(120):
            day=d+timedelta(days=i)
            rows.extend([(day,'2223','a','b',1,0),(day,'2223','c','d',1,1)])
        target=d+timedelta(days=121)
        rows.extend([(target,'2324','a','b',2,0),(target,'2324','c','d',1,2)])
        original=forecasts(rows)
        rows[-2]=(target,'2324','a','b',20,0)
        changed=forecasts(rows)
        self.assertEqual(original[0][3:],changed[0][3:]); self.assertEqual(original[1][3:],changed[1][3:])
        self.assertEqual(len(original),2)
    def test_score_and_holdout(self):
        rows=[('d','2324',0,.2,.1),('e','2425',1,.4,.6)]
        res=score(rows); self.assertEqual(res['n'],2); self.assertEqual(res['hits'],1)
        self.assertLess(res['metrics'][0]['difference'],0)
        self.assertTrue(all(0<=m['holm_p']<=1 for m in res['metrics']))

if __name__=='__main__':unittest.main()
