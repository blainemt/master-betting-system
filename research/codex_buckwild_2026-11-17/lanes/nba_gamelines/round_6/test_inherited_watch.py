import datetime as dt, math, unittest
from unittest.mock import patch
import watch
import evaluate

class WatchTest(unittest.TestCase):
    def setUp(self):
        self.e={'event_id':'1','start_utc':'2026-11-25T22:00:00+00:00','day_pt':'2026-11-25','home':{'abbr':'PHI','location':'Philadelphia'},'away':{'abbr':'MIA','location':'Miami'}}
        self.m={'market_type':'binary','status':'active','strike_type':'greater','floor_strike':6.5,'rules_primary':'If Miami wins by more than 6.5 points in the Miami vs Philadelphia Pro Basketball game originally scheduled for Nov 25, 2026, then the market resolves to Yes.'}
        self.issue=watch.parse('2026-11-25T21:30:00+00:00')
    def test_spread_rule(self): self.assertEqual(watch.identify(self.e,self.m,'KXNBASPREAD'),('spread','MIA',6.5))
    def test_altered_team_rejected(self):
        self.m['rules_primary']=self.m['rules_primary'].replace('Miami wins','Boston wins');self.assertIsNone(watch.identify(self.e,self.m,'KXNBASPREAD'))
    def test_later_date_rejected(self):
        self.m['rules_primary']=self.m['rules_primary'].replace('Nov 25','Nov 26');self.assertIsNone(watch.identify(self.e,self.m,'KXNBASPREAD'))
    def test_different_operator_rejected(self):
        self.m['strike_type']='less';self.assertIsNone(watch.identify(self.e,self.m,'KXNBASPREAD'))
    def test_integer_strike_rejected(self):
        self.m['floor_strike']=6.;self.assertIsNone(watch.identify(self.e,self.m,'KXNBASPREAD'))
    def test_moneyline(self):
        self.m['rules_primary']='If Philadelphia wins the Miami vs Philadelphia Pro Basketball game originally scheduled for Nov 25, 2026, then the market resolves to Yes.'
        self.assertEqual(watch.identify(self.e,self.m,'KXNBAGAME'),('win','PHI',0.))
    def test_total(self):
        self.m.update(floor_strike=232.5,rules_primary='If over 232.5 total points are scored in the Miami vs Philadelphia Pro Basketball game originally scheduled for Nov 25, 2026, then the market resolves to Yes.')
        self.assertEqual(watch.identify(self.e,self.m,'KXNBATOTAL'),('total',None,232.5))
    def test_team_total(self):
        self.m.update(floor_strike=110.5,rules_primary='If Miami scores more than 110.5 points in the Miami vs Philadelphia Pro Basketball game originally scheduled for Nov 25, 2026, then the market resolves to Yes.')
        self.assertEqual(watch.identify(self.e,self.m,'KXNBATEAMTOTAL'),('team_total','MIA',110.5))
    def test_fixed_prior(self): self.assertEqual(watch.model_means(self.e,self.issue,[]),(113.5,110.5,0,0))
    def test_unavailable_scores_excluded(self):
        h={'event_id':'0','start_utc':'2026-11-24T01:00:00+00:00','received_at':'2026-11-25T21:30:00+00:00','home_abbr':'PHI','away_abbr':'X','home_score':140,'away_score':100}
        self.assertEqual(watch.model_means(self.e,self.issue,[h]),(113.5,110.5,0,0))
    def test_available_scores_change_means(self):
        h={'event_id':'0','start_utc':'2026-11-24T01:00:00+00:00','received_at':'2026-11-25T21:29:59+00:00','home_abbr':'PHI','away_abbr':'X','home_score':140,'away_score':100}
        self.assertNotEqual(watch.model_means(self.e,self.issue,[h])[0],113.5)
    def test_complement(self):
        a=watch.probability('win','PHI',0,self.e,113.5,110.5);b=watch.probability('win','MIA',0,self.e,113.5,110.5);self.assertAlmostEqual(a+b,1)
    def test_quote_time_guards(self):
        start=watch.parse(self.e['start_utc']);self.assertTrue(watch.is_window(self.issue,start,self.issue-dt.timedelta(minutes=2),self.issue-dt.timedelta(minutes=3)))
        self.assertFalse(watch.is_window(self.issue,start,self.issue-dt.timedelta(minutes=11),self.issue-dt.timedelta(minutes=12)))
        self.assertFalse(watch.is_window(self.issue,start,self.issue+dt.timedelta(seconds=1),self.issue))
        self.assertFalse(watch.is_window(start,start,start-dt.timedelta(minutes=1),start-dt.timedelta(minutes=2)))
    def test_sealed_scoreboard_is_not_fetched(self):
        with patch.object(watch,'fetch',side_effect=AssertionError('must not fetch')):
            with self.assertRaises(ValueError): watch.scoreboard(dt.date(2026,12,23))
    def test_negligible_variance_conservative(self):
        vals={str(i):{'pnl':.58,'cost':1.} for i in range(30)}
        self.assertEqual(evaluate.cluster(vals,'pnl','cost')['p_two_sided'],1.)
    def test_negative_or_null_prices_are_invalid(self):
        for x in (0,1,-.1,math.nan,None): self.assertFalse(evaluate.valid(x))
    def test_fee_and_stress(self):
        self.assertAlmostEqual(evaluate.fee(.5),.0175)
        self.assertAlmostEqual(evaluate.fee(.5,True),.02)
        self.assertAlmostEqual(evaluate.fee(.51),.07*.51*.49)


