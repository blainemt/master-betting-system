import unittest
from datetime import date
import numpy as np
from study import parse_year, make_predictions, calculate

class Tests(unittest.TestCase):
    def test_coverage_gate(self):
        with self.assertRaisesRegex(ValueError,'coverage gate'):
            parse_year({'events':[]},2024)
    def test_date_batch_prevents_same_day_leak(self):
        rows=[(date(2023,1,i+1),str(i),2023,'A','B',10+i,3+i) for i in range(5)]
        rows += [(date(2024,1,1),'x',2024,'A','B',100,0),(date(2024,1,1),'y',2024,'A','B',0,100)]
        x=make_predictions(rows)
        self.assertEqual(len(x),4)
        self.assertEqual(x[0][4],x[2][4]); self.assertEqual(x[1][4],x[3][4])
    def test_cluster_and_holm(self):
        rows=[(str(i//2),2024,'x',50 if i%3 else 10,25+i%3) for i in range(100)]
        x=calculate(rows,draws=200)
        self.assertEqual(x['n_games'],50); self.assertEqual(len(x['comparisons']),4)
        self.assertTrue(all(0<=v['holm_p']<=1 and np.isfinite(v['difference']) for v in x['comparisons']))

if __name__=='__main__': unittest.main()
