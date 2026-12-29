import copy
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from freeze_distribution import build, freeze
from models import gamelines_certified as model


class FreezeTests(unittest.TestCase):
    def setUp(self):
        self.doc = {'source_receipts': [{'source': 'fixture', 'sha256': 'b'*64,
                                       'received_at': '2026-11-28T00:00:00Z'}],
                    'events': [{'sport': 'nba', 'event_id': 'future', 'home': 'H', 'away': 'A',
                                'date': '2100-11-29', 'start_utc': '2100-11-29T20:00:00Z'}],
                    'history': {'nba': [dict(gid='old', date='2026-11-03', season=2026, home='H', away='A',
                                             home_score=100, away_score=99, pace=100, home_eff=100, away_eff=99)]}}
        self.artifact = model.ARTIFACT.read_bytes()

    def test_freeze_is_exclusive_and_preserves_bundle(self):
        with tempfile.TemporaryDirectory() as d:
            inp, out = Path(d)/'in.json', Path(d)/'out.json'
            raw = json.dumps(self.doc).encode(); inp.write_bytes(raw)
            n, _ = freeze(inp, out)
            result = json.loads(out.read_text())
            self.assertEqual(n, 1)
            self.assertEqual(result['input_bundle_utf8'].encode(), raw)
            self.assertEqual(result['forecasts'][0]['event_id'], 'future')
            self.assertFalse(result['eligible_for_oos'])
            self.assertNotIn('frozen_at', result['forecasts'][0])
            self.assertEqual(result['artifact_utf8'].encode(), self.artifact)
            with self.assertRaises(FileExistsError):
                freeze(inp, out)

    def test_rejects_same_day_history_and_target_outcome(self):
        for update in ('history', 'outcome'):
            d = copy.deepcopy(self.doc)
            if update == 'history': d['history']['nba'][0]['date'] = '2100-11-29'
            else: d['events'][0]['home_score'] = 0
            with self.assertRaises(ValueError):
                build(json.dumps(d).encode(), self.artifact, datetime.now(timezone.utc))


if __name__ == '__main__':
    unittest.main()