class SourceDayTest(unittest.TestCase):
    def setUp(self):
        self.day=dt.date(2026,11,25)
        self.event={'event_id':'E','start_utc':'2026-11-26T04:30:00+00:00','day_pt':'2026-11-25','home':{'abbr':'PHI'},'away':{'abbr':'MIA'},'state':'pre','completed':False}
        self.receipt={'received_at':'2026-11-25T22:00:00+00:00','sha256':'a'}
    def test_pt_late_game_in_next_et_day(self):
        def fetch(day): return ([self.event] if day==self.day+dt.timedelta(days=1) else [],self.receipt)
        with patch.object(watch,'scoreboard',side_effect=fetch),patch.object(watch,'append'):
            items,_,errors,conflicts=watch.schedule_for_pt_day(self.day)
        self.assertEqual([x[0]['event_id'] for x in items],['E']);self.assertFalse(errors);self.assertFalse(conflicts)
    def test_source_failure_recorded(self):
        def fetch(day):
            if day!=self.day: raise OSError('offline')
            return [self.event],self.receipt
        with patch.object(watch,'scoreboard',side_effect=fetch),patch.object(watch,'append'):
            _,_,errors,_=watch.schedule_for_pt_day(self.day)
        self.assertEqual(errors[0]['error'],'OSError')
    def test_conflicting_events_removed(self):
        changed=dict(self.event,start_utc='2026-11-26T05:30:00+00:00')
        with patch.object(watch,'scoreboard',side_effect=[([self.event],self.receipt),([changed],self.receipt)]),patch.object(watch,'append'):
            items,_,_,conflicts=watch.schedule_for_pt_day(self.day)
        self.assertEqual(items,[]);self.assertEqual(conflicts,['E'])
    def test_sealed_source_day_never_requested(self):
        called=[]
        def fetch(day): called.append(day);return [],self.receipt
        with patch.object(watch,'scoreboard',side_effect=fetch),patch.object(watch,'append'):
            _,_,errors,_=watch.schedule_for_pt_day(dt.date(2026,12,22))
        self.assertEqual(called,[dt.date(2026,12,22)]);self.assertEqual(errors[0]['error'],'outside_authorized_dates')
    def test_capture_fails_closed_on_schedule_error(self):
        t=watch.parse('2026-11-25T22:00:00+00:00')
        with patch.object(watch,'now',return_value=t),patch.object(watch,'schedule_for_pt_day',return_value=([],[],[{'error':'offline'}],[])),patch.object(watch,'read',return_value=[]),patch.object(watch,'append'),patch.object(watch,'verify_terms',side_effect=AssertionError('must not list')):
            watch.capture()

if __name__=='__main__': unittest.main()
