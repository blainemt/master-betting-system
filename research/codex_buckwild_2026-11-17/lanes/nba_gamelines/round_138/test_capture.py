import datetime as dt
import unittest
from capture import scenarios, select
class TestCapture(unittest.TestCase):
    def test_scenarios(self):
        x=scenarios(.49,.51,.51)
        self.assertAlmostEqual(x['+0.1_YES']['probability'],1-x['+0.1_NO']['probability'])
        self.assertGreater(x['+0.1_YES']['probability'],x['-0.1_YES']['probability'])
        self.assertLess(x['+0.1_YES']['stress_profit'],x['+0.1_YES']['hypothetical_profit'])
        with self.assertRaises(ValueError):scenarios(.6,.5,.4)
    def test_date_and_exposure(self):
        e={'id':'1','start':'2026-12-03T01:00:00+00:00','teams':['BOS','CHI'],'state':'pre'}
        prior={'id':'2','start':'2026-12-02T01:00:00+00:00','teams':['BOS','NYK'],'state':None}
        sched={'20261201':[prior],'20261202':[e],'20261203':[]}
        market={'event_ticker':'KXNBATOTAL-26DEC02BOSCHI','status':'active','yes_bid_dollars':'0.49','yes_ask_dollars':'0.51'}
        rows,counts=select(sched,[market],dt.datetime(2026,12,3,0,0,tzinfo=dt.timezone.utc))
        self.assertEqual(len(rows),0)
        rows,counts=select(sched,[market],dt.datetime(2026,12,1,22,0,tzinfo=dt.timezone.utc))
        self.assertEqual(len(rows),1); self.assertEqual(rows[0]['no_ask_source'],'derived_from_yes_bid')
        market['event_ticker']='KXNBATOTAL-26DEC02BOSNYK'
        self.assertEqual(len(select(sched,[market],dt.datetime(2026,12,1,22,0,tzinfo=dt.timezone.utc))[0]),0)
if __name__=='__main__':unittest.main()
