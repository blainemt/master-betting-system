import unittest,datetime as dt
from study import *
class Tests(unittest.TestCase):
 def test_joint(self):
  for a,b in [(.4,.6),(.9,.9),(.8,.7)]:
   self.assertAlmostEqual(joint(a,b,0),a*b,places=12)
   self.assertLess(joint(a,b,-.5),a*b);self.assertGreater(joint(a,b,1),a*b)
 def test_identity(self):
  self.assertTrue(same_teams(['aa','bb'],[{'aa'},{'bb'}]));self.assertFalse(same_teams(['aa','cc'],[{'aa'},{'bb'}]))
 def test_reject_duplicates(self):
  with self.assertRaises(ValueError):event_map([{'event_ticker':'KXNCAAMB1H-26NOV25AB'}]*2,'KXNCAAMB1H')
 def test_pair_and_cutoff(self):
  when='2026-11-25T22:00:00Z';s=[{'id':'1','date':when,'competitions':[{'competitors':[{'team':{'name':'Alpha'}},{'team':{'name':'Beta'}}]}]}]
  def ev(series):
   key=series+'-26NOV25AB';return {'event_ticker':key,'markets':[{'status':'active','ticker':key+'-'+x,'yes_sub_title':x,'yes_bid_dollars':'.5','yes_ask_dollars':'.6'} for x in ('Alpha','Beta')]}
  a=[ev(SERIES[0])];b=[ev(SERIES[1])]
  out,_=select(s,a,b,dt.datetime.fromisoformat('2026-11-25T20:00:00+00:00'));self.assertEqual(len(out),1);self.assertEqual(out[0]['team_key'],'alpha')
  out,c=select(s,a,b,dt.datetime.fromisoformat('2026-11-25T21:00:00+00:00'));self.assertEqual(out,[]);self.assertEqual(c['excluded_too_near_start'],1)
 def test_invalid_price(self):
  x={'event_ticker':'E','markets':[{'ticker':'E-A','status':'active','yes_sub_title':'A','yes_bid_dollars':'NaN','yes_ask_dollars':'.5'}]};self.assertEqual(rows(x),{})
if __name__=='__main__':unittest.main()
