import datetime as dt
import json
import os
import tempfile
import unittest
from pathlib import Path
from coach_source import read_snapshot, latest_observations

UTC = dt.timezone.utc
class GuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.path = self.root / '2026-12-01' / '1.json'
        self.path.parent.mkdir()
        self.payload = {'timestamp': '2026-12-01T00:00:00Z',
                        'team': {'id': '1', 'abbreviation': 'ATL'},
                        'coach': [{'id': '4', 'firstName': 'A', 'lastName': 'B', 'experience': 12}]}
        self.write('2026-12-01T01:00:00+00:00')
    def tearDown(self): self.temp.cleanup()
    def write(self, mtime):
        self.path.write_text(json.dumps(self.payload))
        t = dt.datetime.fromisoformat(mtime).timestamp()
        os.utime(self.path, (t,t))
    def test_no_retroactive_observation(self):
        self.assertIsNone(read_snapshot(self.path, '2026-12-01T00:59:59Z'))
        self.assertEqual(read_snapshot(self.path, '2026-12-01T01:00:00Z')['coach_id'], '4')
    def test_future_payload_is_rejected_even_with_older_mtime(self):
        self.payload['timestamp'] = '2026-12-02T00:00:00Z'; self.write('2026-12-01T01:00:00+00:00')
        self.assertIsNone(read_snapshot(self.path, '2026-12-01T02:00:00Z'))
    def test_no_inferred_team_tenure(self):
        self.assertIsNone(read_snapshot(self.path, '2026-12-02T00:00:00Z')['team_tenure'])
    def test_ambiguous_coach_fails_closed(self):
        self.payload['coach'].append({'id': '9', 'firstName': 'C', 'lastName': 'D'})
        self.write('2026-12-01T01:00:00+00:00')
        self.assertEqual(latest_observations(self.root, '2026-12-02T00:00:00Z'), {})
    def test_timezone_is_required(self):
        with self.assertRaises(ValueError): read_snapshot(self.path, '2026-12-01T01:00:00')

if __name__ == '__main__': unittest.main()
