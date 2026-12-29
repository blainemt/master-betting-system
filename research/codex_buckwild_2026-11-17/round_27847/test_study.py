import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)

class TestStudy(unittest.TestCase):
    def test_empirical_smoothed_and_strict(self):
        normal, empirical = study.probabilities(2.5, [-1]*50 + [1]*50)
        self.assertAlmostEqual(normal, .5)
        self.assertAlmostEqual(empirical, .5)
        self.assertIsNone(study.probabilities(2.5, [0]*100))
        self.assertIsNone(study.probabilities(2.5, [-1,1]*49))

    def test_same_day_cannot_influence_other_forecast(self):
        rows = []
        for i in range(110):
            for k in range(3):
                rows.append({'id':f'{i}-{k}','season':2022,'date':f'{i:03}', 'home':f'h{k}', 'away':f'a{k}', 'goals':i%4})
        target = [{'id':'x','season':2023,'date':'111','home':'h0','away':'a0','goals':1},
                  {'id':'y','season':2023,'date':'111','home':'h1','away':'a1','goals':2}]
        a = study.predict(rows+target)
        target[0]['goals'] = 99
        b = study.predict(rows+target)
        self.assertEqual(a[1][2:4], b[1][2:4])

    def test_incomplete_schedule_rejected(self):
        with self.assertRaises(ValueError): study.validate([])

if __name__ == '__main__': unittest.main()
