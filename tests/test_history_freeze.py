import json
import sqlite3
import unittest
from unittest.mock import patch

import daily_top50 as d
from models import history_metadata as h


class HistoryFreezeTests(unittest.TestCase):
    def test_every_board_freezes_history_and_versions_metadata(self):
        for kind in ('alt50', 'all100', 'props50', 'unders', 'top50'):
            with self.subTest(kind=kind):
                c = sqlite3.connect(':memory:')
                row = dict(event_id='e', league='nba', player='Test',
                           start_utc='2026-10-29T02:00:00+00:00', hit_prob=.9)
                data = dict(tag='list:' + kind, kind=kind, date='2026-10-28',
                            generated_at='2026-10-28T18:00:00+00:00', rows=[row],
                            rules={}, excluded={}, considered=1)
                observed = h.from_rows([dict(gid='g', date='2026-10-20')], '2026-10-29', 'fixture')
                with patch.object(h, 'for_leg', return_value=observed):
                    first = d.freeze(c, data)
                saved = json.loads(c.execute('SELECT rows_json FROM list_snapshots').fetchone()[0])[0]
                self.assertTrue(set(h.FIELDS) <= saved.keys())
                self.assertEqual(saved['history_n'], 1)
                self.assertIsNone(saved['rookie'])
                self.assertEqual(d.freeze(c, data), (*first[:2], False))
                data['rows'][0]['history_n'] = 2
                self.assertEqual(d.freeze(c, data)[1], 2)
                c.close()

    def test_captured_metadata_survives_rebuild(self):
        captured = h.from_rows([], '2026-10-29', 'captured')
        captured['rookie'] = False
        with patch.object(h, 'for_leg', side_effect=AssertionError('must preserve capture')):
            self.assertEqual(h.snapshot({'entry_snapshot_json': json.dumps(captured)}), captured)

    def test_no_history_does_not_mean_rookie(self):
        result = h.from_rows([], '2026-10-29', 'fixture')
        self.assertIsNone(result['history_n'])
        self.assertIsNone(result['rookie'])
        self.assertEqual(result['history_status'], 'unknown')


class RetainedMarkdownTests(unittest.TestCase):
    def test_repair_prefers_nonempty_and_preserves_sport_namespace(self):
        import tempfile
        from pathlib import Path
        import alt50
        from scripts.rebuild_freezes import repair_alt_markdown
        old = dict(n=1, rows=[{'who': 'retained'}], version=2,
                   params={}, created_at='2026-10-28T12:00:00+00:00')
        empty = dict(n=0, rows=[], version=3, params={}, created_at='later')
        def snaps(c, date, tag):
            return [empty, old] if tag == 'list:alt50:all' else [empty]
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(d, 'ROOT', Path(folder)), patch.object(d, 'ensure'), patch.object(d, 'snapshots', side_effect=snaps), patch.object(alt50, 'to_md', side_effect=lambda data, version: json.dumps(dict(data, version=version))):
                repair_alt_markdown(None, '2026-10-28')
            all_board = json.loads((Path(folder) / 'data/lists/alt50_all_2026-10-28.md').read_text())
            nba_board = json.loads((Path(folder) / 'data/lists/alt50_nba_2026-10-28.md').read_text())
            self.assertEqual(all_board['rows'], old['rows'])
            self.assertEqual(all_board['version'], 2)
            self.assertIn('not reverified', all_board['rules']['readiness'])
            self.assertEqual(nba_board['rows'], [])


if __name__ == '__main__':
    unittest.main()
