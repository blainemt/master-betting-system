"""Offline, cold-request regression using a realistically sized prop board."""
import io
import os
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import app
import app_picks


class PropPerformanceTests(unittest.TestCase):
    def test_six_thousand_quotes_cold_picks(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(app, 'DB', os.path.join(directory, 'perf.db')):
            app.init()
            date = (datetime.now(app.PT) + timedelta(days=1)).date().isoformat()
            start = datetime.fromisoformat(date+'T19:00:00').replace(tzinfo=app.PT).astimezone(timezone.utc).isoformat()
            markets = ('player_points', 'player_rebounds', 'player_assists', 'player_threes', 'player_steals')
            books = ('Bovada', 'DraftKings', 'FanDuel', 'Dabble', 'Underdog')
            with app.db() as c:
                c.execute("INSERT INTO receipts VALUES(1,'synthetic',?,'test',1)", (start,))
                quotes = []
                for game in range(6):
                    event = f'perf-{game}'
                    c.execute('INSERT INTO events(event_id,league,start_utc,home,away,home_abbr,away_abbr,completed,state,status) VALUES(?,?,?,?,?,?,?,0,?,?)',
                              (event, 'nba', start, 'Home', 'Away', f'H{game}', f'A{game}', 'pre', 'Scheduled'))
                    for player in range(20):
                        for market in markets:
                            for book in books:
                                for side, price in (('over', -200), ('under', 160)):
                                    quotes.append((event, 'nba', book, 'PROP:'+market, side, 10.5+player, 100 if book=='Dabble' else price, start, 1, 1, f'Player {game} {player}'))
                c.executemany('INSERT INTO quotes(event_id,league,book,market,selection,line,price,fetched_at,pregame,receipt_id,player) VALUES(?,?,?,?,?,?,?,?,?,?,?)', quotes)
                self.assertEqual(c.execute('SELECT count(*) FROM quotes').fetchone()[0], 6000)

            def forecasts(a, event):
                game = event['event_id'].split('-')[-1]
                return [dict(player=f'Player {game} {player}', market=market, line=10.5+player,
                             mean=None, team=event['home_abbr'] if player % 2 else event['away_abbr'])
                        for player in range(20) for market in markets]

            # This is a rendering benchmark with a synthetic healthy slate.
            # Supply that slate's injury evidence rather than consulting the live feed.
            from engine.injury_gate import Evidence
            fixture_time = datetime.fromisoformat(start) - timedelta(hours=1)
            injury = Evidence([dict(league='nba', player='Healthy fixture', status='Available',
                                    fetched_at=fixture_time.isoformat())], now=fixture_time)
            app_picks._render_cache.clear()
            app_picks._joint_cache.clear()
            with patch('app.fetch', side_effect=AssertionError('No network')), \
                 patch('app.refresh_oddsapi', side_effect=AssertionError('No Odds API')), \
                 patch('app_picks.predictions', side_effect=forecasts), \
                 patch('engine.injury_gate.load', return_value=injury):
                handler = object.__new__(app.H)
                handler.path = f'/picks?date={date}&league=nba&size=16&mode=hedge'
                handler.wfile = io.BytesIO()
                codes = []
                handler.send_response = codes.append
                handler.send_header = lambda *args: None
                handler.end_headers = lambda: None
                started = time.perf_counter()
                handler.do_GET()
                elapsed = time.perf_counter() - started
                self.assertEqual(codes, [200])
                self.assertIn('No admitted ticket available', handler.wfile.getvalue().decode())  # synthetic slate has no Model receipts
                self.assertLess(elapsed, 3, f'6,000-quote cold picks render took {elapsed:.3f}s')
                # Feed updates coalesce for 90s; a new quote is visible after cache expiry.
                with app.db() as c:
                    c.execute("INSERT INTO quotes(event_id,league,book,market,selection,line,price,fetched_at,pregame,receipt_id,player) VALUES('perf-0','nba','Bovada','PROP:player_points','over',10.5,-210,?,1,1,'Player 0 0')", (start,))
                with patch('app_picks.time.monotonic', return_value=time.monotonic() + 91), patch('app_picks._view', return_value='new analytics') as render:
                    self.assertEqual(app_picks.view(app, {'date':[date], 'league':['nba'], 'size':['16'], 'mode':['hedge']}), 'new analytics')
                    render.assert_called_once()
