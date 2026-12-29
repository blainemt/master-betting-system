import datetime as dt, unittest
import capture

def market(k,b,a,sub=None):
    return {'ticker':f'KXNCAAMBTOTAL-26DEC01AB-T{k}','event_ticker':'KXNCAAMBTOTAL-26DEC01AB','status':'active','yes_sub_title':sub or f'{k} or more','floor_strike':k,'yes_bid_dollars':str(b),'yes_ask_dollars':str(a)}
class Checks(unittest.TestCase):
    def test_ladder_rejects_unclear_and_bad_spread(self):
        ev={'event_ticker':'KXNCAAMBTOTAL-26DEC01AB','markets':[market(130,.7,.75),market(135,.5,.45),market(140,.2,.25,'under 140')]}
        self.assertEqual([r['strike'] for r in capture.ladder(ev)],[130])
    def test_rejects_duplicate_strikes(self):
        ev={'event_ticker':'KXNCAAMBTOTAL-26DEC01AB','markets':[market(130,.7,.75),market(130,.6,.75)]}
        with self.assertRaises(ValueError):capture.ladder(ev)
    def test_weighted_interpolation_and_start_gate(self):
        target=capture.DATE;start=dt.datetime(2026,12,2,0,tzinfo=dt.timezone.utc)
        sd=[{'id':'1','date':start.isoformat(),'status':{'type':{'state':'pre'}},'competitions':[{'competitors':[{'team':{'displayName':'Alpha'}},{'team':{'displayName':'Beta'}}]}]}]
        key='26DEC01AB';tm={'event_ticker':'KXNCAAMBTOTAL-'+key,'markets':[market(130,.7,.8),market(135,.45,.5),market(140,.2,.3)]}
        prefix='KXNCAAMBGAME-'+key
        gm={'event_ticker':prefix,'markets':[{'ticker':prefix+'-'+n,'event_ticker':prefix,'status':'active','yes_sub_title':n,'yes_bid_dollars':'.4','yes_ask_dollars':'.5'} for n in ('Alpha','Beta')]}
        rows,_=capture.select(sd,[tm],[gm],start-dt.timedelta(hours=2));self.assertEqual(len(rows),1);self.assertAlmostEqual(rows[0]['forecast'],.5)
        rows,_=capture.select(sd,[tm],[gm],start-dt.timedelta(minutes=94));self.assertEqual(len(rows),0)
if __name__=='__main__':unittest.main()
