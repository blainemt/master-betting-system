"""Exercise real GET handlers offline against a disposable empty database.

No listener, production DB, scheduler, recorder, or feed request is needed.
"""
import io
import os
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch


ROUTES = (
    '/', '/picks', '/top50', '/top50?list=alt50', '/gaps',
    '/picks?tickets=1&book=Dabble&mode=hedge&size=12', '/games',
    '/placeable', '/top50?list=alt50&sport=nfl', '/top50?list=alt50&sport=nhl', '/lab', '/unders', '/calibration', '/paper', '/bankroll', '/hc',
    '/outside', '/cappers', '/ledger', '/status',
)


class ProductSmokeTests(unittest.TestCase):
    def test_empty_product_routes_offline(self):
        with tempfile.TemporaryDirectory() as folder, ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ, {
                'SCHEDULER': '0', 'RECORDER': '0', 'MB_DATA_DIR': folder,
                'MB_DB': str(Path(folder) / 'master.db'),
                'MB_SNAPSHOT_DB': str(Path(folder) / 'snapshots.db'),
            }))
            import app
            stack.enter_context(patch.object(app, 'DB', str(Path(folder) / 'master.db')))
            stack.enter_context(patch.object(app, 'PORT', 0))
            network = stack.enter_context(patch('urllib.request.urlopen', side_effect=AssertionError('network forbidden')))
            spend = stack.enter_context(patch.object(app, 'refresh_oddsapi', side_effect=AssertionError('Odds API forbidden')))
            refresh = stack.enter_context(patch.object(app, 'fetch', side_effect=AssertionError('feed fetch forbidden')))
            stack.enter_context(patch('socket.create_connection', side_effect=OSError('offline harness')))
            # Ledger GET calls refresh even with SCHEDULER=0; suppress it here.
            stack.enter_context(patch.object(app, 'refresh', return_value=None))
            stack.enter_context(patch('ui_status.latest_rebuild', return_value=None))
            stack.enter_context(patch('ui_status.ROOT', Path(folder)))
            app.init()
            for route in ROUTES:
                with self.subTest(route=route):
                    handler = object.__new__(app.H)
                    handler.path = route
                    handler.wfile = io.BytesIO()
                    codes = []
                    handler.send_response = codes.append
                    handler.send_header = lambda *args: None
                    handler.end_headers = lambda: None
                    handler.do_GET()
                    body = handler.wfile.getvalue().decode()
                    self.assertEqual(codes, [200], body[:1000])
                    self.assertTrue(body.strip())
                    self.assertNotIn('Traceback (most recent call last)', body)
                    if route == '/placeable':
                        self.assertIn('No saved placeable snapshot', body)
                        self.assertIn('unmeasured', body)
                    if route == '/hc':
                        self.assertIn('Scanned placeable 0', body)
                        self.assertIn('No ticket was created', body)
                    if route.startswith('/top50?list=alt50&sport='):
                        self.assertIn('No frozen Alt 50', body)
                    if route == '/calibration':
                        self.assertIn('cal89 confidence audit', body)
                    if route == '/unders':
                        self.assertIn('No ', body)
            import json
            with app.db() as conn:
                conn.execute("INSERT INTO list_snapshots(tag,list_date,version,created_at,content_sha,n,rows_json,params_json) VALUES(?,?,?,?,?,?,?,?)",
                             ('list:placeable', '2026-10-28', 1, '2026-10-28T12:00:00+00:00', 'smoke', 0, '[]',
                              json.dumps({'considered': 3, 'rules': {'near_misses': [{'player': '<near miss>', 'start_utc': '2099-10-29T00:00:00+00:00', 'failure_reasons': ['Model below threshold']}]}})))
            import ui_placeable
            snapshot = ui_placeable.view(app, {'date': ['2026-10-28']})
            self.assertIn('No frozen legs passed admission', snapshot)
            self.assertIn('&lt;near miss&gt;', snapshot)
            self.assertIn('Model below threshold', snapshot)
            self.assertIn('considered 3', snapshot)
            with app.db() as conn:
                conn.execute("UPDATE list_snapshots SET rows_json=?,n=1 WHERE tag='list:placeable'",
                             (json.dumps([{'game': 'smoke-game', 'player': 'Smoke player', 'market': 'PTS', 'selection': 'over', 'line': 10, 'p_model': .88, 'ask': .89}]),))
            import ui_hc_scanner
            scan = ui_hc_scanner.view(app, {'date': ['2026-10-28']})
            self.assertIn('Scanned placeable 1', scan)
            self.assertIn('No ticket was created', scan)
            network.assert_not_called()
            spend.assert_not_called()
            refresh.assert_not_called()

    def test_shell_smoke_covers_same_routes_and_rejects_remote_origin(self):
        import subprocess
        script = Path(__file__).resolve().parents[1] / 'scripts/smoke_app.sh'
        source = script.read_text()
        for route in ROUTES:
            self.assertIn(route, source)
        result = subprocess.run(['bash', str(script), 'https://example.com'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn('local origin only', result.stderr)


if __name__ == '__main__':
    unittest.main()
