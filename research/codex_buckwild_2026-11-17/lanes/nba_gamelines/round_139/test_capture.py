import datetime as dt
import unittest
from capture import match_event, scenarios, select

class Tests(unittest.TestCase):
    def test_scenarios(self):
        x=scenarios(.49,.51,.51,2)
        self.assertAlmostEqual(x['+0.08_YES']['probability'],1-x['+0.08_NO']['probability'])
        self.assertGreater(x['+0.08_YES']['probability'],x['-0.08_YES']['probability'])
        self.assertLess(x['+0.08_YES']['stress_edge'],x['+0.08_YES']['edge'])
        with self.assertRaises(ValueError): scenarios(.6,.5,.4,1)
    def test_identity_alias_date_ambiguity(self):
        e={'id':'1','start':'2026-12-02T01:00:00+00:00','teams':['GSW','NYK'],'state':'pre'}
        games=[('20261201',e,1)]
        self.assertEqual(len(match_event('KXNBATOTAL-26DEC02GSNY',games)),1)
        self.assertEqual(len(match_event('KXNBATOTAL-26DEC03GSNY',games)),0)
        self.assertEqual(len(match_event('KXNBATOTAL-26DEC01GSNY',games+games)),2)
    def test_gate_and_prior_count(self):
        e={'id':'1','start':'2026-12-02T01:00:00+00:00','teams':['BOS','CHI'],'state':'pre'}
        prior={'id':'2','start':'2026-12-01T01:00:00+00:00','teams':['BOS','CHI'],'state':None}
        sched={'20261130':[prior],'20261201':[e],'20261202':[],'20261203':[]}
        market={'event_ticker':'KXNBATOTAL-26DEC01BOSCHI','status':'active','yes_bid_dollars':'0.49','yes_ask_dollars':'0.51'}
        rows,_=select(sched,[market],dt.datetime(2026,12,1,22,0,tzinfo=dt.timezone.utc))
        self.assertEqual(rows[0]['short_rest_count'],2); self.assertEqual(rows[0]['no_ask_source'],'derived_from_yes_bid')
        self.assertEqual(len(select(sched,[market],dt.datetime(2026,12,2,0,0,tzinfo=dt.timezone.utc))[0]),0)
if __name__=='__main__': unittest.main()
