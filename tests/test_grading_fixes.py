"""Oct 21 8 AM grading-run fixes: post-start exclusion, robots 4xx, HTTP backoff, NHL SOG label, DNP rows."""
import io
import os
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from urllib.error import HTTPError
import app
import feeds
from models.iterate import run_iteration
from recorder.http import Client
from recorder.storage import connect, insert
from tests.test_app_picks import AppPicksTests


class BoxStatTests(unittest.TestCase):
    def tearDown(self): app._box.pop('ev', None)

    def test_nhl_sog_uses_S_label_and_dnp_rows_skip(self):
        app._box['ev'] = {'boxscore': {'players': [{'statistics': [{'labels': ['G', 'A', '+/-', 'S'], 'athletes': [
            {'athlete': {'displayName': 'Shooter'}, 'stats': ['1', '0', '1', '4']},
            {'athlete': {'displayName': 'Scratch'}, 'stats': []}]}]}]}}
        e = dict(event_id='ev', league='nhl')
        self.assertEqual(app.box_stat(e, 'Shooter', 'player_shots_on_goal'), 4.0)
        self.assertIsNone(app.box_stat(e, 'Scratch', 'player_shots_on_goal'))  # DNP: unresolved, not 0, no IndexError
        self.assertEqual(app.box_stat(e, 'Shooter', 'player_points'), 1.0)


class RobotsBackoffTests(unittest.TestCase):
    def client(self, robots_code=None, api_code=None):
        c = connect(':memory:'); opened = []
        def opener(req, timeout):
            opened.append(req.full_url)
            code = robots_code if req.full_url.endswith('/robots.txt') else api_code
            if code: raise HTTPError(req.full_url, code, 'x', {}, None)
            return io.BytesIO(b'{}')
        return c, opened, Client(opener=opener, sleep=lambda _: None, backoff=c)

    def blocked_until(self, c, origin='https://example.test'):
        r = c.execute('SELECT blocked_until FROM http_backoff WHERE origin=?', (origin,)).fetchone()
        return r[0] if r else None

    def test_robots_403_and_404_mean_allow(self):
        for code in (403, 404):
            c, opened, client = self.client(robots_code=code)
            self.assertEqual(client.get('https://example.test/api'), b'{}')
            self.assertIsNone(self.blocked_until(c)); c.close()

    def test_robots_429_blocks_five_minutes(self):
        c, opened, client = self.client(robots_code=429)
        with self.assertRaises(HTTPError): client.get('https://example.test/api')
        self.assertAlmostEqual(self.blocked_until(c), time.time()+300, delta=5)
        self.assertEqual(opened, ['https://example.test/robots.txt']); c.close()

    def test_api_403_blocks_six_hours_without_retry(self):
        c, opened, client = self.client(api_code=403)
        with self.assertRaises(HTTPError): client.get('https://example.test/api')
        self.assertAlmostEqual(self.blocked_until(c), time.time()+21600, delta=5)
        self.assertEqual(len(opened), 2); c.close()

    def test_api_429_blocks_five_minutes(self):
        c, opened, client = self.client(api_code=429)
        with self.assertRaises(HTTPError): client.get('https://example.test/api')
        self.assertAlmostEqual(self.blocked_until(c), time.time()+300, delta=5); c.close()

    def test_carry_forward_403_six_hours_429_five_minutes(self):
        import recorder.run as run
        source, host = next(iter(feeds.HOSTS.items()))
        now = datetime.now(timezone.utc)
        cases = [('HTTP Error 403: Forbidden', 300, 21600), ('HTTP Error 403: Forbidden', 400, None),
                 ('HTTP Error 429: Too Many', 2, 300), ('HTTP Error 429: Too Many', 6, None)]
        for error, ago, window in cases:
            c = connect(':memory:'); at = now-timedelta(minutes=ago)
            insert(c, 'snapshot_run', source=source, league='nba', event_id='1', slot='T-2h', started_at=at.isoformat(),
                   finished_at=at.isoformat(), status='error', error=error, rows_added=0)
            with patch('recorder.run.Sources', side_effect=RuntimeError('stop')):
                with self.assertRaises(RuntimeError): run.capture(c, now, client=object())
            r = c.execute('SELECT blocked_until FROM http_backoff WHERE origin=?', ('https://'+host,)).fetchone()
            if window: self.assertAlmostEqual(r[0], at.timestamp()+window, delta=1, msg=(error, ago))
            else: self.assertIsNone(r, (error, ago))
            c.close()

    def test_carry_forward_preserves_retry_after_deadline(self):
        import recorder.run as run
        source, host = next(iter(feeds.HOSTS.items()))
        now = datetime.now(timezone.utc)
        at = now-timedelta(seconds=10)
        for remaining in (-1, 20, 890):
            c = connect(':memory:')
            origin = 'https://'+host
            until = now.timestamp()+remaining
            c.execute('INSERT INTO http_backoff VALUES(?,?)', (origin, until))
            insert(c, 'snapshot_run', source=source, league='nba', event_id='1', slot='T-2h',
                   started_at=at.isoformat(), finished_at=at.isoformat(), status='error',
                   error='HTTP Error 429: Too Many', rows_added=0)
            with patch('recorder.run.Sources', side_effect=RuntimeError('stop')):
                with self.assertRaises(RuntimeError):
                    run.capture(c, now, client=object())
            self.assertEqual(self.blocked_until(c, origin), until)
            c.close()


class IterationPostStartTests(unittest.TestCase):
    setUp = AppPicksTests.setUp
    tearDown = AppPicksTests.tearDown
    fixture = AppPicksTests.fixture

    def seed(self, after_start):
        self.fixture()
        with app.db() as c:
            start = datetime.fromisoformat(c.execute("SELECT start_utc FROM events WHERE event_id='g'").fetchone()[0])
            first = start+timedelta(minutes=1) if after_start else datetime(2026, 1, 1, tzinfo=timezone.utc)
            for i in range(800):
                c.execute("INSERT INTO pick_log(shown_at,leg_key,league,event_id,player,market,fair_prob,model_prob,blended_prob,rel_edge,result,flags) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                          ((first+timedelta(minutes=i)).isoformat(), str(i), 'nba', 'g', 'P'+str(i), 'PROP:player_points', .5, .64, .55, .2, 'win', '[]'))

    def run_it(self):
        with tempfile.TemporaryDirectory() as d, patch('app.grade_forecasts'), patch.dict(os.environ, {'MB_ITERATION_DIR': d}):
            return run_iteration(app, d)

    def test_post_start_rows_excluded_from_iteration(self):
        self.seed(after_start=True)
        self.assertEqual(self.run_it()['status'], 'insufficient data, kept v1')

    def test_pregame_rows_still_used(self):
        self.seed(after_start=False)
        # All 800 rows share one event: the whole game belongs to eval, never split.
        result = self.run_it()
        self.assertEqual(result['eval_n'], 800)
        self.assertEqual(result['status'], 'no out-of-sample improvement, kept v1')


if __name__ == '__main__':
    unittest.main()
