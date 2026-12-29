import json
import math
import os
import tempfile
import unittest
from unittest.mock import patch
import app
import app_picks
import picks


class AppPicksTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_db = app.DB
        app.DB = os.path.join(self.temp.name, 'fresh.db')
        app.init()
        # Synthetic player fixtures must not inherit today's production injury feed.
        from engine.injury_gate import Evidence
        injury = patch('engine.injury_gate.load', return_value=Evidence())
        injury.start()
        self.addCleanup(injury.stop)

    def tearDown(self):
        app.DB = self.old_db
        self.temp.cleanup()

    def test_cached_movement_stages(self):
        import sqlite3
        from types import SimpleNamespace
        with sqlite3.connect(':memory:') as c:
            c.row_factory=sqlite3.Row
            c.execute('CREATE TABLE quotes(id INTEGER PRIMARY KEY,event_id,market,selection,book,player,line,price,fetched_at,pregame)')
            def add(price,stamp,pregame=1,book='Book'):
                c.execute("INSERT INTO quotes(event_id,market,selection,book,player,line,price,fetched_at,pregame) VALUES('g','ML','home',?,NULL,NULL,?,?,?)",(book,price,stamp,pregame))
                return c.execute('SELECT * FROM quotes ORDER BY id DESC LIMIT 1').fetchone()
            a=SimpleNamespace(fmt_price=lambda p:f'{p:+g}',quote_nv=lambda c,q:None)
            with patch('app.fetch',side_effect=AssertionError('network forbidden')), patch('app.refresh_oddsapi',side_effect=AssertionError('Odds API forbidden')):
                opening=add(-110,'2026-10-28T10:00:00Z')
                text,delta=app_picks.movement(a,c,opening)
                self.assertIn('Opening: -110 / — → Current: missing',text)
                self.assertIsNone(delta)
                self.assertIn('Closing: missing',app_picks.movement(a,c,opening,closed=True)[0])
                add(-999,'2026-10-28T11:00:00Z',book='Other')
                self.assertNotIn('-999',app_picks.movement(a,c,opening)[0])
                current=add(-120,'2026-10-28T12:00:00Z')
                text,_=app_picks.movement(a,c,current)
                self.assertIn('Opening: -110 / — → Current: -120 / —',text)
                self.assertNotIn('Closing:',text)
                add(-150,'2026-10-28T14:00:00Z',pregame=0)
                text,_=app_picks.movement(a,c,current,closed=True)
                self.assertIn('Current: -150 / — → Closing: -120 / —',text)
                self.assertIn('Opening: missing → Current: missing → Closing: missing',app_picks.movement(a,c,None,closed=True)[0])

    def test_parser(self):
        good, bad = app.parse_dabble_board('LeBron James, pts, 24.5\nPlayer | rec yds | 42.5\nBad,unknown,5\nX,pts,nan\ninvalid')
        self.assertEqual(good, [dict(player='LeBron James', market='player_points', line=24.5), dict(player='Player', market='player_reception_yds', line=42.5)])
        self.assertEqual(len(bad), 3)
        for alias, market in app_picks.ALIASES.items():
            self.assertEqual(app.parse_dabble_board(f'Player | {alias} | 1.5')[0][0]['market'],market)

    def test_hedge_16_ev(self):
        legs = [dict(id=str(i), p=.55, dabble_standard=True) for i in range(16)]
        dist = [math.comb(16,k)*.55**(16-k)*.45**k for k in range(17)]
        result = picks.entry_ev(legs,'Dabble',1,'hedge',joint=dict(p_joint=dist[0],p_independent=dist[0],miss_count_dist=dist))
        self.assertEqual(result['payouts'], {0:10000,1:250,2:20,3:8,4:3,5:1,6:.5})
        self.assertAlmostEqual(result['expected_return'],1.58,delta=.02)
        self.assertAlmostEqual(result['ev'],.5833426084)
        self.assertAlmostEqual(result['expected_return'],1+result['ev'])
        self.assertNotIn(16,picks.load_dabble_payouts()['all_in'])

    def test_pages_fresh_db(self):
        # Exercise the real HTTP route dispatcher and send path without binding a
        # socket, so these tests also run in restricted build sandboxes.
        import io
        with patch('app.fetch',side_effect=AssertionError('Pages must not fetch')), patch('app.refresh_oddsapi',side_effect=AssertionError('No Odds API on pages')):
            for path,text in [('/picks','Top Picks'),('/picks?view=edges','Model-vs-line discrepancies'),('/lab','v2 model families')]:
                handler=object.__new__(app.H)
                handler.path=path
                handler.wfile=io.BytesIO()
                codes=[]
                handler.send_response=codes.append
                handler.send_header=lambda *args: None
                handler.end_headers=lambda: None
                handler.do_GET()
                self.assertEqual(codes,[200])
                self.assertIn(text,handler.wfile.getvalue().decode())

    def fixture(self):
        from datetime import datetime, timedelta, timezone
        date=(datetime.now(app.PT)+timedelta(days=1)).date().isoformat()
        start=datetime.fromisoformat(date+'T12:00:00').replace(tzinfo=app.PT).astimezone(timezone.utc).isoformat()
        with app.db() as c:
            c.execute("INSERT INTO receipts VALUES(1,'fixture','2026-01-01T00:00:00+00:00','hash',1)")
            c.execute("INSERT INTO events(event_id,league,start_utc,home,away,home_abbr,away_abbr,state,completed,status) VALUES('g','nba',?,'Home','Away','H','A','pre',0,'Scheduled')",(start,))
            for book in ('Kalshi','Bovada'):
                for side in ('home','away'):
                    app.add_quote(c,'g','nba',book,'ML',side,None,-110,'2026-01-01T00:00:00+00:00',start,1)
        return date

    def test_board_candidates_and_venue_alternatives(self):
        date=self.fixture()
        preds=[dict(player='LeBron James',market='player_points',mean=24.1,line=24.5,team='H')]
        with patch('app_picks.predictions',return_value=preds),patch.object(app._reg,'prop_prob',return_value=.6):
            msg=app_picks.save_board(app,dict(date=[date],league=['nba'],board=['lebron james | pts | 23.5\nUnknown, pts, 1.5']))
            self.assertIn('Saved 1',msg)
            self.assertIn('Unknown',msg)
            legs=app_picks.candidates(app,date)
            prop=next(l for l in legs if l['player'])
            self.assertEqual(prop['line'],23.5)
            self.assertEqual(prop['line_source'],'user-entered Dabble line')
            self.assertEqual(prop['selection'],'over')
            self.assertEqual({l['book'] for l in legs if not l['player']},{'Kalshi'})
            bovada=app_picks.venue_pool(app,legs,'Bovada')
            self.assertEqual(len(bovada),2)
            self.assertTrue(all(l['book']=='Bovada' for l in bovada))
            page=app_picks.view(app,dict(date=[date],book=['Bovada'],mode=['lock'],size=['2']))
            self.assertIn('Need lines:',page)  # opposing sides of one game are not a ticket
            self.assertIn('Bovada LOCK',page)
            # The server rebuilds posted probabilities, rather than trusting them.
            with self.assertRaises(ValueError):
                app_picks.lock(app,dict(ticket=[json.dumps(dict(book='Bovada',mode='lock',legs=bovada))]))

    def test_ticket_grading_uses_hit_tiers(self):
        date=self.fixture()
        legs=[dict(event_id='g',league='nba',market='PROP:player_points',player='P'+str(i),line=10.5,selection='over',p_market=None,q=None,decimal=None) for i in range(16)]
        with app.db() as c:
            c.execute("UPDATE events SET completed=1,home_score=100,away_score=90 WHERE event_id='g'")
            c.execute("INSERT INTO tickets(created_at,mode,book,legs_json,p_joint,ev,status) VALUES('now','hedge','Dabble',?,.01,0,'locked')",(json.dumps(legs),))
        with patch('app.box_stat',side_effect=lambda e,p,s: 20 if int(p[1:])<15 else 0):
            app.grade_tickets()
        with app.db() as c: t=c.execute('SELECT * FROM tickets').fetchone()
        self.assertIn('15/16',t['status'])
        self.assertIn('250x',t['status'])
        self.assertEqual(json.loads(t['legs_json'])[-1]['result'],'loss')

    def test_constraints(self):
        def leg(i,**kw):
            return dict(dict(id=str(i),event_id='event',player=f'Player {i}',team='A',market='PROP:player_points',selection='over',line=10.5),**kw)
        self.assertFalse(app_picks.valid([leg(i) for i in range(5)],True))
        self.assertFalse(app_picks.valid([leg(0),leg(1,player='Player 0',market='PROP:player_assists')],True))
        self.assertFalse(app_picks.valid([leg(0),leg(1)],True,True))
        self.assertTrue(app_picks.valid([leg(0),leg(1,team='B')],True,True))


if __name__ == '__main__':
    unittest.main()
