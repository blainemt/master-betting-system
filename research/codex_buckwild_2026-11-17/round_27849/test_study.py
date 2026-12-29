import importlib.util
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'))
s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

class Tests(unittest.TestCase):
    def test_bad_and_capped_response(self):
        with self.assertRaises(ValueError): s.parse({'events':[]},2023,1)
        with self.assertRaises(ValueError): s.parse({'events':[{}]*1000},2023,1)
    def test_lag(self):
        rows=[]
        for i in range(120):
            d=s.dt.date(2022,1,1)+s.dt.timedelta(days=i*2)
            rows.append({'id':str(i),'home':'a','away':'b','total':40+i%5,'date':d.isoformat(),'season':2022})
        # An extreme outcome on the preceding UTC date must not change target prediction.
        rows.append({'id':'x','home':'a','away':'b','total':999,'date':'2023-01-01','season':2023})
        rows.append({'id':'y','home':'a','away':'b','total':48,'date':'2023-01-02','season':2023})
        a=s.predict(rows)[-1]; rows[-2]['total']=1; b=s.predict(rows)[-1]
        self.assertEqual(a[3:],b[3:])
    def test_holm(self): self.assertEqual(list(s.old.holm([.01,.04])),[.02,.04])

if __name__=='__main__': unittest.main()
