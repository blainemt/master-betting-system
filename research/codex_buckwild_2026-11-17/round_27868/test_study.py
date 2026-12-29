import importlib.util
from pathlib import Path
import json
import math
import unittest

spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
s = importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

class StudyTest(unittest.TestCase):
    def test_probability_event_by_enumeration(self):
        x,z=1.2,1.7
        actual=sum(math.exp(-x)*x**i/math.factorial(i)*math.exp(-z)*z**j/math.factorial(j)
                   for i in range(1,20) for j in range(20) if i+j>=3)
        self.assertAlmostEqual(s.prior.probabilities(x,z)[3],actual,places=12)
    def test_invalid_half_and_complete_schedule(self):
        matches=[{'team1':'A','team2':'B','date':'2023-08-01','score':{'ht':[2,0],'ft':[1,0]}},
                 {'team1':'B','team2':'A','date':'2023-08-02','score':{'ht':[0,0],'ft':[0,0]}}]
        with self.assertRaises(ValueError): s.parse(json.dumps({'matches':matches}),'2023-24',2)
    def test_missing_cannot_be_filled_except_zero_final(self):
        m=[{'team1':'A','team2':'B','date':'2023-08-01','score':{'ft':[0,0]}},
           {'team1':'B','team2':'A','date':'2023-08-02','score':{'ft':[1,0]}}]
        with self.assertRaisesRegex(ValueError,'coverage gate'): s.parse(json.dumps({'matches':m}),'2023-24',2)
        m[1]['score']['ht']=[0,0]
        rows,info=s.parse(json.dumps({'matches':m}),'2023-24',2)
        self.assertEqual(info['inferred_zero_zero'],1); self.assertEqual(rows[0]['first'],0)
    def test_same_day_isolation(self):
        from datetime import date, timedelta
        rows=[]; start=date(2022,1,1)
        for k in range(5): rows.append({'day':start+timedelta(days=k),'home':'A','away':'B','first':1,'second':1,'season':'2122'})
        target={'day':start+timedelta(days=8),'home':'A','away':'B','first':1,'second':2,'season':'2324'}
        other={'day':target['day'],'home':'A','away':'C','first':9,'second':9,'season':'2324'}
        self.assertEqual(s.prior.forecast(rows+[target])[0]['candidate'],s.prior.forecast(rows+[other,target])[0]['candidate'])

if __name__=='__main__': unittest.main()
