import importlib.util
from datetime import date
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'))
study=importlib.util.module_from_spec(spec); spec.loader.exec_module(study)

def row(day,season,hh,ha,fh,fa):
    return (day,season,'home','away',hh,ha,fh,fa)

class TestStudy(unittest.TestCase):
    def test_same_day_results_cannot_change_other_predictions(self):
        history=[row(date(2022,1,1),'2021-22',0,0,1,1)]*400
        test=[row(date(2024,1,1),'2023-24',0,0,1,1),row(date(2024,1,1),'2023-24',2,0,2,0)]
        a=study.forecast(history+test)
        test[0]=row(date(2024,1,1),'2023-24',0,0,0,0)
        b=study.forecast(history+test)
        self.assertEqual(a[1][4:],b[1][4:])
        self.assertNotEqual(a[0][3],b[0][3])
    def test_margin_group_and_second_half_target(self):
        history=[row(date(2022,1,1),'2021-22',0,0,0,0)]*400
        out=study.forecast(history+[row(date(2024,1,1),'2023-24',3,1,4,2), row(date(2024,1,2),'2023-24',1,0,1,1)])
        self.assertEqual([(r[2],r[3]) for r in out],[(1,1),(0,0)])
    def test_scores_and_holm_for_identical_probabilities(self):
        data=[('2023-24',f'd{i}',0,i%2,.5,.5) for i in range(100)]
        result=study.score(data)
        self.assertAlmostEqual(result['metrics'][0]['baseline'],.25)
        self.assertEqual([m['holm_p'] for m in result['metrics']],[1,1])
        self.assertEqual(result['band_70_90']['n'],0)
    def test_rejects_insufficient_and_one_class(self):
        with self.assertRaises(ValueError): study.score([])
        with self.assertRaises(ValueError): study.score([('2023-24','x',0,0,.5,.5)]*100)

if __name__=='__main__': unittest.main()
