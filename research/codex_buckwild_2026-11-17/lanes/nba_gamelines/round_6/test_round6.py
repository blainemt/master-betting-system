import datetime as dt, unittest
from unittest.mock import patch
import watch, evaluate

class RoundSix(unittest.TestCase):
    def setUp(self):
        self.e={'event_id':'new','start_utc':'2026-11-26T02:00:00+00:00','home':{'abbr':'H'},'away':{'abbr':'A'}}
        self.issue=watch.parse('2026-11-26T01:30:00+00:00')
        self.r={'event_id':'old','start_utc':'2026-11-25T02:00:00+00:00','received_at':'2026-11-25T05:00:00+00:00','home_abbr':'H','away_abbr':'X'}
    def test_recent_yes_and_provenance(self):
        f=watch.recent_flags(self.e,self.issue,[self.r]);self.assertEqual(f['home']['flag'],1);self.assertEqual(f['away']['flag'],0);self.assertEqual(f['home']['event_id'],'old');self.assertEqual(f['home']['hours_between_starts'],24)
    def test_after_issue_rejected(self):
        self.r['received_at']=watch.stamp(self.issue);self.assertEqual(watch.recent_flags(self.e,self.issue,[self.r])['home']['flag'],0)
    def test_final_receipt_must_follow_start(self):
        self.r['received_at']='2026-11-25T01:00:00+00:00';self.assertEqual(watch.recent_flags(self.e,self.issue,[self.r])['home']['flag'],0)
    def test_outside_36_hours(self):
        self.r['start_utc']='2026-11-24T13:59:59+00:00';self.assertEqual(watch.recent_flags(self.e,self.issue,[self.r])['home']['flag'],0)
    def test_duplicate_old_then_corrected(self):
        b={**self.r,'received_at':'2026-11-25T06:00:00+00:00'}
        f=watch.recent_flags(self.e,self.issue,[b,self.r]);self.assertEqual(f['home']['received_at'],b['received_at'])
    def test_opposite_total_direction(self):
        base=watch.probability('total',None,220.5,self.e,113.5,110.5)
        minus=watch.probability('total',None,220.5,self.e,112.5,110.5)
        plus=watch.probability('total',None,220.5,self.e,114.5,110.5)
        self.assertLess(minus,base);self.assertGreater(plus,base)
    def test_selection_after_fees(self):
        r={'yes_penalty_p':.52,'yes_ask':.50,'yes_bid':.49,'yes_ask_size':1}
        self.assertTrue(evaluate.selected(r,'penalty','yes'));r['yes_penalty_p']=.51;self.assertFalse(evaluate.selected(r,'penalty','yes'))
    def test_stress_does_not_reselect(self):
        r={'event_id':'x','result':'yes','yes_penalty_p':.99,'yes_ask':.97,'yes_bid':.96,'yes_ask_size':1}
        self.assertTrue(evaluate.selected(r,'penalty','yes'));out=evaluate.roitest([r],'penalty','yes',.01);self.assertEqual(out['contracts'],1)
    def test_stress_price_exclusion(self):
        r={'event_id':'x','result':'yes','yes_penalty_p':.9999,'yes_ask':.99,'yes_bid':.98,'yes_ask_size':1}
        out=evaluate.roitest([r],'penalty','yes',.01);self.assertEqual(out['stress_exclusions'],1)
    def test_family_count_all_missing(self):
        out=evaluate.evaluate([]);self.assertEqual(len(out),24);self.assertTrue(all(r['bh_q']==1 for r in out));self.assertTrue(all(r['p_two_sided'] is None for r in out))
    def test_discovery_refuses_before_read(self):
        class Before(dt.datetime):
            @classmethod
            def now(cls,tz=None): return cls(2026,11,25,tzinfo=tz)
        with patch.object(evaluate.dt,'datetime',Before),patch.object(watch,'read',side_effect=AssertionError('read too early')),patch('sys.argv',['evaluate.py','discovery']):
            with self.assertRaises(SystemExit): evaluate.main()
    def test_validation_refuses_before_read(self):
        with patch.object(watch,'read',side_effect=AssertionError('read too early')),patch('sys.argv',['evaluate.py','validation']):
            with self.assertRaises(SystemExit): evaluate.main()

if __name__=='__main__': unittest.main()
