import unittest
from datetime import date
import study

class StudyTests(unittest.TestCase):
    def test_prior_group_formula_and_same_date_isolation(self):
        rows=[(date(2022,1,1),'2021-22',1,1),(date(2022,1,1),'2021-22',2,0),
              (date(2024,1,1),'2023-24',1,0),(date(2024,1,1),'2023-24',2,1)]
        pred,skipped=study.predict(rows,min_prior=2)
        self.assertEqual(skipped,0)
        b=6/22
        self.assertAlmostEqual(pred[0][4],b)
        self.assertAlmostEqual(pred[1][4],b)
        self.assertAlmostEqual(pred[0][5],(1+20*b)/21)
        self.assertAlmostEqual(pred[1][5],20*b/21)

    def test_deficit_extraction_and_schedule_validation(self):
        teams=['t%02d'%i for i in range(20)]
        matches=[{'date':'2023-08-01','team1':h,'team2':a,'score':{'ft':[3,2],'ht':[2,0]}} for h in teams for a in teams if h!=a]
        rows,coverage=study.parse({'matches':matches},'2023-24')
        self.assertEqual(len(rows),380)
        self.assertTrue(all(r[2]==2 and r[3]==0 for r in rows))
        matches[0]['score']['ht']=[1,0]
        rows,_=study.parse({'matches':matches},'2023-24')
        self.assertEqual(rows[0][2],1)
        with self.assertRaises(ValueError): study.parse({'matches':matches[:-1]},'2023-24')

    def test_equal_forecasts_have_no_improvement(self):
        rows=[('2024-01-01','2023-24',1,i%2,.4,.4) for i in range(100)]
        result=study.score(rows,draws=50)
        for m in result['metrics']:
            self.assertEqual(m['difference'],0)
            self.assertEqual(m['holm_p'],1)

if __name__=='__main__': unittest.main()
