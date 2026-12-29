import datetime as dt
import importlib.util
import unittest
from pathlib import Path
p=Path(__file__).with_name('study.py')
s=importlib.util.spec_from_file_location('study209',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
UTC=dt.timezone.utc
class ForwardTests(unittest.TestCase):
 def test_window_and_no_backfill(self):
  day=dt.date(2026,11,25)
  self.assertTrue(m.date_allowed(day,dt.datetime(2026,11,25,21,0,tzinfo=UTC),False))
  self.assertFalse(m.date_allowed(day,dt.datetime(2026,11,25,21,15,tzinfo=UTC),False))
  self.assertFalse(m.date_allowed(day,dt.datetime(2026,11,26,21,0,tzinfo=UTC),False))
  self.assertFalse(m.date_allowed(dt.date(2026,12,9),dt.datetime(2026,12,9,21,0,tzinfo=UTC),False))
 def test_pilot_is_not_cohort(self):
  self.assertTrue(m.date_allowed(dt.date(2026,11,25),dt.datetime(2026,11,25,1,tzinfo=UTC),True))
  self.assertFalse(m.date_allowed(dt.date(2026,11,25),dt.datetime(2026,11,25,1,tzinfo=UTC),False))
 def test_joint_bounds_and_order(self):
  for a,b in [(.75,.78),(.98,.98),(.75,.98)]:
   f=m.forecasts(a,b)
   self.assertAlmostEqual(f['independence'],a*b)
   self.assertGreaterEqual(f['negative'],max(0,a+b-1))
   self.assertLessEqual(f['positive'],min(a,b))
   self.assertLess(f['negative'],f['independence'])
   self.assertGreater(f['positive'],f['independence'])
 def test_invalid_identity_does_not_fetch(self):
  with self.assertRaisesRegex(ValueError,'event match count'):
   m.select_game({'event_id':'x'},[],lambda _:self.fail('must not fetch'))
 def test_selector_distinct_players_and_completeness(self):
  rows=[{'ticker':'A','player_token':'A','player':'Alice'}, {'ticker':'B','player_token':'B','player':'Bob'}]
  books=[{'ticker':x,'orderbook_fp':{'yes_dollars':[['0.20','5']]}} for x in ('A','B')]
  self.assertEqual(len(m.r.m.select(rows,books)),2)
  with self.assertRaisesRegex(ValueError,'book coverage'):m.r.m.select(rows,books[:1])
  rows[1]['player_token']='A';self.assertIsNone(m.r.m.select(rows,books))
 def test_no_depth_no_selection(self):
  rows=[{'ticker':x,'player_token':x,'player':x} for x in ('A','B')]
  books=[{'ticker':x,'orderbook_fp':{'yes_dollars':[['0.20','0.5']]}} for x in ('A','B')]
  self.assertIsNone(m.r.m.select(rows,books))
if __name__=='__main__':unittest.main()
