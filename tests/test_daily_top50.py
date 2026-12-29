"""Daily Top 50: eligibility, dedupe, freezing/versioning, grading and page, offline."""
import io, json, os, tempfile, unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import app, daily_top50 as d


class Top50Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = [patch.object(app, 'DB', self.tmp.name + '/m.db'), patch.dict(os.environ, {'MB_DATA_DIR': self.tmp.name}), patch('app.fetch', side_effect=AssertionError('network'))]
        for x in self.p: x.start()
        app.init()
        self.now = datetime.now(timezone.utc)
        self.start = (self.now + timedelta(minutes=30)).isoformat()
        self.date = datetime.fromisoformat(self.start).astimezone(d.PT).date().isoformat()
        with app.db() as c:
            c.execute('INSERT INTO events(event_id,league,start_utc,home,away,state,updated_at) VALUES(?,?,?,?,?,?,?)', ('g1', 'nba', self.start, 'Home', 'Away', 'pre', self.now.isoformat()))

    def tearDown(self):
        for x in self.p: x.stop()
        self.tmp.cleanup()

    def add(self, **k):
        r = dict(event_id='g1', league='nba', player='P1', market='PROP:player_points', selection='under', line=20.5, venue='Dabble', venue_price=None,
                 model_prob=.7, fair_prob=.6, blended_prob=.65, flags='[]', ranking_source='scheduled_pregame', shown_at=(self.now - timedelta(minutes=5)).isoformat(),
                 start_utc=self.start, n_books=3, confidence='Medium', book_prices_json=json.dumps([dict(book='Bovada', price=-150, line=20.5, selection='under'), dict(book='FanDuel', price=-140, line=20.5, selection='under')]))
        r.update(k)
        with app.db() as c:
            c.execute(f"INSERT INTO pick_log({','.join(r)}) VALUES({','.join('?' * len(r))})", tuple(r.values()))

    def test_props_empty_readiness_and_versioning(self):
        import top_lists as t
        with app.db() as c, patch.object(t, 'snap_db', return_value=None):
            data = t.build(c, self.date, 'nba', 'props50', self.now)
            self.assertEqual(data['readiness']['reason_counts']['missing_candidate_pool'], 1)
            self.assertEqual(data['readiness']['scheduled_events'], 1)
            sid, version, created = d.freeze(c, data)
            self.assertTrue(created)
            self.assertEqual(d.freeze(c, data), (sid, version, False))
            self.assertIn('Readiness:', t.to_md(data, version))
            self.assertIn(data['empty_reason'], t.to_md(data, version))
            absent = t.build(c, self.date, 'nhl', 'props50', self.now)
            self.assertEqual(absent['readiness']['reason_counts']['no_events'], 1)
        self.add()
        with app.db() as c, patch.object(t, 'snap_db', return_value=None):
            data = t.build(c, self.date, 'nba', 'props50', self.now)
            self.assertEqual(data['readiness']['reason_counts']['missing_quotes'], 1)
            self.assertEqual(d.freeze(c, data)[1:], (2, True))
            with patch.object(t, 'venue_eligibility', return_value=None), patch.object(t, 'model_prob', return_value={'skip': 'model unavailable'}):
                data = t.build(c, self.date, 'nba', 'props50', self.now)
            self.assertEqual(data['readiness']['reason_counts']['model_gate'], 1)
            self.assertEqual(data['rows'], [])

    def test_rules(self):
        self.add()
        self.add(line=21.5, blended_prob=.6)                                   # alt strike of same player-market
        self.add(player=None, market='SPREAD', selection='home', line=-3.5)      # Dabble game line
        self.add(player='P2', model_prob=None)                                   # no model
        self.add(player='P3', blended_prob=.5, model_prob=.5)                    # placeholder
        self.add(player=None, market='ML', selection='home', line=None, venue='Kalshi', venue_price=.05)  # penny contract
        self.add(player='P4', flags=json.dumps(['model disagrees strongly — likely missing info']))
        self.add(player='P5', blended_prob=.8, shown_at=(datetime.fromisoformat(self.start) + timedelta(minutes=1)).isoformat())  # post-start freeze
        self.add(player='<script>', blended_prob=.62)
        with app.db() as c: data = d.build(c, self.date)
        rows = data['rows']
        self.assertEqual([r['who'] for r in rows], ['P1', '<script>'])
        self.assertEqual(rows[0]['line'], 20.5)
        self.assertEqual((rows[0]['best_book'], rows[0]['best_price']), ('FanDuel', -140))
        self.assertAlmostEqual(rows[0]['edge'], .05)
        self.assertIn('no-vig 60.0%', rows[0]['reason'])
        md = d.to_md(data, 1)
        self.assertIn('| Model % |', md)
        self.assertIn('65.0%', md)
        self.assertNotIn('70.0%', md)
        self.assertNotIn('| Hit prob |', md)
        self.assertIn('d', d.to_md(data, 1))

    def test_freeze_versions_grade_and_page(self):
        self.add()
        with app.db() as c:
            data = d.build(c, self.date)
            sid, v, created = d.freeze(c, data); self.assertEqual((v, created), (1, True))
            self.assertEqual(d.freeze(c, data)[1:], (1, False))   # unchanged content => no new version
        self.add(player='P9', blended_prob=.9)
        with app.db() as c:
            self.assertEqual(d.freeze(c, d.build(c, self.date))[1], 2)
            c.execute('UPDATE events SET completed=1,home_score=100,away_score=90 WHERE event_id=?', ('g1',))
        with patch('app.box_stat', return_value=18.0): self.assertEqual(d.grade(app), 1)   # only official v1 is graded
        with app.db() as c: s = d.scorecard(c)
        self.assertEqual((s['wins'], s['graded']), (1, 1)); self.assertAlmostEqual(s['expected'], .65)
        h = object.__new__(app.H); h.path = '/top50?list=legacy&date=' + self.date; h.wfile = io.BytesIO(); codes = []
        h.send_response = codes.append; h.send_header = lambda *a: None; h.end_headers = lambda: None
        h.do_GET(); body = h.wfile.getvalue().decode()
        self.assertEqual(codes, [200]); self.assertIn('Daily Top 50', body); self.assertIn('PAPER', body); self.assertIn('v1 is the graded list', body)


class KalshiRefreshTests(unittest.TestCase):
    def test_shared_backoff_skips_without_http(self):
        import time
        from recorder.storage import connect
        from recorder import kalshi_refresh as k
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'MB_DATA_DIR': tmp, 'MB_SNAPSHOT_DB': tmp + '/snapshots.db'}):
            c = connect()
            c.execute('INSERT INTO http_backoff VALUES(?,?)', (k.ORIGIN, time.time() + 3600))
            c.commit(); c.close()
            with patch.object(k.Client, 'get', side_effect=AssertionError('network')) as get:
                result = k.refresh()
            self.assertTrue(result['skipped'].startswith('kalshi backoff until '))
            get.assert_not_called()

    def test_refresh_header(self):
        with patch('recorder.kalshi_refresh.refresh', return_value={'skipped': 'kalshi backoff until 4:00 PM PT'}):
            self.assertIn('backoff until 4:00 PM PT', d.refresh_kalshi())
