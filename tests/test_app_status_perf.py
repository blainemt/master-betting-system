"""GET latency regressions: contention, VM budgets, and cached readiness."""
import io
import json
import os
from pathlib import Path
import sqlite3
import time
from unittest.mock import patch

import pytest
import app
import ui_home
import ui_status
from ui_read_data import read_db, saved_json


def test_read_handle_closes_and_interrupts_expensive_work(tmp_path):
    db = tmp_path / 'read.db'
    sqlite3.connect(db).close()
    started = time.monotonic()
    with read_db(db, budget=.01) as conn:
        with pytest.raises(sqlite3.OperationalError, match='interrupted'):
            conn.execute('''WITH RECURSIVE n(x) AS
                (VALUES(0) UNION ALL SELECT x+1 FROM n WHERE x<100000000)
                SELECT sum(x) FROM n''').fetchone()
    assert time.monotonic() - started < .5
    with pytest.raises(sqlite3.ProgrammingError, match='closed'):
        conn.execute('SELECT 1')


def test_json_cached_and_atomic_replacement_invalidates(tmp_path):
    path = tmp_path / 'ready.json'
    path.write_text('{"count":0}')
    with patch.object(Path, 'read_text', autospec=True, wraps=Path.read_text) as read:
        read.side_effect = lambda p: p.open().read()
        assert saved_json(path) == {'count': 0}
        assert saved_json(path) == {'count': 0}
        assert read.call_count == 1
        replacement = tmp_path / 'new.json'
        with replacement.open('w') as handle:
            handle.write('{"count":1}')
        replacement.replace(path)
        assert saved_json(path) == {'count': 1}
        assert read.call_count == 2


def test_get_routes_under_exclusive_writer_lock(tmp_path):
    with patch.object(app, 'DB', str(tmp_path / 'master.db')), patch.dict(os.environ, {'MB_DATA_DIR': str(tmp_path)}), patch.object(ui_status, 'ROOT', tmp_path), patch('app.fetch', side_effect=AssertionError('no network')):
        app.init()
        ui_home._cache.clear()
        writer = sqlite3.connect(app.DB)
        try:
            writer.execute('BEGIN EXCLUSIVE')
            for route in ('/', '/status', '/placeable'):
                handler = object.__new__(app.H)
                handler.path = route
                handler.wfile = io.BytesIO()
                codes = []
                handler.send_response = codes.append
                handler.send_header = lambda *args: None
                handler.end_headers = lambda: None
                started = time.monotonic()
                handler.do_GET()
                assert time.monotonic() - started < 2, route
                assert codes == [200], handler.wfile.getvalue().decode()
                assert 'Model % is our model probability' in handler.wfile.getvalue().decode()
        finally:
            writer.close()
            ui_home._cache.clear()


def test_canonical_readiness_skips_hc_rebuild(tmp_path):
    db = tmp_path / 'master.db'
    sqlite3.connect(db).execute('CREATE TABLE list_snapshots(tag,list_date,version,created_at)').connection.close()
    root = tmp_path / 'research/cal89'
    root.mkdir(parents=True)
    (root / 'confident_board_2026-10-28.json').write_text(json.dumps(dict(
        date='2026-10-28', generated_at='2026-10-28T21:00:00+00:00',
        paper=True, offline=True, placeable={'rows': []}, paper_tickets=[])))
    with patch.object(ui_status, 'ROOT', tmp_path), patch('hc_scanner.load_frozen', side_effect=AssertionError('redundant HC load')), patch('hc_scanner.scan', side_effect=AssertionError('redundant HC scan')):
        assert 'TONIGHT EMPTY' in ui_status.confident_picks_card(type('App', (), {'DB': db}), '2026-10-28')
