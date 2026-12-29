import datetime as dt
import unittest
import capture
T=dt.date(2026,12,1)
def schedule(neutral=False,state='pre',hour='02:30:00'):
    return {'id':'a','date':f'2026-12-02T{hour}Z','status':{'type':{'state':state}},'competitions':[{'neutralSite':neutral,'competitors':[{'homeAway':'home','team':{'displayName':'Home Team'}},{'homeAway':'away','team':{'displayName':'Away Team'}}]}]}
def event():
    ticker='KXNCAAMBGAME-26DEC01AWAYHOME'
    return {'event_ticker':ticker,'markets':[{'event_ticker':ticker,'ticker':ticker+'-'+x.upper(),'status':'active','yes_sub_title':x+' Team','yes_bid':bid,'yes_ask':ask,'yes_ask_size':8} for x,bid,ask in [('Home',55,60),('Away',37,43)]]}
class CaptureTest(unittest.TestCase):
    def test_selection(self):
        selected,c=capture.select([schedule()],[event()],T,dt.datetime(2026,12,1,15,tzinfo=dt.timezone.utc))
        self.assertEqual(c['selected_games'],1)
        self.assertAlmostEqual(selected[0]['forecasts']['p0'],60/103)
        self.assertEqual(selected[0]['home']['yes_ask'],.6)
    def test_excludes_neutral_and_started(self):
        for e in (schedule(neutral=True),schedule(state='in')):
            s,_=capture.select([e],[event()],T,dt.datetime(2026,12,1,15,tzinfo=dt.timezone.utc));self.assertEqual(s,[])
    def test_minimum_lead(self):
        s,_=capture.select([schedule()],[event()],T,dt.datetime(2026,12,2,1,tzinfo=dt.timezone.utc));self.assertEqual(s,[])
    def test_duplicate_event_fails(self):
        with self.assertRaises(ValueError):capture.select([schedule()],[event(),event()],T,dt.datetime(2026,12,1,15,tzinfo=dt.timezone.utc))
if __name__=='__main__':unittest.main()
