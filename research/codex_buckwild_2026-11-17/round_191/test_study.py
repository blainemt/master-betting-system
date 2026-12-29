import datetime as dt, importlib.util, unittest
from pathlib import Path
p=Path(__file__).with_name('study.py');s=importlib.util.spec_from_file_location('r191',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class ForwardTests(unittest.TestCase):
 def test_window_and_no_backfill(self):
  utc=dt.timezone.utc;day=dt.date(2026,11,25)
  self.assertTrue(m.date_allowed(day,dt.datetime(2026,11,25,18,0,tzinfo=utc),False))
  self.assertFalse(m.date_allowed(day,dt.datetime(2026,11,25,18,15,tzinfo=utc),False))
  self.assertFalse(m.date_allowed(day,dt.datetime(2026,11,26,18,0,tzinfo=utc),False))
  self.assertFalse(m.date_allowed(dt.date(2026,11,24),dt.datetime(2026,11,24,18,0,tzinfo=utc),False))
 def test_pair_model_bounds(self):
  for a,b in [(.75,.78),(.98,.98),(.75,.98)]:
   f=m.r.forecasts(a,b);self.assertAlmostEqual(f['independence'],a*b)
   self.assertGreaterEqual(f['raw_pair'],max(0,a+b-1));self.assertLessEqual(f['raw_pair'],min(a,b))
 def test_wrong_event_rejected_without_fetch(self):
  with self.assertRaisesRegex(ValueError,'event match count'):m.select_game({'event_id':'x'},[],lambda x:None)
 def test_day_after_period_rejected(self):
  self.assertFalse(m.date_allowed(dt.date(2026,12,9),dt.datetime(2026,12,9,18,0,tzinfo=dt.timezone.utc),False))
if __name__=='__main__':unittest.main()
