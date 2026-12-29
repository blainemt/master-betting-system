import datetime as dt, importlib.util, pathlib, unittest
p=pathlib.Path(__file__).parent/'study.py';s=importlib.util.spec_from_file_location('study213',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
def book(t,y,n):return {'ticker':t,'orderbook_fp':{'yes_dollars':[[str(y),'5']],'no_dollars':[[str(n),'5']]}}
def row(t,p):return {'ticker':t,'player_token':p,'player':p}
class Checks(unittest.TestCase):
 def test_selection_order_and_distinct_players(self):
  rows=[row('B','BOB'),row('A','ANN'),row('C','ANN')];books=[book('B',.4,.4),book('A',.4,.4),book('C',.4,.4)]
  pair=m.select(rows,books);self.assertEqual([(x['ticker'],x['side']) for x in pair],[('A','yes'),('B','no')])
 def test_crossed_or_incomplete_fails(self):
  self.assertIsNone(m.select([row('A','A'),row('B','B')],[book('A',.6,.6),book('B',.4,.4)]))
  with self.assertRaises(ValueError):m.select([row('A','A')],[])
 def test_ambiguous_names_rejected(self):
  rows=[row('A','A'),dict(row('B','B'),player='A')]
  self.assertIsNone(m.select(rows,[book('A',.4,.4),book('B',.4,.4)]))
 def test_forecast_order_and_bounds(self):
  a,b=.6,.7;self.assertLess(m.m.joint(a,b,-.5),a*b);self.assertLess(a*b,m.m.joint(a,b,.5));self.assertGreaterEqual(m.m.joint(a,b,-.5),max(0,a+b-1))
 def test_window(self):
  d=dt.date(2026,11,25); self.assertTrue(m.allowed(d,dt.datetime(2026,11,25,21,0,tzinfo=dt.timezone.utc),False));self.assertFalse(m.allowed(d,dt.datetime(2026,11,25,21,15,tzinfo=dt.timezone.utc),False))
if __name__=='__main__':unittest.main()
