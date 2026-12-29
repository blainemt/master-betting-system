"""Offline regressions for bounded page freshness and on-demand game detail."""
import unittest
from unittest.mock import patch
import app
import app_picks
import request_data
from ui_games import game_detail
from test_app_picks import AppPicksTests


class DailyViewTests(unittest.TestCase):
    setUp = AppPicksTests.setUp
    tearDown = AppPicksTests.tearDown
    fixture = AppPicksTests.fixture
    def test_quote_updates_coalesce_but_ttl_expires(self):
        date = self.fixture()
        app_picks._render_cache.clear()
        with patch('app_picks._view', return_value='Most likely to hit · Best value at offered price') as render:
            with patch('app_picks.time.monotonic', return_value=100):
                first = app_picks.view(app, {'date': [date]})
            with app.db() as c:
                app.add_quote(c, 'g', 'nba', 'Book', 'ML', 'home', None, -110,
                              'now', '2099-01-01', 1)
            with patch('app_picks.time.monotonic', return_value=150):
                self.assertEqual(app_picks.view(app, {'date': [date]}), first)
            self.assertEqual(render.call_count, 1)
            with patch('app_picks.time.monotonic', return_value=191):
                app_picks.view(app, {'date': [date]})
            self.assertEqual(render.call_count, 2)

    def test_shared_candidates_copy_expire_and_invalidate(self):
        date = self.fixture()
        app_picks._render_cache.clear()
        app_picks._candidate_cache.clear()
        row = {'start_utc': '2099-01-01', 'started': False, 'flags': []}
        def render(a, qs, flash):
            rows = app_picks.view_candidates(a,date,'')
            rows[0]['flags'].append('local mutation')
            return str(len(rows[0]['flags']))
        with patch('app_picks.candidates', return_value=[row]) as build, patch('app_picks._view',side_effect=render):
            with patch('app_picks.time.monotonic',return_value=100):
                self.assertEqual(app_picks.view(app,{}),'1')
                self.assertEqual(app_picks.view(app,{'sort':['probability']}),'1')
                self.assertEqual(build.call_count,1)
            with patch('app_picks.time.monotonic',return_value=191):
                app_picks.view(app,{'sort':['margin']})
                self.assertEqual(build.call_count,2)
            with app.db() as c:
                c.execute("INSERT INTO dabble_lines(date,league,player,market,line) VALUES(?,?,?,?,?)",(date,'nba','Player','player_points',1.5))
            with patch('app_picks.time.monotonic',return_value=192):
                app_picks.view(app,{'sort':['margin_sd']})
                self.assertEqual(build.call_count,3)

    def test_default_page_defers_simulation_and_bounds_audit(self):
        date = self.fixture()
        with patch('app_picks.cached_joint',side_effect=AssertionError('simulation')), patch('picks.rollover_plan',side_effect=AssertionError('simulation')):
            html = app_picks._view(app,{'date':[date]})
        self.assertIn('Load ticket builds and dependency analysis',html)
        legs = [dict(player='P',market='PROP:player_points',selection='over',line=1.5) for _ in range(100)]
        with patch('app_picks.parlay_rules.admit',return_value=(True,[])) as admit:
            accepted,html = app_picks.ticket_rule_pool(app,legs)
        self.assertEqual(len(accepted),100)
        self.assertEqual(admit.call_count,100)
        self.assertEqual(html.count('<tr>'),81)
        self.assertIn('Showing 80 of 100',html)

    def test_game_listing_defers_live_box_and_detail_preserves_it(self):
        self.fixture()
        with app.db() as c:
            c.execute("UPDATE events SET state='in' WHERE event_id='g'")
        with app.db() as c:
            event = c.execute("SELECT * FROM events WHERE event_id='g'").fetchone()
            with patch('app.live_game_panel', return_value='<div>Live box marker</div>') as live:
                listing = app.game_card(c, event)
                self.assertIn('/games/g', listing)
                self.assertNotIn('Live box marker', listing)
                live.assert_not_called()
        with patch('app.live_game_panel', return_value='<div>Live box marker</div>'):
            self.assertIn('Live box marker', game_detail(app, 'g'))
        with app.db() as c:
            c.execute("UPDATE events SET state='pre' WHERE event_id='g'")
        with patch('research.live_snipe.live_state.fetch_live_state', side_effect=AssertionError('network')):
            self.assertNotIn('Live box marker', game_detail(app, 'g'))

    def test_request_reads_share_only_within_scope(self):
        calls = []
        def read():
            calls.append(1)
            return len(calls)
        @request_data.scoped
        def render():
            return request_data.once('test', read), request_data.once('test', read)
        self.assertEqual(render(), (1, 1))
        self.assertEqual(render(), (2, 2))
