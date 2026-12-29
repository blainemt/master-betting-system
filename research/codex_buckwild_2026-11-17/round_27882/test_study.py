import unittest
from datetime import date
import study

class TestStudy(unittest.TestCase):
    def test_prediction_same_day_isolation(self):
        rows=[(date(2022,1,1),'2021-22','A',1),(date(2022,1,2),'2021-22','A',0),
              (date(2023,8,1),'2023-24','A',1),(date(2023,8,1),'2023-24','A',0),
              (date(2023,8,2),'2023-24','A',0)]
        out,_=study.predict(rows,min_prior=2)
        p=6/22
        self.assertAlmostEqual(out[0][4],p)
        self.assertAlmostEqual(out[0][5],(1+20*p)/22)
        self.assertEqual(out[0][4:],out[1][4:])
        self.assertAlmostEqual(out[2][4],7/24)
    def test_identical_prediction_scores(self):
        rows=[('x','2023-24','A',i%2,.4,.4) for i in range(100)]
        r=study.score(rows,draws=100)
        for m in r['metrics']:
            self.assertEqual(m['difference'],0.)
            self.assertEqual(m['holm_p'],1.)
    def test_parser_schedule_and_missing_final(self):
        teams=[f'T{i}' for i in range(20)]
        matches=[{'team1':a,'team2':b,'date':'2021-08-01','score':{'ft':[1,1],'ht':[0,1]}} for a in teams for b in teams if a!=b]
        matches[-1]['score']={}
        rows,meta=study.parse({'matches':matches},'2021-22')
        self.assertEqual(len(rows),379)
        self.assertEqual(meta['missing_final'],1)
        self.assertEqual(rows[0][-1],1)
        matches[0]['score']['ht']=[3,1]
        with self.assertRaises(ValueError): study.parse({'matches':matches},'2021-22')
    def test_reject_insufficient_classes(self):
        with self.assertRaises(ValueError): study.score([('x','2023-24','A',0,.4,.4)]*100)

if __name__=='__main__': unittest.main()
