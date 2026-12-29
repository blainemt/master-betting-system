import unittest
from datetime import date
import study

class Tests(unittest.TestCase):
    def test_same_date_isolation_and_formula(self):
        data=[(date(2022,1,1),'2021-22',0,1), (date(2023,1,1),'2022-23',1,0),
              (date(2024,1,1),'2023-24',0,0), (date(2024,1,1),'2023-24',0,1),
              (date(2024,1,2),'2023-24',0,1)]
        rows, skipped=study.predict(data,minimum=0)
        self.assertEqual(skipped,0)
        self.assertEqual(rows[0][4:],rows[1][4:])
        baseline=21/42
        self.assertAlmostEqual(rows[0][4],baseline)
        self.assertAlmostEqual(rows[0][5],(1+50*baseline)/51)
        self.assertAlmostEqual(rows[2][4],22/44)
    def test_score_identical_forecasts(self):
        rows=[('x','2023-24',i%2,i%2,.5,.5) for i in range(100)]
        result=study.score(rows)
        for metric in result['metrics']:
            self.assertEqual(metric['difference'],0)
            self.assertEqual(metric['holm_p'],1)
    def test_bad_schedule_rejected(self):
        with self.assertRaises(ValueError): study.validate({'matches':[]},'2021-22')

if __name__=='__main__': unittest.main()
