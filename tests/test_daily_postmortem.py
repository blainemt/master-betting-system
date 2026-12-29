import argparse
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts import daily_postmortem as postmortem
from scripts.postmortem_boxlib import games, nba_expected


class DailyPostmortemTests(unittest.TestCase):
    def test_date_validation(self):
        self.assertEqual(postmortem.parse_date('2026-10-29'), '2026-10-29')
        for value in ('20261029', '2026-02-30', '2026-1-1'):
            with self.assertRaises(argparse.ArgumentTypeError):
                postmortem.parse_date(value)

    def test_expected_minutes_cutoff_and_target_exclusion(self):
        history = [dict(gid=gid, date=day, minutes=minutes) for gid, day, minutes in (
            ('prior', '2026-10-27T22:00', 20),
            ('target', '2026-10-28T22:00', 50),
            ('next', '2026-10-29T22:00', 40),
            ('cutoff', '2026-10-30T23:00', 80),
        )]
        with patch.object(nba_expected, 'rt', SimpleNamespace(by={'player': history}), create=True):
            self.assertEqual(nba_expected('Player', {'target'}, '2026-10-28')['emin'], 20)
            self.assertEqual(nba_expected('Player', {'target'}, '2026-10-29')['emin'], 20)
        self.assertEqual(games({}), {})

    def test_missing_optional_files_and_boxes(self):
        app=SimpleNamespace(_box={}, BOX={'player_points': {'nba': [('PTS',)]}}, box_stat=lambda *args: None)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'data').mkdir()
            with sqlite3.connect(root/'data/master.db') as conn:
                conn.executescript('''
                    CREATE TABLE events(event_id TEXT, league TEXT, start_utc TEXT, completed INT);
                    INSERT INTO events VALUES('missing', 'nba', '2026-10-29T22:00:00+00:00', 1);
                    CREATE TABLE pick_log(id INT, event_id TEXT);
                    CREATE TABLE list_snapshots(id INT, tag TEXT, version INT, list_date TEXT, rows_json TEXT);
                ''')
            with patch.object(postmortem, 'ROOT', root), patch.object(postmortem.fc, 'load', return_value=[]), patch.object(postmortem.fc, 'fit', return_value={}), patch.dict('sys.modules', {'app': app}), patch('sys.argv', ['daily_postmortem.py', '--date', '2026-10-29']), patch('builtins.print'):
                postmortem.main()
            result = json.loads((root/'data/iteration/postmortem_2026-10-29.json').read_text())
            self.assertEqual(result['groups']['less_board'], [])
            self.assertNotIn('dabble_oct28_slip', result['groups'])
            self.assertIn('slates before 2026-10-29', result['calibration'])
            self.assertFalse(any('2026-10-28' in source for source in result['sources']))


if __name__ == '__main__':
    unittest.main()
