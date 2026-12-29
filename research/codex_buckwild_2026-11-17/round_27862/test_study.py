import math, unittest
from datetime import date, timedelta
import study

class StudyTests(unittest.TestCase):
    def test_probability(self):
        self.assertAlmostEqual(study.probability(2),1-3*math.exp(-2))
    def test_no_same_or_previous_date_leak(self):
        # At least 100 earlier matches, with the two selected teams present.
        d=date(2023,1,1)
        history=[(d+timedelta(days=i//2),'2022-23','A','B',1,0) for i in range(100)]
        target=(d+timedelta(days=53),'2023-24','A','B',2,0)
        same=(target[0],'2023-24','B','A',50,0)
        previous=(target[0]-timedelta(days=1),'2022-23','A','B',50,0)
        base=study.build(history+[target])
        altered=study.build(history+[target,same,previous])
        self.assertEqual(base[0][3:], next(x[3:] for x in altered if x[1]==target[0].isoformat() and x[2]==1))
    def test_scores_and_holm(self):
        out=study.calc([('2024-25','2024-01-01',1,.4,.5),('2024-25','2024-01-02',0,.4,.5)])
        self.assertAlmostEqual(out['comparisons'][0]['baseline'],.26)
        self.assertAlmostEqual(out['comparisons'][0]['candidate'],.25)
        self.assertTrue(all(0<=x['holm_p']<=1 for x in out['comparisons']))
    def test_reject_bad_schedule(self):
        with self.assertRaises(ValueError): study.parse(b'{"matches":[]}','2021-22',380)

if __name__=='__main__': unittest.main()
