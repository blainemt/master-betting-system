"""Status stays offline and available with absent or locked databases."""
import fcntl
import io
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import ui_status


class StatusPageTests(unittest.TestCase):
    def render(self):
        h = object.__new__(app.H)
        h.path = '/status'
        h.wfile = io.BytesIO()
        codes = []
        h.send_response = codes.append
        h.send_header = lambda *args: None
        h.end_headers = lambda: None
        h.do_GET()
        self.assertEqual(codes, [200])
        return h.wfile.getvalue().decode()

    def test_missing_and_locked_databases_are_safe_and_offline(self):
        with tempfile.TemporaryDirectory() as d, patch.object(app, 'DB', d+'/master.db'), patch.dict(os.environ, {'MB_DATA_DIR': d}), patch('app.fetch', side_effect=AssertionError('network forbidden')), patch('app.refresh_oddsapi', side_effect=AssertionError('spend forbidden')):
            body = self.render()
            self.assertIn('Health / Status', body)
            self.assertIn('Unavailable', body)
            self.assertFalse(Path(d, 'master.db').exists())
            c = sqlite3.connect(d+'/master.db')
            try:
                c.execute('CREATE TABLE meta(k TEXT, v TEXT)')
                c.commit()
                c.execute('BEGIN EXCLUSIVE')
                self.assertIn('database locked', self.render())
            finally:
                c.close()

    def test_cached_quota_registry_pending_and_escaping(self):
        with tempfile.TemporaryDirectory() as d, patch.object(app, 'DB', d+'/master.db'), patch.dict(os.environ, {'MB_DATA_DIR': d}):
            root = Path(d)
            (root/'iteration').mkdir()
            (root/'iteration/registry.json').write_text(json.dumps({'current': '<v7>'}))
            with sqlite3.connect(root/'master.db') as c:
                c.executescript('CREATE TABLE meta(k TEXT,v TEXT); CREATE TABLE pick_log(league TEXT,start_utc TEXT,result TEXT);')
                c.execute('INSERT INTO meta VALUES(?,?)', ('oddsapi_quota', json.dumps({'remaining': '1234', 'at': 'cached'})))
                c.executemany('INSERT INTO pick_log VALUES(?,?,?)', [('mlb', '2026-10-29T01:00:00Z', None), ('nba', '2026-10-28', 'win')])
            body = self.render()
            for text in ('1234', 'cached', '&lt;v7&gt;', 'mlb', '2026-10-29', 'No automatic voiding'):
                self.assertIn(text, body)
            self.assertNotIn('<v7>', body)
            self.assertNotIn('&quot;league&quot;: &quot;nba&quot;', body)

    def test_lifetime_lock_probe(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'loop.lock'
            self.assertIn('unknown', ui_status.lock_state(p))
            with p.open('w') as h:
                self.assertIn('stopped', ui_status.lock_state(p))
                fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.assertIn('running', ui_status.lock_state(p))

    def test_more_nav_link(self):
        self.assertIn('href=/status>Health / Status', Path(app.__file__).read_text())
