import datetime as dt
import unittest
import capture

class Checks(unittest.TestCase):
 def setUp(self):
  self.start=capture.timestamp('2026-12-04T00:00:00Z')
  self.current={'new':{'start':self.start,'teams':{'A','B'}}}
  self.previous={'old':{'start':self.start-dt.timedelta(hours=24),'teams':{'A','C'}}}
  self.row={'schedule_id':'new','start':self.start.isoformat(),'event_suffix':'X','target':{'bid':.28,'ask':.32}}
  self.source={'pilot_excluded':False,'errors':[],'selected':[self.row]}
 def test_selection_and_price(self):
  out,ex=capture.transform(self.source,self.current,self.previous)
  self.assertEqual(ex,{});self.assertEqual(len(out),1);self.assertLess(out[0]['p1_yes'],.3)
  self.assertAlmostEqual(out[0]['ask_no_inferred'],.72)
 def test_timing_boundary(self):
  for h,expected in [(11.99,0),(12,1),(48,1),(48.01,0)]:
   self.previous['old']['start']=self.start-dt.timedelta(hours=h)
   self.assertEqual(len(capture.transform(self.source,self.current,self.previous)[0]),expected)
 def test_duplicate_and_pilot(self):
  self.source['selected'].append(self.row)
  with self.assertRaisesRegex(ValueError,'duplicate'):capture.transform(self.source,self.current,self.previous)
  self.source['pilot_excluded']=True
  with self.assertRaisesRegex(ValueError,'pilot'):capture.transform(self.source,self.current,self.previous)
 def test_schedule_pre_only(self):
  ref=capture.timestamp('2026-12-03T14:00:00Z')
  event={'id':'x','date':'2026-12-03T23:00:00Z','status':{'type':{'state':'pre'}},'competitions':[{'competitors':[{'team':{'id':'A'}},{'team':{'id':'B'}}]}]}
  self.assertEqual(len(capture.schedule([event],ref,dt.date(2026,12,3))),1)
  event['status']['type']['state']='post'
  self.assertEqual(capture.schedule([event],ref,dt.date(2026,12,3)),{})
if __name__=='__main__':unittest.main()
