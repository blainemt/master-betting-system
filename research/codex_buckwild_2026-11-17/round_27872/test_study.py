from datetime import date,timedelta
import unittest
import study

class TestStudy(unittest.TestCase):
    def test_date_isolation(self):
        start=date(2022,1,1)
        history=[(start+timedelta(days=i),'2022-23',i%2,i%2) for i in range(100)]
        day=date(2024,1,1)
        rows=history+[(day,'2023-24',1,1),(day,'2023-24',0,0)]
        out,_=study.predict(rows)
        self.assertEqual(len(out),2)
        self.assertEqual(out[0][3:],out[1][3:])
        self.assertAlmostEqual(out[0][3],(51/102)**2)
        self.assertAlmostEqual(out[0][4],51/102)
    def test_score_identity(self):
        rows=[('a','2023-24',0,.4,.4),('b','2023-24',1,.4,.4)]
        for metric in study.calculate(rows)['metrics']:
            self.assertEqual(metric['difference'],0)
            self.assertEqual(metric['holm_p'],1)
    def test_reject_incomplete_archive(self):
        with self.assertRaises(ValueError): study.parse(b'{"matches":[]}', '2023-24')

if __name__=='__main__': unittest.main()
