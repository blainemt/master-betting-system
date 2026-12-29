import importlib.util
import unittest
from datetime import date
from pathlib import Path

spec=importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'))
study=importlib.util.module_from_spec(spec); spec.loader.exec_module(study)

class TestStudy(unittest.TestCase):
    def test_date_gap_and_history(self):
        rows=[]
        for d in range(1,6): rows.append((date(2022,1,d),'2122','h','a',2,0))
        rows += [(date(2022,1,6),'2122','h','a',0,2),(date(2022,1,7),'2122','h','a',0,2)]
        out=study.build_observations(rows)
        self.assertEqual(len(out),1)
        self.assertEqual(out[0][0],date(2022,1,7))
        self.assertAlmostEqual(out[0][2],6/7)
        self.assertAlmostEqual(out[0][3],1/7)
    def test_parser_requires_complete_round_robin(self):
        raw=b'Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR\nF1,01/08/2021,A,B,2,1,H\nF1,08/08/2021,B,A,0,0,D\n'
        self.assertEqual(len(study.parse(raw,'2122',2)),2)
        with self.assertRaises(ValueError): study.parse(raw.replace(b'0,0,D',b'0,0,H'),'2122',2)
        with self.assertRaises(ValueError): study.parse(raw.replace(b'B,A,0,0,D',b'A,B,0,0,D'),'2122',2)
    def test_fit_bounds(self):
        training=[(date(2022,1,1),'2122',.5,.5,i%2) for i in range(200)]
        theta=study.estimate_theta(training)
        self.assertTrue(-.9 <= theta <= .9)
        with self.assertRaises(ValueError): study.estimate_theta(training[:99])

if __name__=='__main__': unittest.main()
