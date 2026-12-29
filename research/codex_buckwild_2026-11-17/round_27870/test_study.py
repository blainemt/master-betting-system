import unittest
from datetime import date, timedelta
from study import forecasts, score

class TestStudy(unittest.TestCase):
    def test_date_isolation_and_joint(self):
        start=date(2021,1,1)
        games=[(start+timedelta(days=i),'2122','a','b',3,0) for i in range(120)]
        day=start+timedelta(days=121)
        games += [(day,'2324','c','d',3,0),(day,'2324','e','f',0,0)]
        old=forecasts(games)
        games[-2]=(day,'2324','c','d',0,0)
        new=forecasts(games)
        self.assertEqual(old[0][4:],new[0][4:]); self.assertEqual(old[1][4:],new[1][4:])
        self.assertAlmostEqual(old[0][6],(121/122)**2)
        self.assertAlmostEqual(old[0][7],121/122)
    def test_scoring(self):
        rows=[('a','2324',1,1,.5,.5,.25,.75),('b','2425',0,1,.5,.5,.25,.25)]
        result=score(rows)
        self.assertEqual(result['n'],2); self.assertEqual(result['joint_hits'],1)
        self.assertLess(result['metrics'][0]['difference'],0)
        self.assertTrue(all(0<=x['holm_p']<=1 for x in result['metrics']))
    def test_minimum_history(self):
        d=date(2020,1,1)
        games=[(d+timedelta(days=i),'2122','a','b',1,1) for i in range(99)]
        games.append((d+timedelta(days=100),'2324','a','b',2,1))
        self.assertEqual(forecasts(games),[])

if __name__=='__main__': unittest.main()
