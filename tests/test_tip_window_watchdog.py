import json
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import tip_window_watchdog as w


class WatchdogTests(unittest.TestCase):
    def test_wait_and_after_tip(self):
        with TemporaryDirectory() as folder:
            args = SimpleNamespace(output_dir=Path(folder), capture=Path(folder)/'capture.json', date='2026-10-28', tip=w.TIP)
            with patch.object(w, 'evidence', return_value={'confirmed_in': 0}):
                self.assertEqual(w.tick(args, w.TIP-timedelta(seconds=1))['status'], 'WAITING')
                self.assertFalse((args.output_dir/'EMPTY_AFTER_TIP.md').exists())
                self.assertEqual(w.tick(args, w.TIP)['status'], 'EMPTY_AFTER_TIP')
                self.assertIn('confirmed_in=0', (args.output_dir/'EMPTY_AFTER_TIP.md').read_text())

    def test_confirmation_rebuilds_renders_and_checks_routes(self):
        with TemporaryDirectory() as folder:
            args = SimpleNamespace(output_dir=Path(folder), capture=Path(folder)/'capture.json', date='2026-10-28', tip=w.TIP)
            rendered = args.output_dir/'TICKETS_READY.md'
            rendered.write_text('OUR model_p=0.91 Ask=0.85\n')
            report = {'paper_tickets': [{'legs': []}]}
            routes = {r: {'ok': True, 'http': '200'} for r in ('status', 'placeable', 'hc')}
            with patch.object(w, 'evidence', return_value={'confirmed_in': 1}), \
                 patch('scripts.confident_picks_rebuild.rebuild', return_value=report) as rebuild, \
                 patch('scripts.dump_confident_tickets.dump_tickets', return_value=rendered) as dump, \
                 patch.object(w, 'smoke', return_value=routes) as smoke:
                state = w.tick(args, w.TIP)
                rebuild.assert_called_once()
                self.assertTrue(rebuild.call_args.kwargs['write_placeable'])
                dump.assert_called_once_with(report, args.output_dir, now=w.TIP)
                smoke.assert_called_once_with(args.output_dir)
                self.assertEqual(state['status'], 'VERIFIED')
                self.assertIn('OUR model_p=0.91 Ask=0.85', (args.output_dir/'LIVE_TICKETS.md').read_text())
                self.assertFalse((args.output_dir/'EMPTY_AFTER_TIP.md').exists())
                self.assertFalse(json.loads((args.output_dir/'watchdog_last.json').read_text())['orders_placed'])


if __name__ == '__main__':
    unittest.main()


def test_temp_confirmed_evidence_writes_live_tickets(tmp_path, monkeypatch):
    """Real evidence/rebuild/render path; synthetic evidence never leaves TEMP."""
    import socket
    import sqlite3
    import daily_top50 as daily
    from engine import placeable, parlay_rules as rules
    from recorder.storage import connect, insert
    from tests.test_nhl_confirm_to_tickets import CANDIDATES, DAY

    master = tmp_path / 'data/master.db'
    master.parent.mkdir()
    recorder = tmp_path / 'recorder.db'
    monkeypatch.setattr(w, 'ROOT', tmp_path)
    monkeypatch.setenv('MB_DB', str(master))
    monkeypatch.setenv('MB_SNAPSHOT_DB', str(recorder))
    monkeypatch.delenv('MB_LIVE_SHADOW_LEDGER', raising=False)
    monkeypatch.setattr(socket, 'create_connection', lambda *a, **kw: (_ for _ in ()).throw(AssertionError('network forbidden')))
    monkeypatch.setattr(placeable, 'build', lambda *a, **kw: dict(placeable.select([]), model_excluded={}))
    routes = {r: {'ok': True, 'http': '200'} for r in ('status', 'placeable', 'hc')}
    monkeypatch.setattr(w, 'smoke', lambda output: routes)
    rows = [dict(r, mid=.12, starter=False, pregame_starter=False, in_lineup=False) for r in CANDIDATES]
    with sqlite3.connect(master) as conn:
        daily.ensure(conn)
        conn.execute('CREATE TABLE events(event_id,league,start_utc)')
        for eid, start in {(r['event_id'], r['start_utc']) for r in rows}:
            conn.execute('INSERT INTO events VALUES(?,?,?)', (eid, 'nhl', start))
        conn.execute('INSERT INTO list_snapshots(tag,list_date,version,created_at,content_sha,n,rows_json,params_json) VALUES(?,?,?,?,?,?,?,?)',
                     ('list:daily_top50', DAY, 1, 'fixture', 'fixture', len(rows), json.dumps(rows), '{}'))
    conn = connect(recorder)
    conn.close()
    now = datetime.fromisoformat('2026-10-28T19:07:51.413283+00:00')
    capture = tmp_path / 'capture.json'
    capture.write_text(json.dumps({'day': DAY, 'confirmed_in': 0}))
    outputs = [tmp_path / 'research/loop_runs' / f'confident_picks_wave{wave}_{DAY}' for wave in (19, 23)]
    for output in outputs:
        args = SimpleNamespace(output_dir=output, capture=capture, date=DAY, tip=w.TIP)
        assert w.tick(args, now)['status'] == 'WAITING'
        assert not (output / 'LIVE_TICKETS.md').exists()
    conn = connect(recorder)
    try:
        for row in rows:
            team = next(row[s] for s in ('home', 'away') if row['kalshi_ticker'].split('-')[2].startswith(row[s + '_abbr']))
            at = (min(datetime.fromisoformat(row[k]) for k in ('shown_at', 'start_utc')) - timedelta(seconds=1)).isoformat()
            insert(conn, 'lineup_snapshot', source='TEMP synthetic fixture', league='nhl',
                   event_id=row['event_id'], team=team, player=row['player'], starter=1,
                   status='confirmed', fetched_at=at, slot=at)
    finally:
        conn.close()
    for output in outputs:
        args = SimpleNamespace(output_dir=output, capture=capture, date=DAY, tip=w.TIP)
        state = w.tick(args, now)
        assert state['confirmed_in'] == state['database_confirmed_in'] == len(rows)
        assert state['status'] == 'VERIFIED' and state['orders_placed'] is False
        report = json.loads((output / f'confident_board_{DAY}.json').read_text())
        assert {t['n_legs'] for t in report['paper_tickets']} == {2, 3, 4}
        text = (output / 'LIVE_TICKETS.md').read_text()
        assert (output / 'TICKETS_READY.md').read_text() in text
        assert 'Status: READY' in text
        for leg in report['admitted_legs']:
            p = rules.model_probability(leg)
            ask = rules.normalize(leg)['ask']
            assert p >= .89 and 0 < ask <= .90 and p - ask <= .15
            assert p != .12 and leg['starter'] is True
        assert json.loads((output / 'watchdog_last.json').read_text()) == state
