import importlib.util
from datetime import date, timedelta
from pathlib import Path
import math
import unittest

spec=importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'))
study=importlib.util.module_from_spec(spec); spec.loader.exec_module(study)

class StudyTests(unittest.TestCase):
    def test_joint_formula_enumeration(self):
        x,z=.8,1.3
        p1,p3,base,joint=study.probabilities(x,z)
        expected=sum(math.exp(-x)*x**i/math.factorial(i)*math.exp(-z)*z**j/math.factorial(j)
                     for i in range(1,18) for j in range(18) if i+j>=3)
        self.assertAlmostEqual(joint,expected,12)
        self.assertGreater(joint,base)
        self.assertLessEqual(joint,min(p1,p3))

    def test_same_date_isolation(self):
        first=date(2023,1,1)
        init=[{'day':first+timedelta(days=i),'season':'2223','home':'a','away':'b','first':1,'second':1} for i in range(5)]
        targets=[{'day':first+timedelta(days=6),'season':'2324','home':'a','away':'b','first':0,'second':0},
                 {'day':first+timedelta(days=6),'season':'2324','home':'a','away':'b','first':9,'second':9}]
        rows=study.forecast(init+targets)
        self.assertEqual(rows[0]['candidate'],rows[1]['candidate'])
        changed=study.forecast(init+list(reversed(targets)))
        self.assertEqual(rows[0]['candidate'],changed[0]['candidate'])

    def test_corrupt_season_rejected(self):
        with self.assertRaises(ValueError): study.parse_season(b'Date,HomeTeam,AwayTeam,FTHG,FTAG,HTHG,HTAG,FTR\n','2324')
        with self.assertRaises(ValueError): study.integer('-1')

    def test_scores_and_multiplicity(self):
        rows=[{'season':'2324','base':.4,'candidate':.6,'y':int(i%2==0),'p1':.7,'p3':.6,'y1':1,'y3':1} for i in range(20)]
        result=study.calculate(rows,draws=100)
        self.assertEqual(result['n'],20)
        self.assertAlmostEqual(result['metrics'][0]['difference'],0)
        self.assertEqual(result['metrics'][0]['holm_p'],1)

if __name__=='__main__': unittest.main()
