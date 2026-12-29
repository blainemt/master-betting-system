"""Offline dashboard behavior over frozen records."""
import io
import os
import tempfile
import unittest
from datetime import datetime,timedelta,timezone
from unittest.mock import patch
import app
import ui_home

class HomeTests(unittest.TestCase):
    def request(self):
        h=object.__new__(app.H);h.path='/';h.wfile=io.BytesIO();codes=[]
        h.send_response=codes.append;h.send_header=lambda *a:None;h.end_headers=lambda:None
        h.do_GET()
        self.assertEqual(codes,[200])
        return h.wfile.getvalue().decode()

    def test_empty_and_saved_records_without_candidate_work(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(app,'DB',directory+'/master.db'), patch.dict(os.environ,{'MB_DATA_DIR':directory}), patch('app_picks.candidates',side_effect=AssertionError('candidate pipeline forbidden')), patch('app.fetch',side_effect=AssertionError('network forbidden')):
            app.init();ui_home._cache.clear()
            empty=self.request()
            self.assertIn('No pregame picks saved yet',empty)
            for route, label in [('/hc', 'High-confidence paper scan'), ('/bankroll', 'PAPER Bankroll'),
                                 ('/top50?list=alt50', 'Alt50'), ('/status', 'Status')]:
                self.assertIn('href="'+route+'"', empty)
                self.assertIn(label, empty)
            now=datetime.now(timezone.utc)
            # Keep start today/tomorrow Pacific even around midnight.
            start=(now+timedelta(minutes=1)).isoformat()
            with app.db() as c:
                c.execute('INSERT INTO events(event_id,league,start_utc,home,away,state,updated_at) VALUES(?,?,?,?,?,?,?)',('ui','nba',start,'Home','Away','pre',now.isoformat()))
                c.execute('INSERT INTO pick_log(event_id,league,player,market,selection,line,venue,blended_prob,model_prob,fair_prob,rel_edge,ranking_source,shown_at,start_utc) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',('ui','nba','<script>','PROP:player_points','over',20.5,'Bovada',.65,.7,.55,.1,'scheduled_pregame',now.isoformat(),start))
                c.execute('INSERT INTO news_log(league,team,player,status,detail,first_seen) VALUES(?,?,?,?,?,?)',('nba','Home','<script>','Questionable','Update',now.isoformat()))
            ui_home._cache.clear()  # Stored updates become visible after the 60-second TTL.
            body=self.request()
            self.assertIn('&lt;script&gt;',body);self.assertNotIn('<script>',body)
            self.assertIn('Model %',body);self.assertIn('70.0%',body)
            self.assertNotIn('65.0%',body);self.assertIn('Questionable',body)
            self.assertIn('Most likely to hit',body);self.assertIn('What changed since last update',body)

    def test_read_only_empty_schema(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as directory,patch.object(app,'DB',directory+'/empty.db'),patch.dict(os.environ,{'MB_DATA_DIR':directory}),patch.object(app,'page',side_effect=lambda title,body,*a:body):
            sqlite3.connect(app.DB).close()
            self.assertIn('Tonight’s slate',ui_home.render(app))
            with sqlite3.connect(app.DB) as c:
                self.assertEqual(c.execute('SELECT count(*) FROM sqlite_master').fetchone()[0],0)

    def test_boards_empty_and_populated(self):
        import sqlite3
        import daily_top50
        from types import SimpleNamespace
        now = datetime.now(timezone.utc)
        date = now.astimezone(ui_home.PT).date().isoformat()
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {'MB_DATA_DIR': directory, 'MB_SNAPSHOT_DB': directory+'/snapshots.db'}):
            a = SimpleNamespace(DB=directory+'/master.db')
            with sqlite3.connect(a.DB) as c:
                c.executescript(daily_top50.SCHEMA)
            empty = ui_home.boards_card(a, date, now)
            self.assertIn('0 · not frozen today', empty)
            self.assertIn('No unders frozen today', empty)
            self.assertIn('Freeze attention needed', empty)
            self.assertIn('python3 -m recorder.kalshi_refresh', empty)
            self.assertIn('href="/status"', empty)
            with sqlite3.connect(directory+'/snapshots.db') as c:
                c.execute('CREATE TABLE kalshi_ladder_snapshot(fetched_at TEXT)')
                c.execute('INSERT INTO kalshi_ladder_snapshot VALUES(?)', (now.isoformat(),))
                c.execute('CREATE TABLE http_backoff(origin TEXT, blocked_until REAL)')
            with sqlite3.connect(a.DB) as c:
                for tag, n in [('list:alt50:all', 50), ('list:top100_all:nba', 100), ('list:top100_all:nhl', 80), ('list:unders', 3)]:
                    for v in (1, 2):
                        c.execute('INSERT INTO list_snapshots(tag,list_date,version,created_at,content_sha,n,rows_json,params_json) VALUES(?,?,?,?,?,?,?,?)', (tag,date,v,now.isoformat(),'fixture',n if v == 2 else 1,'[]','{}'))
            full = ui_home.boards_card(a, date, now)
            for value in ('50 · v2', '100 · v2', '80 · v2', '3 · v2', 'PAPER', 'Ladders 0s old', '/top50?list=alt50', '/unders'):
                self.assertIn(value, full)
            self.assertNotIn('Freeze attention needed', full)
            with sqlite3.connect(a.DB) as c:
                c.execute('UPDATE list_snapshots SET n=0,params_json=? WHERE tag=?', ('{"rules":{"empty_reason":"No eligible <unders>"}}', 'list:unders'))
            with sqlite3.connect(directory+'/snapshots.db') as c:
                c.execute('INSERT INTO http_backoff VALUES(?,?)', ('https://api.elections.kalshi.com', now.timestamp()+60))
            blocked = ui_home.boards_card(a, date, now)
            self.assertIn('Backoff active', blocked)
            self.assertIn('No eligible &lt;unders&gt;', blocked)
            self.assertIn('Kalshi HTTP backoff until', blocked)
            self.assertIn('Next action (manual)', blocked)
            self.assertIn('Wait for backoff to expire', blocked)


class FreezeGuidanceTests(unittest.TestCase):
    def test_exclusions_backoff_and_isolated_paths(self):
        import ui_top50
        from types import SimpleNamespace
        status = {'reason': 'Kalshi HTTP backoff until later', 'backoff_active': True,
                  'next_action': 'refresh && rebuild'}
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {'MB_DATA_DIR': directory}), patch('scripts.freeze_status.report', return_value=status) as report:
            body = ui_top50.freeze_guidance(SimpleNamespace(DB=directory+'/master.db'), '2026-10-28',
                {'params': {'excluded': {'No Dabble <quote>': 4}}})
            self.assertIn('No Dabble &lt;quote&gt;: 4', body)
            self.assertIn('Wait for backoff to expire', body)
            self.assertIn('refresh &amp;&amp; rebuild', body)
            self.assertEqual(report.call_args.kwargs['master_path'], directory+'/master.db')

    def test_desktop_and_more_links_keep_evidence(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(app, 'DB', directory+'/master.db'), patch.dict(os.environ, {'MB_DATA_DIR': directory}):
            app.init()
            body = app.page('Test', '', 'home')
            desktop = body.split('<nav class=pills', 1)[1].split('</nav>', 1)[0]
            more = body.split('<template id=moreNav>', 1)[1].split('</template>', 1)[0]
            for route in ('status', 'unders', 'calibration', 'paper', 'hc', 'bankroll', 'outside'):
                self.assertIn('href="/'+route+'"', desktop)
                self.assertIn('href=/'+route+'>', more)
            for label in ('High-confidence', 'Bankroll', 'Outside'):
                self.assertIn(label, desktop)
                self.assertIn(label, more)
            self.assertIn(app.E(__import__('picks_view').closing_evidence()['banner']), body)

    def test_empty_top50_tabs_render_without_network(self):
        import ui_top50
        with tempfile.TemporaryDirectory() as directory, patch.object(app, 'DB', directory+'/master.db'), patch.dict(os.environ, {'MB_DATA_DIR': directory, 'MB_SNAPSHOT_DB': directory+'/snapshots.db'}), patch('app.fetch', side_effect=AssertionError('network forbidden')):
            app.init()
            for kind in ('legacy', 'props50', 'all100', 'alt50'):
                with self.subTest(kind=kind):
                    body = ui_top50.view(app, {'list': [kind], 'sport': ['nba']})
                    self.assertIn('Next action (manual)', body)
                    self.assertIn('/status', body)
