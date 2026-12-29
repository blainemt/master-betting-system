import datetime as dt, importlib.util, math, unittest
from pathlib import Path
p=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('capture',p/'capture.py');c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
D=dt.date(2026,12,2);NOW=dt.datetime(2026,12,2,12,tzinfo=dt.timezone.utc)
def market(event,name,bid,ask):
 return {'ticker':event+'-'+name,'event_ticker':event,'status':'active','yes_sub_title':name,'yes_bid_dollars':str(bid),'yes_ask_dollars':str(ask)}
def fixture(neutral=False, minutes=120, half_bid=.48, half_ask=.52, homes=('home','away')):
 event='26DEC02AWAYHOME';half='KXNCAAMB1H-'+event;full='KXNCAAMBGAME-'+event
 schedule=[{'id':'123','date':(NOW+dt.timedelta(minutes=minutes)).isoformat(),'status':{'type':{'state':'pre'}},'competitions':[{'neutralSite':neutral,'competitors':[{'homeAway':homes[0],'team':{'displayName':'Home'}},{'homeAway':homes[1],'team':{'displayName':'Away'}}]}]}]
 return schedule,[{'event_ticker':half,'markets':[market(half,'Home',half_bid,half_ask),market(half,'Away',.45,.55)]}],[{'event_ticker':full,'markets':[market(full,'Home',.55,.6),market(full,'Away',.4,.45)]}]
class CaptureTests(unittest.TestCase):
 def select(self,**kw):
  return c.select(*fixture(**kw),NOW,D)
 def test_home_and_formula(self):
  rows,count=self.select();self.assertEqual(count['selected_games'],1);r=rows[0]
  self.assertEqual(r['team_key'],'home');self.assertAlmostEqual(r['p1_yes'],1/(1+math.exp(-.12)))
  self.assertAlmostEqual(r['ask_no'],.52);self.assertFalse(r['screen_yes']);self.assertFalse(r['screen_no'])
 def test_neutral_and_ambiguous_home_excluded(self):
  self.assertEqual(len(self.select(neutral=True)[0]),0)
  self.assertEqual(len(self.select(homes=('home','home'))[0]),0)
 def test_tip_and_spread_boundaries(self):
  self.assertEqual(len(self.select(minutes=94)[0]),0)
  self.assertEqual(len(self.select(minutes=95)[0]),1)
  self.assertEqual(len(self.select(half_bid=.4,half_ask=.53)[0]),0)
if __name__=='__main__':unittest.main()
