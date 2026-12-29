import unittest
from datetime import date
import study

class TestStudy(unittest.TestCase):
    def test_same_date_isolation_and_group(self):
        rows=[]
        for i in range(100):
            rows.append((date(2021,8,1),'2021-22',f'h{i}',f'a{i}',1,0,2,0))
        rows += [(date(2023,8,1),'2023-24','a','b',1,0,1,0),
                 (date(2023,8,1),'2023-24','c','d',1,0,2,0),
                 (date(2023,8,2),'2023-24','e','f',2,0,2,0),
                 (date(2023,8,2),'2023-24','g','h',0,1,0,2)]
        out=study.forecast(rows)
        self.assertEqual(len(out),4)
        self.assertEqual(out[0][4:],out[1][4:])
        self.assertLess(out[3][4],out[0][4])
        self.assertEqual(out[2][2:4],(1,0))
        self.assertEqual(out[3][2:4],(0,1))
    def test_ties_excluded(self):
        row=(date(2024,1,1),'2023-24','a','b',0,0,1,0)
        self.assertEqual(study.forecast([row]),[])
    def test_rejects_bad_schedule(self):
        with self.assertRaises(ValueError): study.parse(b'{"matches": []}','2021-22')
    def test_score_correct(self):
        rows=[('2023-24',f'd{i}',i%2,i%2,.5,.5) for i in range(100)]
        result=study.score(rows)
        self.assertEqual(result['hits'],50)
        for m in result['metrics']:
            self.assertEqual(m['difference'],0.)
            self.assertEqual(m['holm_p'],1.)

if __name__=='__main__': unittest.main()
