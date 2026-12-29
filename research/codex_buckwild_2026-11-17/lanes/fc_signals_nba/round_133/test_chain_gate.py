import copy
from datetime import datetime, timedelta, timezone
import unittest
from chain_gate import FLAGS, TIMES, check

D = datetime(2026, 11, 20, 0, 0, tzinfo=timezone.utc)

def good():
    r = dict.fromkeys(FLAGS, True)
    r.update(published=D-timedelta(minutes=2), source_receipt=D-timedelta(minutes=1),
             extraction_completed=D, decision=D, known_tip=D+timedelta(minutes=30),
             quote_time=D-timedelta(seconds=60), side='yes', ask=.5, size=1,
             source_id='source', game_id='game', player_id='player', ticker='ticker')
    return r

class GateTests(unittest.TestCase):
    def test_valid_boundaries_both_sides(self):
        for lead in (5, 30, 90):
            for side in ('yes','no'):
                r=good(); r['known_tip']=D+timedelta(minutes=lead); r['side']=side
                self.assertTrue(check(r, lead)['eligible'])
                r['quote_time']=D
                self.assertTrue(check(r, lead)['eligible'])

    def test_flags_fail_closed(self):
        for flag in FLAGS:
            for value in (False, None, 1, 'true'):
                r=good(); r[flag]=value
                self.assertIn(flag, check(r,30)['reasons'])
            r=good(); del r[flag]
            self.assertIn(flag,check(r,30)['reasons'])

    def test_time_missing_and_naive(self):
        for name in TIMES:
            for value in (None, D.replace(tzinfo=None), '2026-11-20'):
                r=good(); r[name]=value
                self.assertIn(name+'_missing_or_naive',check(r,30)['reasons'])
            r=good(); del r[name]
            self.assertIn(name+'_missing_or_naive',check(r,30)['reasons'])

    def test_temporal_breaks(self):
        cases=(('published',D+timedelta(seconds=1),'source_time_order'),
               ('source_receipt',D-timedelta(minutes=3),'source_time_order'),
               ('extraction_completed',D+timedelta(seconds=1),'source_time_order'),
               ('quote_time',D+timedelta(seconds=1),'market_time_order'),
               ('quote_time',D-timedelta(seconds=61),'quote_too_old'),
               ('known_tip',D-timedelta(seconds=1),'market_time_order'),
               ('known_tip',D+timedelta(minutes=30)-timedelta(microseconds=1),'insufficient_lead'))
        for field,value,reason in cases:
            r=good(); r[field]=value
            self.assertIn(reason,check(r,30)['reasons'])

    def test_market_and_lead(self):
        for key in ('source_id','game_id','player_id','ticker'):
            for value in (None, '', '  ', 1):
                r=good(); r[key]=value
                self.assertIn('invalid_'+key,check(r,30)['reasons'])
        for key,values in (('ask',(None,0,1,-1,float('nan'),float('inf'),True,'0.5')),
                           ('size',(None,0,-1,float('nan'),float('inf'),True,'1')),
                           ('side',(None,'YES','under',True))):
            for value in values:
                r=good(); r[key]=value
                self.assertIn('invalid_'+key,check(r,30)['reasons'])
        for lead in (0,15,None,True,'30'):
            self.assertIn('invalid_lead',check(good(),lead)['reasons'])

    def test_no_mutation_order_invariance(self):
        r=good(); before=copy.deepcopy(r)
        self.assertEqual(check(r,30),check(dict(reversed(list(r.items()))),30))
        self.assertEqual(r,before)

if __name__ == '__main__':
    unittest.main(verbosity=2)
