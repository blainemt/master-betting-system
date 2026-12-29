import datetime as dt
import unittest
import study


class TestStudy(unittest.TestCase):
    def test_poisson_tail(self):
        self.assertAlmostEqual(study.prob(0), 0)
        self.assertAlmostEqual(study.prob(1), 1 - 2 / __import__('math').e)

    def test_same_and_previous_day_never_leak(self):
        rows = []
        for i in range(100):
            rows.append(dict(id=str(i), season=2018, date='2018-01-01', home='h', away=str(i), hg=1, ag=1))
        for i, day in enumerate(('2019-01-01','2019-01-02','2019-01-03','2019-01-04')):
            rows.append(dict(id=day, season=2019, date=day, home='h', away='z', hg=2, ag=1))
        first = study.predict(rows)
        changed = [dict(r) for r in rows]
        changed[-3]['hg'] = 0
        second = study.predict(changed)
        a = {r[0]: r for r in first}; b = {r[0]: r for r in second}
        self.assertEqual(a['2019-01-03'][2:4], b['2019-01-03'][2:4])
        self.assertNotEqual(a['2019-01-02'][4], b['2019-01-02'][4])
        self.assertNotEqual(a['2019-01-04'][2:4], b['2019-01-04'][2:4])

    def test_score_and_holm(self):
        rows = [(str(i), 2019, .5, .6, i % 2) for i in range(200)]
        result = study.score(rows)
        self.assertEqual(result['n'], 200)
        self.assertGreater(result['metrics']['brier']['difference'], 0)
        for metric in result['metrics'].values():
            self.assertTrue(0 <= metric['holm_p'] <= 1)
            self.assertEqual(len(metric['ci95']), 2)

if __name__ == '__main__':
    unittest.main()
