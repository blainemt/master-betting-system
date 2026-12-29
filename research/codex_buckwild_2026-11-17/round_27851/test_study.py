import importlib.util
from datetime import date, timedelta
from pathlib import Path
import unittest
import numpy as np

spec = importlib.util.spec_from_file_location('study27851', Path(__file__).with_name('study.py'))
s = importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

class Tests(unittest.TestCase):
    def test_probability_and_zero_mean(self):
        self.assertEqual(s.probabilities(0, 0), (1., 1.))
        p, q = s.probabilities(1.2, 1.5)
        self.assertTrue(0 < p < 1 and 0 < q < 1)
        self.assertAlmostEqual(p, s.probabilities(1.5, 1.2)[0])
        self.assertTrue(np.isclose(s.distribution(1.5, 'nb').sum(), 1.))

    def test_lag_prevents_previous_day_and_same_day_leak(self):
        first = date(2021, 8, 1)
        rows = [dict(id=str(i), season=2020, day=first+timedelta(days=i*3), home='A', away='B', hg=1, ag=0) for i in range(5)]
        target = dict(id='target', season=2021, day=first+timedelta(days=16), home='A', away='B', hg=1, ag=1)
        fresh = dict(id='recent', season=2021, day=target['day']-timedelta(days=1), home='A', away='B', hg=99, ag=99)
        self.assertEqual(s.predict(rows+[target]), s.predict(rows+[fresh,target])[-1:])

    def test_holm_and_scoring(self):
        rows = [(str(i), 2021, .2, .21, int(i % 4 == 0)) for i in range(200)]
        result = s.score(rows, draws=200)
        self.assertEqual(result['n'], 200)
        self.assertTrue(all(0 <= x['holm_p'] <= 1 for x in result['metrics'].values()))

if __name__ == '__main__': unittest.main()
