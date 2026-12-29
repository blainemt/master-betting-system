import unittest
from datetime import date
import study

class StudyTests(unittest.TestCase):
    def test_prior_only_and_same_date_isolation(self):
        prior=[(date(2023,8,1),'2023-24',0,1),(date(2023,8,2),'2023-24',1,0)]
        day=date(2023,8,3)
        one=prior+[(day,'2023-24',1,1),(day,'2023-24',1,0)]
        two=prior+[(day,'2023-24',1,0),(day,'2023-24',1,0)]
        a,_=study.predict(one,min_history=2); b,_=study.predict(two,min_history=2)
        self.assertEqual(a[0][4:],a[1][4:]); self.assertEqual(a[1][4:],b[1][4:])
        self.assertAlmostEqual(a[0][4],21/42)
        self.assertAlmostEqual(a[0][5],(0+50*(21/42))/51)
    def test_invalid_schedule_is_rejected(self):
        with self.assertRaises(ValueError): study.parse(b'{"matches": []}','2023-24')
    def test_identical_predictions_have_zero_difference(self):
        rows=[('2024-01-01','2023-24',i%2,i%2,.5,.5) for i in range(100)]
        out=study.score(rows,draws=100)
        for metric in out['metrics']:
            self.assertEqual(metric['difference'],0); self.assertEqual(metric['holm_p'],1)

if __name__=='__main__': unittest.main()
