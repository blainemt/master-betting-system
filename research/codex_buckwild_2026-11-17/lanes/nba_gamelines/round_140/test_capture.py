import datetime as dt
import unittest
from capture import exposed, match_event, scenarios, select
class CaptureTests(unittest.TestCase):
    def test_direction_and_fees(self):
        s=scenarios(.49,.51,.51,1)
        self.assertAlmostEqual(s['+0.12_YES']['probability']+s['+0.12_NO']['probability'],1)
        self.assertGreater(s['+0.12_YES']['probability'],s['-0.12_YES']['probability'])
        self.assertLess(s['+0.12_YES']['stress_edge'],s['+0.12_YES']['edge'])
        with self.assertRaises(ValueError): scenarios(.6,.5,.4,1)
    def test_exposure_and_gate(self):
        p={'id':'p','start':'2026-12-01T03:00:00+00:00','home':'LAL','away':'HOU','state':None}
        e={'id':'e','start':'2026-12-02T01:00:00+00:00','home':'HOU','away':'TOR','state':'pre'}
        sched={'20261130':[p],'20261201':[e],'20261202':[],'20261203':[]}
        games=exposed(sched); self.assertEqual(games[0][2][0]['offset_delta'],2)
        self.assertEqual(len(match_event('KXNBATOTAL-26DEC01TORHOU',games)),1)
        m={'event_ticker':'KXNBATOTAL-26DEC01TORHOU','status':'active','yes_bid_dollars':'.49','yes_ask_dollars':'.51','no_ask_dollars':'.51'}
        self.assertEqual(len(select(sched,[m],dt.datetime(2026,12,1,20,tzinfo=dt.timezone.utc))[0]),1)
        self.assertEqual(len(select(sched,[m],dt.datetime(2026,12,2,0,tzinfo=dt.timezone.utc))[0]),0)
        del m['no_ask_dollars']; self.assertEqual(len(select(sched,[m],dt.datetime(2026,12,1,20,tzinfo=dt.timezone.utc))[0]),0)
    def test_double_exposure(self):
        e={'id':'e','start':'2026-12-02T01:00:00+00:00','home':'HOU','away':'TOR','state':'pre'}
        p={'id':'p','start':'2026-12-01T01:00:00+00:00','home':'LAL','away':'HOU','state':None}
        q={'id':'q','start':'2026-12-01T01:00:00+00:00','home':'NYK','away':'TOR','state':None}
        self.assertEqual(len(exposed({'20261130':[p,q],'20261201':[e]})[0][2]),2)
if __name__=='__main__': unittest.main()
