import unittest
from datetime import date
import study

class Tests(unittest.TestCase):
    def test_schedule_and_half(self):
        teams=[str(i) for i in range(18)]
        matches=[{'team1':a,'team2':b,'date':'2021-09-01','score':{'ft':[1,0],'ht':[0,0]}} for a in teams for b in teams if a!=b]
        rows,c=study.validate({'matches':matches},'2021-22')
        self.assertEqual(len(rows),306); self.assertEqual(rows[0][2:],(1,0))
        matches[0]['score']['ht']=[2,0]
        with self.assertRaises(ValueError): study.validate({'matches':matches},'2021-22')
    def test_same_day_no_leak(self):
        rows=[(date(2022,1,1),'2021-22',1,1), (date(2023,8,1),'2023-24',1,0), (date(2023,8,1),'2023-24',1,1)]
        out,_=study.predict(rows,min_prior=1)
        self.assertEqual(out[0][4:],out[1][4:]); self.assertAlmostEqual(out[0][4],11/41)
        self.assertEqual(study.predict(rows,min_prior=2)[0],[])
    def test_equal_scores_and_holm(self):
        rows=[('d','2023-24',i%2,i%2,.5,.5) for i in range(100)]
        result=study.score(rows)
        for metric in result['metrics']:
            self.assertEqual(metric['difference'],0); self.assertEqual(metric['holm_p'],1)
if __name__=='__main__': unittest.main()
