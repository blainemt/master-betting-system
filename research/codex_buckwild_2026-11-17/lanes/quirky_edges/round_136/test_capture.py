import datetime as dt
import unittest
import capture as c
D=dt.date(2026,12,1); T=dt.datetime(2026,12,1,12,tzinfo=dt.timezone.utc)
def event():
 return {'event_ticker':'KXNCAAMBGAME-26DEC01AB','markets':[{'ticker':'KXNCAAMBGAME-26DEC01AB-A','yes_sub_title':'Alpha','status':'active','yes_bid':60,'yes_ask':64},{'ticker':'KXNCAAMBGAME-26DEC01AB-B','yes_sub_title':'Beta','status':'active','yes_bid':35,'yes_ask':40}]}
def sched(neutral=True, state='pre', when='2026-12-01T16:00:00Z'):
 return {'id':'1','date':when,'status':{'type':{'state':state}},'competitions':[{'neutralSite':neutral,'competitors':[{'team':{'name':'Alpha'}},{'team':{'name':'Beta'}}]}]}
class Checks(unittest.TestCase):
 def test_valid(self):
  r,n=c.select([sched()],[event()],D,T);self.assertEqual(n['selected_games'],1);self.assertAlmostEqual(r[0]['forecasts']['p0'],.64/1.04);self.assertGreater(r[0]['forecasts']['plus_015'],r[0]['forecasts']['p0']);self.assertLess(r[0]['forecasts']['minus_015'],r[0]['forecasts']['p0'])
 def test_guards(self):
  for s in (sched(False),sched(True,'in'),sched(True,'pre','2026-12-01T13:00:00Z')):
   self.assertEqual(len(c.select([s],[event()],D,T)[0]),0)
 def test_ambiguous(self):
  duplicate=sched();duplicate['id']='2';self.assertEqual(len(c.select([sched(),duplicate],[event()],D,T)[0]),0)
 def test_duplicate_event(self):
  with self.assertRaises(ValueError):c.select([sched()],[event(),event()],D,T)
 def test_out_of_window(self):
  with self.assertRaises(ValueError):c.capture('2026-01-01')
 def test_invalid_quotes(self):
  e=event();e['markets'][0]['yes_bid']=99;self.assertEqual(len(c.select([sched()],[e],D,T)[0]),0)
if __name__=='__main__':unittest.main()
