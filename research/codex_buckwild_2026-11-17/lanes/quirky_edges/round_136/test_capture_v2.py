import datetime as dt
import unittest
import capture as c
import capture_v2 as v
import test_capture as t
class Checks(unittest.TestCase):
 def game(self):
  s=t.sched(False,when='2026-12-01T21:00:00Z')
  s['competitions'][0]['competitors'][0]['homeAway']='home';s['competitions'][0]['competitors'][1]['homeAway']='away';return s
 def test_home_selected(self):
  rows,n=v.select([self.game()],[t.event()],t.D,t.T);self.assertEqual(n['selected_games'],1);self.assertEqual(rows[0]['home']['subtitle'],'Alpha')
 def test_time_neutral_and_side(self):
  for field,val in [('date','2026-12-01T23:30:00Z'),('neutral',True),('side','unknown')]:
   s=self.game()
   if field=='date':s['date']=val
   elif field=='neutral':s['competitions'][0]['neutralSite']=val
   else:s['competitions'][0]['competitors'][0]['homeAway']=val
   self.assertEqual(len(v.select([s],[t.event()],t.D,t.T)[0]),0)
 def test_alias_ambiguity(self):
  s=self.game();s['competitions'][0]['competitors'][1]['team']['name']='Alpha'
  self.assertEqual(len(v.select([s],[t.event()],t.D,t.T)[0]),0)
if __name__=='__main__':unittest.main()
