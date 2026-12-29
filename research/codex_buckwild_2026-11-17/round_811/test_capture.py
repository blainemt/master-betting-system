import datetime as dt
import unittest
import capture as c

class Tests(unittest.TestCase):
 def test_probability_and_unequal_spacing(self):
  a={'strike':100,'mid':.6}; b={'strike':104}; z={'strike':110,'mid':.2}
  p0,p1=c.predict(a,b,z)
  self.assertAlmostEqual(p0,.44)
  self.assertAlmostEqual(c.logit(p1),.6*c.logit(.6)+.4*c.logit(.2))
  self.assertGreaterEqual(p1,.2);self.assertLessEqual(p1,.6)
 def test_selection_excludes_invalid_bracket_and_respects_timing(self):
  date=dt.date(2026,12,2); now=dt.datetime(2026,12,2,tzinfo=dt.timezone.utc)
  old={k:getattr(c.s,k) for k in ('schedule','event_map','rows','same_teams')}; oldlad=c.l.ladder
  try:
   c.s.schedule=lambda schedule,date:[{'id':'1','start':now+dt.timedelta(minutes=96),'teams':[{'a'},{'b'}]}]
   c.s.event_map=lambda events,series,date:{'event':events}
   c.s.rows=lambda event:{'a':{},'b':{}}
   c.s.same_teams=lambda names,teams:True
   rows=[{'strike':k,'mid':m,'bid':m-.01,'ask':m+.01,'ticker':str(k)} for k,m in ((100,.42),(104,.3),(108,.18),(112,.10))]
   c.l.ladder=lambda event:rows
   out,_=c.select([],{}, {},now,date)
   self.assertEqual(len(out),1); self.assertEqual(out[0]['target']['strike'],104)
   rows[1].update(mid=.85,bid=.84,ask=.86)
   out,_=c.select([],{}, {},now,date)
   self.assertEqual(out[0]['target']['strike'],104)
   c.s.schedule=lambda schedule,date:[{'id':'1','start':now+dt.timedelta(minutes=94),'teams':[{'a'},{'b'}]}]
   out,_=c.select([],{}, {},now,date);self.assertEqual(out,[])
  finally:
   for k,v in old.items():setattr(c.s,k,v)
   c.l.ladder=oldlad
 def test_endpoints_and_screens_are_finite(self):
  for a,z in ((.99,.01),(.4,.4),(.3,.1)):
   p0,p1=c.predict({'strike':1,'mid':a},{'strike':2},{'strike':3,'mid':z})
   self.assertTrue(0<p0<1 and 0<p1<1)

if __name__=='__main__':unittest.main()
