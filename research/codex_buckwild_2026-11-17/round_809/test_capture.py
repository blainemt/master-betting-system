import datetime as dt
import unittest
import capture as c

class SelectionTests(unittest.TestCase):
 def setUp(self):
  self.day=dt.date(2026,12,2);self.cutoff=dt.datetime(2026,12,2,13,tzinfo=dt.timezone.utc)
  self.schedule=[{'id':'7','date':'2026-12-02T20:00:00Z','status':{'type':{'state':'pre'}},'competitions':[{'neutralSite':True,'competitors':[{'team':{'displayName':'Alpha'}},{'team':{'displayName':'Beta'}}]}]}]
  def event(series,books):
   ev=series+'-26DEC02AB'
   return {'event_ticker':ev,'markets':[{'ticker':ev+'-'+n,'event_ticker':ev,'status':'active','yes_sub_title':n,'yes_bid_dollars':str(b),'yes_ask_dollars':str(a)} for n,b,a in books]}
  self.full=[event(c.SERIES[1],[('Alpha',.25,.35),('Beta',.65,.75)])]
  self.half=[event(c.SERIES[0],[('Alpha',.30,.38),('Beta',.58,.66)])]
 def runselect(self):return c.select(self.schedule,self.half,self.full,self.cutoff,self.day)
 def test_selection_and_fee(self):
  rows,counts=self.runselect();self.assertEqual(counts['selected_games'],1);r=rows[0]
  self.assertEqual(r['team_key'],'alpha');self.assertAlmostEqual(r['p0_yes'],.34);self.assertLess(r['p1_yes'],r['p0_yes']);self.assertAlmostEqual(r['ask_no'],.70)
  self.assertEqual(r['screen_no'],1-r['p1_yes']-r['ask_no']-r['fee_proxy_no']>=.05)
 def test_neutral_site_and_time(self):
  self.schedule[0]['competitions'][0]['neutralSite']=False;self.assertEqual(len(self.runselect()[0]),0)
  self.schedule[0]['competitions'][0]['neutralSite']=True;self.cutoff=dt.datetime(2026,12,2,19,tzinfo=dt.timezone.utc);self.assertEqual(len(self.runselect()[0]),0)
 def test_invalid_or_ambiguous_books(self):
  self.half[0]['markets'][0]['yes_ask_dollars']='0.29';self.assertEqual(len(self.runselect()[0]),0)
  self.half[0]['markets'][0]['yes_ask_dollars']='0.38';self.full[0]['markets'][1]['yes_bid_dollars']='0.25';self.full[0]['markets'][1]['yes_ask_dollars']='0.35';self.assertEqual(len(self.runselect()[0]),0)
if __name__=='__main__':unittest.main()
