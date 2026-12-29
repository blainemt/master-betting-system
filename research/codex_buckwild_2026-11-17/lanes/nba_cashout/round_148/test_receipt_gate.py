import base64
import copy
import hashlib
import unittest
from receipt_gate import check

BODY = b'{"book": []}'


def make_read(ticker='A', endpoint='market', start='2026-12-02T03:30:00+00:00', end='2026-12-02T03:30:01+00:00'):
    return {'ticker': ticker, 'endpoint': endpoint, 'start': start, 'end': end,
            'http_status': 200, 'body_base64': base64.b64encode(BODY).decode(),
            'sha256': hashlib.sha256(BODY).hexdigest()}


class GateTests(unittest.TestCase):
    def setUp(self):
        self.expected = [['A', 'market'], ['A', '/orderbook']]
        self.reads = [make_read(), make_read(endpoint='/orderbook')]

    def result(self):
        return check(self.expected, self.reads, 10)

    def test_valid(self):
        self.assertTrue(self.result()['pass_internal_checks'])

    def test_missing(self):
        self.reads.pop()
        self.assertFalse(self.result()['pass_internal_checks'])

    def test_duplicate_replacing_expected(self):
        self.reads[1] = copy.deepcopy(self.reads[0])
        self.assertFalse(self.result()['pass_internal_checks'])

    def test_extra_duplicate(self):
        self.reads.append(copy.deepcopy(self.reads[0]))
        self.assertFalse(self.result()['pass_internal_checks'])

    def test_corrupt_body(self):
        self.reads[0]['body_base64'] = base64.b64encode(b'bad').decode()
        self.assertFalse(self.result()['pass_internal_checks'])

    def test_invalid_base64(self):
        self.reads[0]['body_base64'] = '!!!!'
        self.assertFalse(self.result()['pass_internal_checks'])

    def test_http_error_even_with_body(self):
        self.reads[0]['http_status'] = 503
        self.assertFalse(self.result()['pass_internal_checks'])

    def test_error_even_if_200(self):
        self.reads[0]['error'] = 'partial'
        self.assertFalse(self.result()['pass_internal_checks'])

    def test_no_timezone(self):
        self.reads[0]['start'] = '2026-12-02T03:30:00'
        self.assertFalse(self.result()['pass_internal_checks'])

    def test_mixed_timezone_correct(self):
        self.reads[0]['start'] = '2026-12-01T19:30:00-08:00'
        self.assertTrue(self.result()['pass_internal_checks'])

    def test_reverse_interval(self):
        self.reads[0]['end'] = '2026-12-02T03:29:59+00:00'
        self.assertFalse(self.result()['pass_internal_checks'])

    def test_zero_interval(self):
        self.reads[0]['end'] = self.reads[0]['start']
        self.assertFalse(self.result()['pass_internal_checks'])

    def test_exact_ten_second_boundary(self):
        self.reads[1]['end'] = '2026-12-02T03:30:10+00:00'
        self.assertTrue(self.result()['pass_internal_checks'])
        self.assertEqual(self.result()['span_seconds'], 10)

    def test_beyond_ten_second_boundary(self):
        self.reads[1]['end'] = '2026-12-02T03:30:10.000001+00:00'
        self.assertFalse(self.result()['pass_internal_checks'])

    def test_empty_expected_rejected(self):
        with self.assertRaises(ValueError):
            check([], [], 10)

    def test_invalid_limit_rejected(self):
        with self.assertRaises(ValueError):
            check(self.expected, self.reads, float('nan'))

    def test_unexpected_type_rejected(self):
        self.reads[1] = 'not a receipt'
        self.assertFalse(self.result()['pass_internal_checks'])


if __name__ == '__main__':
    unittest.main()
