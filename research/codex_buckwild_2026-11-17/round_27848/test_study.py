import importlib.util
import pathlib
import unittest
spec = importlib.util.spec_from_file_location('study', pathlib.Path(__file__).with_name('study.py'))
s = importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

class Tests(unittest.TestCase):
    def test_probabilities_and_minimum(self):
        self.assertIsNone(s.probs(50,[0]*99))
        self.assertIsNone(s.probs(50,[0]*100))
        a,b=s.probs(50,[-1,1]*50)
        self.assertAlmostEqual(b, 51/102)
        self.assertGreater(a,.5)

    def test_same_day_does_not_enter_history(self):
        rows=[]
        for i in range(110):
            rows.append({'id':str(i),'home':'a','away':'b','total':40+i%4,'date':f'2022-{1+i//28:02d}-{1+i%28:02d}','season':2022})
        date='2023-02-01'
        rows.extend([{'id':'x','home':'a','away':'b','total':10,'date':date,'season':2023}, {'id':'y','home':'a','away':'b','total':90,'date':date,'season':2023}])
        result=s.predict(rows)
        self.assertEqual(len(result),2)
        self.assertEqual(result[0][3:],result[1][3:])

    def test_incomplete_provider_response_fails_closed(self):
        with self.assertRaises(ValueError): s.parse({'count':3,'events':[]},2022)

    def test_holm(self):
        self.assertEqual(list(s.holm([.01,.04])), [.02,.04])

if __name__ == '__main__': unittest.main()
