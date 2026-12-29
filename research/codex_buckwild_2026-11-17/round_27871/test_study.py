import unittest
from datetime import date, timedelta
from study import forecasts, score

class TestStudy(unittest.TestCase):
    def test_date_isolation_and_group_rate(self):
        start = date(2021,1,1)
        games = [(start+timedelta(days=i),'2122','a','b',3,0) for i in range(110)]
        day = start+timedelta(days=111)
        games += [(day,'2324','a','b',3,0), (day,'2324','a','b',0,0)]
        old, _ = forecasts(games)
        games[-2] = (day,'2324','a','b',0,0)
        new, _ = forecasts(games)
        self.assertEqual([r[3:] for r in old], [r[3:] for r in new])
        self.assertEqual(len(old), 2)
        self.assertEqual(old[0][5], 1)
        self.assertAlmostEqual(old[0][3], 106/107)
        self.assertAlmostEqual(old[0][4], 106/107)
    def test_missing_history(self):
        d=date(2021,1,1)
        rows, excluded=forecasts([(d,'2324','a','b',3,0)])
        self.assertEqual(rows, [])
        self.assertEqual(excluded, {'team_history':1})
    def test_score_and_band(self):
        rows=[('a','2324',1,.5,.75,1),('b','2425',0,.5,.25,0)]
        r=score(rows)
        self.assertEqual(r['n'],2)
        self.assertEqual(r['band_n'],1)
        self.assertEqual(r['band_hits'],1)
        self.assertLess(r['metrics'][0]['difference'],0)
        self.assertTrue(all(0<=m['holm_p']<=1 for m in r['metrics']))

if __name__=='__main__': unittest.main()
