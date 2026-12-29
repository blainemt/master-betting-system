import datetime as dt
import unittest
from capture import calc, select, UTC
class TestCapture(unittest.TestCase):
    def test_complements_and_costs(self):
        a=calc(.48,.50,1,-1,'YES'); b=calc(.48,.50,1,-1,'NO')
        self.assertAlmostEqual(a['probability']+b['probability'],1)
        self.assertAlmostEqual(b['ask'],.52)
        self.assertLess(a['stress_profit'],a['hypothetical_profit'])
    def test_mapping_and_asymmetric_load(self):
        s={'20261201':[{'id':'1','teams':['BOS','LAL']}],'20261202':[{'id':'2','start':'2026-12-02T23:00:00+00:00','teams':['BOS','NYK'],'state':'pre'}],'20261203':[]}
        e=[{'event_ticker':'KXNBAGAME-26DEC02BOSNYK','markets':[{'ticker':'KXNBAGAME-26DEC02BOSNYK-BOS','status':'active','yes_bid':45,'yes_ask':47},{'ticker':'KXNBAGAME-26DEC02BOSNYK-NYK','status':'active','yes_bid':53,'yes_ask':55}]}]
        rows,c=select(s,e,dt.datetime(2026,12,1,tzinfo=UTC))
        self.assertEqual((len(rows),rows[0]['x']), (1,1))
        s['20261202'][0]['state']='post'
        self.assertEqual(len(select(s,e,dt.datetime(2026,12,1,tzinfo=UTC))[0]),0)
if __name__=='__main__':unittest.main()
