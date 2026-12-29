import contextlib
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import edge_log
from models.iterate import grade_pending
from models.real_entries import ENTRIES, NOTE, load, report


class RealEntriesTests(unittest.TestCase):
    def test_real_slips_idempotent_grading_unknown_payout(self):
        path = Path(__file__).parent / 'fixtures/real_entries_historical.jsonl'
        entries = [json.loads(s) for s in path.read_text().splitlines()]
        self.assertEqual([len(e['legs']) for e in entries], [16, 16, 16])
        self.assertEqual(entries[1]['legs'][4]['player'], 'CJ McCollum')
        self.assertEqual(entries[1]['legs'][8]['market'], 'PROP:player_rebounds')
        self.assertEqual(entries[1]['legs'][8]['line'], 4.5)
        for e in entries:
            for leg in e['legs']:
                if leg['model_snapshot']:
                    from datetime import datetime
                    self.assertLess(datetime.fromisoformat(leg['model_snapshot']['created_at']), datetime.fromisoformat(e['placed_at']))
        with tempfile.TemporaryDirectory() as temp:
            c = sqlite3.connect(Path(temp)/'test.db'); c.row_factory = sqlite3.Row
            edge_log.init(c)
            c.execute('CREATE TABLE events(event_id TEXT, completed INTEGER, status TEXT)')
            for ident in {l['event_id'] for e in entries for l in e['legs']}:
                c.execute('INSERT INTO events VALUES(?,1,?)', (ident, 'final'))
            a = SimpleNamespace(db=lambda: c, grade=lambda r,e: 'win', box_stat=lambda e,p,s: 1,
                                _box={ident: {'boxscore': {'players': [{'statistics': [{'labels': ['MIN'], 'athletes': [
                                    {'athlete': {'displayName': l['player']}, 'stats': ['10']}
                                    for entry in entries for l in entry['legs'] if l['event_id'] == ident]}]}]}}
                                      for ident in {l['event_id'] for entry in entries for l in entry['legs']}})
            load(a, path); load(a, path)
            self.assertEqual(c.execute('SELECT count(*) FROM pick_log').fetchone()[0], 48)
            self.assertEqual(c.execute('SELECT count(*) FROM ticket_log').fetchone()[0], 3)
            with patch('models.real_entries.load', side_effect=lambda a: load(a, path)), patch.dict('os.environ', MB_DATA_DIR=temp), contextlib.redirect_stdout(io.StringIO()):
                grade_pending(a); grade_pending(a)
                result = report(a)
            self.assertTrue(all(l['result']=='win' for e in result for l in e['legs']))
            self.assertEqual(result[0]['legs'][14]['actual'], 2)
            self.assertTrue(all(e['payout'] is None and e['payout_note']==NOTE for e in result))
            self.assertTrue(all(r[0] is None for r in c.execute('SELECT payout FROM ticket_log')))
            c.close()


def test_report_team_leg_without_player(tmp_path, capsys):
    """Game legs have no player; reporting must not abort or invent an UNDER side."""
    entry = dict(tag='real:test', id='team', source='fixture', size=1, stake=5,
                 placed_at='2026-10-21T22:00:00+00:00',
                 legs=[dict(event_id='game', team='Home', market='ML', selection='home')])
    path = tmp_path / 'entries.jsonl'
    path.write_text(json.dumps(entry) + '\n')
    c = sqlite3.connect(tmp_path / 'ledger.db')
    c.row_factory = sqlite3.Row
    edge_log.init(c)
    a = SimpleNamespace(db=lambda: c)
    try:
        load(a, path)
        result = report(a, tmp_path)
        assert result[0]['status'] == 'pending'
        assert result[0]['payout'] is None
        assert result[0]['payout_note'] == NOTE
        text = capsys.readouterr().out
        assert 'Home HOME' in text
        assert 'UNDER' not in text
    finally:
        c.close()
