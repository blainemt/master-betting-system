import gzip
import hashlib
import json
import pathlib
import tempfile
import unittest
from source_as_of import read_as_of


class SourceGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = pathlib.Path(self.tmp.name) / 'one.json.gz'
        self.record = {'url': 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=123',
                       'known_at': '2026-12-03T09:00:00+00:00',
                       'payload': {'header': {'id': '123', 'competitions': [
                           {'date': '2026-12-02T23:00:00Z',
                            'status': {'type': {'completed': True}}}]}, 'boxscore': {}}}

    def tearDown(self):
        self.tmp.cleanup()

    def read(self, decision='2026-12-03T10:00:00Z', target='999', bad_hash=False):
        blob = gzip.compress(json.dumps(self.record).encode())
        self.path.write_bytes(blob)
        return read_as_of(self.path, '0' * 64 if bad_hash else hashlib.sha256(blob).hexdigest(), decision, target)

    def test_predecision_observation_allowed(self):
        self.assertEqual(self.read()['payload']['header']['id'], '123')

    def test_future_capture_rejected(self):
        with self.assertRaisesRegex(ValueError, 'after decision'):
            self.read('2026-12-03T08:59:59Z')

    def test_future_event_and_target_game_rejected(self):
        with self.assertRaisesRegex(ValueError, 'target game'):
            self.read(target='123')
        self.record['payload']['header']['competitions'][0]['date'] = '2026-12-03T11:00:00Z'
        with self.assertRaisesRegex(ValueError, 'does not precede'):
            self.read()

    def test_identity_hash_and_missing_final_rejected(self):
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            self.read(bad_hash=True)
        self.record['payload']['header']['id'] = '124'
        with self.assertRaisesRegex(ValueError, 'identity mismatch'):
            self.read()
        self.record['payload']['header']['id'] = '123'
        self.record['payload']['header']['competitions'][0]['status']['type']['completed'] = False
        with self.assertRaisesRegex(ValueError, 'not final'):
            self.read()

    def test_naive_time_rejected(self):
        self.record['known_at'] = '2026-12-03T09:00:00'
        with self.assertRaisesRegex(ValueError, 'timezone'):
            self.read()


if __name__ == '__main__':
    unittest.main()
