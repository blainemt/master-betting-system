import importlib.util
from datetime import date
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'))
s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

class Tests(unittest.TestCase):
    def test_venue_formula_and_same_day_isolation(self):
        rows=[(date(2022,1,1),'2021-22',(1,'home'),1),(date(2022,1,2),'2021-22',(1,'away'),0),
              (date(2024,1,1),'2023-24',(1,'home'),1),(date(2024,1,1),'2023-24',(1,'away'),0)]
        out,_=s.predict(rows,min_prior=1)
        pooled=6/22; baseline=(1+20*pooled)/22
        self.assertAlmostEqual(out[0][4],baseline)
        self.assertAlmostEqual(out[0][5],(1+20*baseline)/21)
        self.assertAlmostEqual(out[1][5],20*baseline/21)
        self.assertAlmostEqual(out[0][4],out[1][4])
    def test_score_identical(self):
        rows=[('x','2023-24',(1,'home'),i%2,.4,.4) for i in range(100)]
        for metric in s.score(rows,draws=100)['metrics']:
            self.assertEqual(metric['difference'],0)
            self.assertEqual(metric['holm_p'],1)
    def test_parse_rejects_incomplete_schedule(self):
        with self.assertRaises(ValueError): s.parse({'matches':[]},'2021-22')

if __name__=='__main__': unittest.main()
