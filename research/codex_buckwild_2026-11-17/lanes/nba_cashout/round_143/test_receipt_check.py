#!/usr/bin/env python3
"""Eight preregistered offline examples; all payloads and tickers invented."""
import base64
from copy import deepcopy
import hashlib
import json
import unittest
from receipt_check import check_frame


def body(x):
    raw = json.dumps(x, sort_keys=True).encode()
    return base64.b64encode(raw).decode(), hashlib.sha256(raw).hexdigest()


def read(ticker, endpoint):
    suffix = '' if endpoint == 'market' else endpoint
    content = {'market': {'ticker': ticker}} if endpoint == 'market' else {'orderbook': {'yes': [], 'no': []}}
    b64, digest = body(content)
    return {'ticker': ticker, 'endpoint': endpoint,
            'url': 'https://api.elections.kalshi.com/trade-api/v2/markets/' + ticker + suffix,
            'body_base64': b64, 'sha256': digest, 'http_status': 200,
            'start': '2026-12-02T03:30:30+00:00', 'end': '2026-12-02T03:30:32+00:00'}


class ReceiptCases(unittest.TestCase):
    def setUp(self):
        self.pairs = [('FAKE-A', 'market'), ('FAKE-A', '/orderbook')]
        self.reads = [read(*p) for p in self.pairs]
        self.skew = 2

    def check(self):
        return check_frame(self.pairs, self.reads, self.skew,
                           '2026-12-02T03:30:02+00:00', '2026-12-02T03:30:00+00:00')

    def rejects(self, reason):
        result = self.check()
        self.assertFalse(result['valid'])
        self.assertIn(reason, result['reasons'])

    def test_valid_with_late_frame(self):
        result = self.check()
        self.assertTrue(result['valid'], result)
        self.assertEqual((result['run_offset_s'], result['frame_start_offset_s'], result['span_s']), (2, 30, 2))

    def test_corrupt_digest(self):
        self.reads[0]['sha256'] = '0' * 64
        self.rejects('hash_mismatch')

    def test_duplicate_substitutes_missing_endpoint(self):
        self.reads[1] = deepcopy(self.reads[0])
        self.rejects('pair_mismatch')

    def test_url_ticker_substitution(self):
        self.reads[0]['url'] = self.reads[0]['url'].replace('FAKE-A', 'FAKE-B')
        self.rejects('url_mismatch')

    def test_body_ticker_substitution(self):
        self.reads[0]['body_base64'], self.reads[0]['sha256'] = body({'market': {'ticker': 'FAKE-B'}})
        self.rejects('body_ticker_mismatch')

    def test_http_error(self):
        self.reads[0]['http_status'] = 503
        self.rejects('http_error')

    def test_reversed_time(self):
        self.reads[0]['start'], self.reads[0]['end'] = self.reads[0]['end'], self.reads[0]['start']
        self.rejects('reversed_time')

    def test_incorrect_skew(self):
        self.skew = 1
        self.rejects('skew_mismatch')


if __name__ == '__main__':
    unittest.main(verbosity=2)
