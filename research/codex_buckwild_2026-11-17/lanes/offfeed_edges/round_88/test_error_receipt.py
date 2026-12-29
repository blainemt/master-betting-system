"""Fully synthetic HTTPError receipt tests; no network."""
import datetime as dt
import hashlib,io,unittest,urllib.error
import quote_receipt_v2 as q

class FailingStream:
 def read(self,n): raise OSError('synthetic')
 def close(self): pass
class FakeOpener:
 def __init__(self, body): self.body=body;self.calls=0
 def open(self, req, timeout):
  self.calls+=1
  assert req.get_method()=='GET'
  raise urllib.error.HTTPError(req.full_url,403,'synthetic',{},self.body)
class TestErrorReceipts(unittest.TestCase):
 def run_case(self,stream):
  opener=FakeOpener(stream);r=q.fetch('fixture',opener)
  self.assertEqual(opener.calls,1)
  self.assertEqual(r['http_status'],403);self.assertEqual(r['error'],'HTTPError')
  self.assertLessEqual(dt.datetime.fromisoformat(r['started_utc']),dt.datetime.fromisoformat(r['received_utc']))
  self.assertGreaterEqual(r['elapsed_ns'],0)
  self.assertFalse(q.interpret('FIXTURE',r,r)['market_usable'])
  return r
 def test_utf8(self):
  r=self.run_case(io.BytesIO(b'public failure'))
  self.assertEqual(r['body_utf8'],'public failure')
  self.assertEqual(r['sha256'],hashlib.sha256(b'public failure').hexdigest())
 def test_empty(self):
  r=self.run_case(io.BytesIO(b''));self.assertEqual(r['body_utf8'],'')
  self.assertEqual(r['sha256'],hashlib.sha256(b'').hexdigest())
 def test_oversized(self):
  r=self.run_case(io.BytesIO(b'a'*2_000_001));self.assertEqual(r['body_error'],'response_too_large')
  self.assertNotIn('body_utf8',r);self.assertNotIn('sha256',r)
 def test_non_utf8(self):
  r=self.run_case(io.BytesIO(b'\xff'));self.assertEqual(r['body_error'],'non_utf8')
  self.assertEqual(r['sha256'],hashlib.sha256(b'\xff').hexdigest());self.assertNotIn('body_utf8',r)
 def test_read_failure(self):
  r=self.run_case(FailingStream());self.assertEqual(r['body_error'],'read_OSError')
  self.assertNotIn('body_utf8',r)
if __name__=='__main__':unittest.main(verbosity=2)
