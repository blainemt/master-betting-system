"""Evidence routes must remain offline and useful on a fresh database."""
import io
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import app


class EvidencePagesTests(unittest.TestCase):
    def test_routes_empty_and_no_network(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(app, 'DB', directory+'/master.db'), patch.dict(os.environ, {'MB_DATA_DIR': directory, 'SCHEDULER': '0'}), patch('app.fetch', side_effect=AssertionError('network forbidden')), patch('app.refresh_oddsapi', side_effect=AssertionError('spend forbidden')):
            app.init()
            for path, text in [('/calibration', '89% buckets'), ('/paper', 'No paper entries yet'), ('/unders', 'No graded pregame unders')]:
                h = object.__new__(app.H)
                h.path = path
                h.wfile = io.BytesIO()
                codes = []
                h.send_response = codes.append
                h.send_header = lambda *args: None
                h.end_headers = lambda: None
                h.do_GET()
                self.assertEqual(codes, [200], path)
                body = h.wfile.getvalue().decode()
                self.assertIn(text, body)
                for link in ('/calibration', '/paper', '/unders'):
                    self.assertIn('href='+link, body)

    def test_scheduler_log_retries_busy_without_hiding_other_errors(self):
        with patch.object(app, 'db', side_effect=[sqlite3.OperationalError('database is locked')]*3), patch('app.time.sleep'), patch('sys.stderr', io.StringIO()):
            app.slog('test', 'detail')
            self.assertEqual(app.db.call_count, 3)
        with patch.object(app, 'db', side_effect=sqlite3.OperationalError('no such table')):
            with self.assertRaises(sqlite3.OperationalError):
                app.slog('test', 'detail')

    def test_empty_curve(self):
        self.assertIn('<svg', app.calib_svg([]))

    def test_fractional_american_prices_do_not_truncate_to_zero(self):
        # Kalshi cached prices can convert to American odds with abs(price)<1.
        a, b = app.novig(-.3597122302158273, -.3597122302158273)
        self.assertAlmostEqual(a, .5)
        self.assertAlmostEqual(b, .5)
        self.assertGreater(app.implied(-.3597122302158273), 0)
