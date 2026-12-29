import json
import unittest
import urllib.error
from unittest.mock import patch
import quote_receipt as q

TICKER = 'KXNHLGAME-EXAMPLE'
def response(x): return {'body_utf8': json.dumps(x)}
def market(status='active', ticker=TICKER):
    return response({'market': {'ticker': ticker, 'event_ticker': 'GAME', 'status': status}})
def book(yes=None, no=None):
    return response({'orderbook_fp': {'yes_dollars': yes if yes is not None else [['0.41','4']],
                                      'no_dollars': no if no is not None else [['0.53','3']]}})
class Response:
    status=200
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def read(self, size): return b'{"orderbook_fp":{"yes_dollars":[],"no_dollars":[]}}'
class Opener:
    def open(self, request, timeout):
        assert request.method == 'GET'
        assert request.full_url.startswith(q.BASE)
        assert timeout == 15
        return Response()
class Tests(unittest.TestCase):
    def test_both_sides(self):
        r=q.interpret(TICKER, market(), book())
        self.assertEqual(r['yes_ask'], {'ask_dollars':'0.47','size_contracts':'3'})
        self.assertEqual(r['no_ask'], {'ask_dollars':'0.59','size_contracts':'4'})
        self.assertTrue(r['market_usable'])
    def test_sort_and_fractional_depth(self):
        self.assertEqual(q.best_ask([['0.5000','1.25'],['0.2500','99'],['0.8000','0.20']]),
                         {'ask_dollars':'0.2000','size_contracts':'0.20'})
    def test_empty_side(self):
        r=q.interpret(TICKER,market(),book(no=[]))
        self.assertIsNone(r['yes_ask']); self.assertIn('no_yes_ask_depth',r['errors'])
    def test_invalid_levels(self):
        for bad in [[['0.5','0']],[['nan','1']],[['0.5','-1']],[['1','1']],[['0.4']], [['0.4','1'],['0.4','2']], [[True,'1']]]:
            with self.subTest(bad=bad), self.assertRaises(ValueError): q.best_ask(bad)
    def test_failure_is_not_zero(self):
        r=q.interpret(TICKER, {'error':'timeout'}, book())
        self.assertIsNone(r['yes_ask']); self.assertEqual(r['errors'],['endpoint_failure'])
    def test_closed_and_wrong_ticker(self):
        self.assertFalse(q.interpret(TICKER,market('closed'),book())['market_usable'])
        self.assertIn('malformed_or_mismatched_response',q.interpret(TICKER,market(ticker='OTHER'),book())['errors'])
    def test_http_error_is_recorded(self):
        class Failure:
            def open(self, *a, **kw): raise urllib.error.HTTPError('https://example.test', 429, 'x', {}, None)
        r=q.fetch(TICKER,Failure())
        self.assertEqual((r['error'],r['http_status']),('HTTPError',429))
        self.assertGreaterEqual(r['elapsed_ns'],0)
    def test_receipt_timestamp_and_hash(self):
        r=q.fetch(TICKER,Opener())
        self.assertEqual(r['http_status'],200); self.assertEqual(len(r['sha256']),64)
        self.assertLessEqual(r['started_utc'],r['received_utc']); self.assertGreaterEqual(r['elapsed_ns'],0)
    def test_invalid_path_cannot_make_request(self):
        for t,n in [('../secret','a.json'), (TICKER,'../a.json'), (TICKER,'bad/name.json')]:
            with self.subTest(t=t,n=n), self.assertRaises(ValueError): q.capture(t,n,Opener())
    def test_exclusive_creation(self):
        with patch('pathlib.Path.open',side_effect=FileExistsError) as mock:
            with self.assertRaises(FileExistsError): q.capture(TICKER,'existing.json',Opener())
            self.assertEqual(mock.call_args.args[0], 'x')
    def test_malformed_response(self):
        self.assertIn('malformed_or_mismatched_response',q.interpret(TICKER,market(),response({'x':1}))['errors'])
if __name__ == '__main__': unittest.main(verbosity=2)
