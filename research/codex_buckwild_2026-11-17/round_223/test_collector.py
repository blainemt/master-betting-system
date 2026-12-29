import datetime as dt,math,unittest
import collector as c
import selector as s

class Tests(unittest.TestCase):
 def test_slots(self):
  z=c.PT;d=dt.date(2026,11,26)
  self.assertEqual(c.slot(dt.datetime.combine(d,dt.time(5,29),z)),'early')
  self.assertEqual(c.slot(dt.datetime.combine(d,dt.time(5,30),z)),'capture')
  self.assertEqual(c.slot(dt.datetime.combine(d,dt.time(5,45),z)),'missed')
  self.assertEqual(c.slot(dt.datetime(2026,12,10,5,31,tzinfo=z)),'outside')
 def test_joint_frechet(self):
  for a,b in [(0.4,0.9),(0.8,0.8),(0.5,0.5)]:
   for t in [-.5,0,.5,1.]:self.assertTrue(max(0,a+b-1)-1e-12<=s.joint(a,b,t)<=min(a,b)+1e-12)
   self.assertAlmostEqual(s.joint(a,b,0),a*b)
 def test_duplicate_events(self):
  e={'event_ticker':'KXNCAAMB1H-26NOV26FOO'}
  with self.assertRaises(ValueError):s.event_map([e,e],'KXNCAAMB1H',dt.date(2026,11,26))
 def test_status_and_time(self):
  def ev(state):return {'id':'1','date':'2026-11-26T18:00:00Z','status':{'type':{'state':state}},'competitions':[{'competitors':[{'team':{'name':'A'}},{'team':{'name':'B'}}]}]}
  self.assertEqual(len(s.schedule([ev('pre')],dt.date(2026,11,26))),1)
  self.assertEqual(len(s.schedule([ev('post')],dt.date(2026,11,26))),0)
 def test_quotes(self):
  e={'event_ticker':'KXNCAAMB1H-26NOV26FOO','markets':[{'ticker':'KXNCAAMB1H-26NOV26FOO-A','yes_sub_title':'A','status':'active','yes_bid_dollars':'0.51','yes_ask_dollars':'0.50'}]}
  self.assertEqual(s.rows(e),{})
 def test_alias(self):
  self.assertTrue(s.same_teams(['a','b'],[{'a'},{'b'}]))
  self.assertFalse(s.same_teams(['a','x'],[{'a'},{'b'}]))
 def test_exclusive_create(self):
  from unittest.mock import MagicMock,patch
  path=MagicMock();handle=path.open.return_value.__enter__.return_value
  with patch.object(c.os,'fsync'):
   c.write_once(path,{'a':1})
  path.open.assert_called_once_with('xb');handle.write.assert_called_once()
  path.open.side_effect=FileExistsError
  with self.assertRaises(FileExistsError):c.write_once(path,{'a':2})
 def test_pagination_and_cutoff(self):
  from unittest.mock import patch
  import base64,json,hashlib
  def wrapped(o):
   b=json.dumps(o).encode();return {'status':200,'body_b64':base64.b64encode(b).decode(),'sha256':hashlib.sha256(b).hexdigest(),'end':'2026-11-26T13:30:00+00:00'}
  responses=[wrapped({'events':[]}),wrapped({'events':[],'cursor':'next'}),wrapped({'events':[],'cursor':''}),wrapped({'events':[],'cursor':''})]
  with patch.object(s,'get',side_effect=responses) as get:
   rec,out=c.fetch(dt.date(2026,11,26))
   self.assertEqual(get.call_count,4);self.assertEqual(len(rec['reads']),4);self.assertEqual(out['counts']['selected_pairs'],0)
  when=dt.datetime.fromisoformat('2026-11-26T16:00:00+00:00')
  self.assertEqual((when-dt.datetime.fromisoformat('2026-11-26T13:30:00+00:00')).total_seconds(),9000)
 def test_cutoff_rejects_too_near(self):
  ev={'id':'1','date':'2026-11-26T14:00:00Z','status':{'type':{'state':'pre'}},'competitions':[{'competitors':[{'team':{'name':'A'}},{'team':{'name':'B'}}]}]}
  def market(event,name):return {'ticker':event+'-'+name,'yes_sub_title':name,'status':'active','yes_bid_dollars':'.5','yes_ask_dollars':'.6'}
  f='KXNCAAMB1H-26NOV26AB';g='KXNCAAMBGAME-26NOV26AB'
  result,counts=s.select([ev],[{'event_ticker':f,'markets':[market(f,'A')]}],[{'event_ticker':g,'markets':[market(g,'A'),market(g,'B')]}],dt.datetime.fromisoformat('2026-11-26T13:30:00+00:00'),dt.date(2026,11,26))
  self.assertEqual(result,[]);self.assertEqual(counts['excluded_too_near_start'],1)
 def test_pilot_future_guard(self):
  with self.assertRaises(ValueError):c.capture(dt.date(2026,11,24),True)

if __name__=='__main__':unittest.main()
