"""Isolated cache/backoff/fee-unit checks. No network or production DB access."""
import tempfile,os,sys,unittest,urllib.error,hashlib,json
from unittest.mock import patch
with tempfile.TemporaryDirectory() as tmp:
 os.environ['MB_DATA_DIR']=tmp
 import collect as c
 class Response:
  status=200
  def __enter__(self):return self
  def __exit__(self,*args):pass
  def read(self):return b'{"markets":[]}'
 class Checks(unittest.TestCase):
  def test_cache_and_receipt(self):
   with patch.object(c.urllib.request,'urlopen',return_value=Response()) as call,patch.object(c.time,'sleep'):
    self.assertEqual(c.get('https://example.invalid/cache','kalshi'),{'markets':[]})
    self.assertEqual(c.get('https://example.invalid/cache','kalshi'),{'markets':[]});self.assertEqual(call.call_count,1)
   obj=json.loads((c.RAW/(hashlib.sha256(b'https://example.invalid/cache').hexdigest()+'.json')).read_text())
   self.assertEqual(obj['sha256'],hashlib.sha256(bytes.fromhex(obj['body_hex'])).hexdigest())
  def test_backoff_and_persistent_cap(self):
   error=urllib.error.HTTPError('https://example.invalid/retry',429,'rate limited',{},None)
   with patch.object(c.urllib.request,'urlopen',side_effect=[error,Response()]) as call,patch.object(c.time,'sleep') as sleep:
    self.assertEqual(c.get('https://example.invalid/retry','polymarket'),{'markets':[]});self.assertEqual(call.call_count,2)
    self.assertIn(unittest.mock.call(2),sleep.call_args_list)
   c.CAPS['polymarket']=2
   with self.assertRaisesRegex(RuntimeError,'request cap'):c.get('https://example.invalid/new','polymarket')
   self.assertEqual(c.DB.execute("select count(*) from requests where venue='polymarket'").fetchone()[0],2)
 unittest.main(argv=[sys.argv[0]])
