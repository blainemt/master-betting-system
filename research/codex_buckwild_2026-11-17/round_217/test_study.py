import datetime as dt, importlib.util, math, pathlib, unittest
p=pathlib.Path(__file__).with_name('study.py'); spec=importlib.util.spec_from_file_location('r217',p); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
AT=dt.datetime(2026,11,25,21,20,tzinfo=dt.timezone.utc)
def pair(i):
 a,b=.8,.9
 return {'game':str(i),'start':'2026-11-25T23:00:00+00:00','book_end':'2026-11-25T21:10:00+00:00','legs':[{'ticker':f'{i}a','player_token':f'{i}a','no_ask':a,'no_ask_size':3},{'ticker':f'{i}b','player_token':f'{i}b','no_ask':b,'no_ask_size':2}], 'forecast':{k:m.joint(a,b,t) for k,t in [('negative',-.5),('independence',0),('positive',.5)]}}
class TestJoint(unittest.TestCase):
 def test_odds(self):
  for t in [-.5,0,.5]:
   x=m.joint(.8,.9,t); self.assertAlmostEqual(x*(1-.8-.9+x), math.exp(t)*(.8-x)*(.9-x), places=12)
  self.assertLess(m.joint(.8,.9,-.5),.72); self.assertGreater(m.joint(.8,.9,.5),.72)
 def test_coverage_and_order(self):
  c,f,e,n=m.basket([pair(i) for i in [5,2,3,1,4]],AT)
  self.assertEqual([x['game'] for x in c],['1','2','3','4']); self.assertEqual(n,5); self.assertAlmostEqual(f['independence'],.72**4); self.assertEqual(e,[])
  c,f,e,n=m.basket([pair(i) for i in [1,2,3]],AT); self.assertEqual(c,[]); self.assertIsNone(f)
 def test_invalid_price_duplicate_and_late(self):
  a=pair(1); bad=pair(2); bad['legs'][0]['no_ask']=.7
  c,f,e,n=m.basket([a,a,bad,pair(3),pair(4),pair(5)],AT); self.assertEqual(len(e),2); self.assertEqual(n,4)
  c,f,e,n=m.basket([pair(i) for i in [1,2,3,4]],AT+dt.timedelta(hours=2)); self.assertEqual(c,[]); self.assertEqual(len(e),4)
 def test_altered_forecast_and_bad_time(self):
  a=pair(1);a['forecast']['positive']=.5; self.assertEqual(len(m.basket([a],AT)[2]),1)
  with self.assertRaises(ValueError):m.parse('2026-11-25T12:00:00')
if __name__=='__main__': unittest.main()
