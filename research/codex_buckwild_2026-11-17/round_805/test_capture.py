import datetime as dt, importlib.util, math, unittest
from pathlib import Path
h=Path(__file__).resolve().parent;spec=importlib.util.spec_from_file_location('capture',h/'capture.py');c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
class Checks(unittest.TestCase):
 def test_prediction_and_complements(self):
  a,b=c.predict(.5,5,False);x,y=c.predict(.5,5,True)
  self.assertAlmostEqual(a,b);self.assertAlmostEqual(a,x);self.assertLess(y,x);self.assertAlmostEqual(y+(1-y),1)
 def test_selection_cutoff_and_width(self):
  date=dt.date(2026,12,2); start='2026-12-02T20:00:00Z';ticker='26DEC02AAABBB'
  ev={'id':'1','date':start,'status':{'type':{'state':'pre'}},'competitions':[{'competitors':[{'team':{'displayName':'AAA'}},{'team':{'displayName':'BBB'}}]}]}
  def m(t,sub,bid,ask,k=None):
   d={'ticker':t,'yes_sub_title':sub,'status':'active','yes_bid_dollars':str(bid),'yes_ask_dollars':str(ask)}
   if k is not None:d.update(strike_type='greater',floor_strike=k,cap_strike=None)
   return d
  tot='KXNCAAMBTOTAL-'+ticker; win='KXNCAAMBGAME-'+ticker
  totals=[{'event_ticker':tot,'markets':[m(tot+'-1','over 140.5 points',.45,.55,140.5),m(tot+'-2','over 145.5 points',.35,.45,145.5)]}]
  games=[{'event_ticker':win,'markets':[m(win+'-A','AAA',.78,.82),m(win+'-B','BBB',.18,.22)]}]
  o,n=c.select([ev],totals,games,dt.datetime.fromisoformat('2026-12-02T17:00:00+00:00'),date)
  self.assertEqual(n['selected_games'],1);self.assertTrue(o[0]['heavy_favorite']);self.assertLess(o[0]['p1_yes'],o[0]['p0_yes'])
  o,n=c.select([ev],totals,games,dt.datetime.fromisoformat('2026-12-02T19:00:00+00:00'),date);self.assertEqual(len(o),0)
  totals[0]['markets'][0]['yes_ask_dollars']='0.70'
  o,n=c.select([ev],totals,games,dt.datetime.fromisoformat('2026-12-02T17:00:00+00:00'),date);self.assertEqual(len(o),0)
if __name__=='__main__':unittest.main()
