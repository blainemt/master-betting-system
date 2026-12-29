import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, Mock
from urllib.error import HTTPError
import app
import app_picks
import feeds
from feeds.parsers import parse
import picks

SAMPLES=Path(__file__).resolve().parents[1]/'research/odds_samples'
def sample(name):return json.loads((SAMPLES/(name+'.json')).read_text())

class Parsers(unittest.TestCase):
    def test_bovada_compound_stats_do_not_collapse(self):
        for name,key in [('Total Points and Rebounds','points_rebounds'),('Total Points, Rebounds and Assists','points_rebounds_assists'),('Total Made 3 Points Shots','threes')]:
            self.assertEqual(feeds.stat(name)[0],'PROP:player_'+key)

    def test_dabble_combo_identity_and_period_exclusion(self):
        data=sample('dabble_nba_joined')
        data['market']['resultingType']='assists_points_rebounds'
        for s in data['selections']:
            s['name']=s['name'].replace('assists','assists + points + rebounds')
        rows=parse('Dabble',data,'nba')
        self.assertTrue(rows)
        self.assertTrue(all(r['player']=='Jalen Johnson' and r['market']=='PROP:player_points_rebounds_assists' for r in rows))
        data['market']['resultingType']='first-quarter-points'
        self.assertEqual(parse('Dabble',data,'nba'),[])
        data['market']['resultingType']='blocked-shots'
        self.assertEqual(parse('Dabble',data,'nhl'),[])

    def test_clippers_city_alias_keeps_start_and_opponent_checks(self):
        game=dict(event_id='c',home='LA Clippers',away='Sacramento Kings',home_abbr='LAC',away_abbr='SAC',start_utc='2026-10-22T02:30:00+00:00')
        row=dict(title='Sacramento Kings @ Los Angeles Clippers',start_utc=game['start_utc'])
        self.assertEqual(feeds.match_event([row],[game]),game)
        self.assertIsNone(feeds.match_event([dict(row,title='Phoenix Suns @ Los Angeles Clippers')],[game]))
        self.assertIsNone(feeds.match_event([dict(row,start_utc='2026-10-22T04:30:00+00:00')],[game]))

    def test_saved_joined_contracts(self):
        cases=[('Bovada','bovada_nba_joined','nba','CJ McCollum','points',13.5),
               ('Bovada','bovada_nhl_joined','nhl','Brady Tkachuk','shots_on_goal',1.5),
               ('Bovada','bovada_nfl_joined','nfl','Caleb Williams','pass_tds',1.5),
               ('DraftKings','dk_props_path_joined','nfl','Caleb Williams','pass_yds',249.5),
               ('FanDuel','fanduel_nba_joined','nba','LaMelo Ball','points',9.5),
               ('FanDuel','fanduel_nhl_joined','nhl','Brady Tkachuk','goals',.5),
               ('FanDuel','fanduel_event_joined','nfl','Caleb Williams','pass_tds',1.5),
               ('Pinnacle','pinnacle_nba_joined','nba','Scottie Barnes','rebounds',7.5),
               ('Pinnacle','pinnacle_nhl_joined','nhl','Alex Tuch','assists',.5),
               ('Pinnacle','pinnacle_nfl_joined','nfl','Eli Raridon','reception_yds',13.5),
               ('Dabble','dabble_nba_joined','nba','Jalen Johnson','assists',6.5),
               ('Dabble','dabble_nhl_joined','nhl','Michael Bunting','shots_on_goal',1.5),
               ('Dabble','dabble_nfl_joined','nfl','Caleb Williams','pass_yds',249.5),
               ('Underdog','underdog_nba_joined','nba','Tyrese Haliburton','points',19.5),
               ('Underdog','underdog_nhl_joined','nhl','Sam Reinhart','shots_on_goal',2.5),
               ('Underdog','underdog_nfl_joined','nfl','Tetairoa McMillan','anytime_td',.5)]
        for book,name,lg,player,mk,line in cases:
            with self.subTest(name=name):
                rows=parse(book,sample(name),lg)
                self.assertTrue(any(r['player']==player and r['market']=='PROP:player_'+mk and r['line']==line for r in rows),rows)
                self.assertTrue(all(r['book']==book and r['selection'] in ('over','under') and r['price'] for r in rows))
                self.assertFalse(any(r['player'] in ('Total Goals','Total Points') for r in rows))
    def test_raw_saved_formats(self):
        for book,name,lg in [('Underdog','underdog_v1','nfl')]:
            self.assertTrue(parse(book,sample(name+'.sample'),lg))
        # Reduced raw samples can omit the relational counterpart. No fabricated joins.
        self.assertEqual(parse('DraftKings',sample('dk_props_path.sample'),'nfl'),[])
        self.assertEqual(parse('FanDuel',sample('fanduel_nba.sample'),'nba'),[])

class Feeds(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.old=app.DB;app.DB=self.temp.name+'/feeds.db';app.init()
        self.now=datetime.now(timezone.utc);self.start=(self.now+timedelta(hours=2)).isoformat()
        with app.db() as c:
            c.execute("INSERT INTO events(event_id,league,start_utc,home,away,home_abbr,away_abbr,completed) VALUES('g','nba',?,'Orlando Magic','Atlanta Hawks','ORL','ATL',0)",(self.start,))
        # Fixture players must not inherit today's real injury statuses.
        self.env=patch.dict(os.environ,DIRECT_FEEDS='off',MB_SNAPSHOT_DB=self.temp.name+'/snapshots.db');self.env.start()
    def tearDown(self):self.env.stop();app.DB=self.old;self.temp.cleanup()
    def test_mock_scheduler_off_cadence_and_horizon(self):
        client=Mock()
        self.assertEqual(feeds.tick(app,client,self.now),0);client.get.assert_not_called()
        os.environ['DIRECT_FEEDS']=feeds.HOSTS['Bovada'];client.get.return_value=[]
        feeds.tick(app,client,self.now);self.assertEqual(client.get.call_count,1)
        feeds.tick(app,client,self.now+timedelta(minutes=29));self.assertEqual(client.get.call_count,1)
        feeds.tick(app,client,self.now+timedelta(minutes=30));self.assertEqual(client.get.call_count,2)
        with app.db() as c:c.execute('DELETE FROM direct_feed_runs');c.execute('UPDATE events SET start_utc=?',((self.now+timedelta(hours=8)).isoformat(),))
        feeds.tick(app,client,self.now);feeds.tick(app,client,self.now+timedelta(hours=2));self.assertEqual(client.get.call_count,3)
        feeds.tick(app,client,self.now+timedelta(hours=3));self.assertEqual(client.get.call_count,4)
        with app.db() as c:c.execute('DELETE FROM direct_feed_runs');c.execute('UPDATE events SET start_utc=?',((self.now+timedelta(hours=31)).isoformat(),))
        feeds.tick(app,client,self.now);self.assertEqual(client.get.call_count,4)
    def test_dabble_discovery_and_feed_switch(self):
        os.environ['DIRECT_FEEDS']='api.dabble.com'
        client=Mock()
        client.get.side_effect=[{'data':[{'id':'nba-id','code':'NBA'},{'id':'nfl-id','code':'NFL'}]},sample('dabble_nba.sample')]
        with patch('feeds.store',return_value=2) as store:
            self.assertEqual(feeds.tick(app,client,self.now),2)
            self.assertEqual(client.get.call_args_list[0].args[1],'https://api.dabble.com/competitions/active')
            self.assertEqual(client.get.call_args_list[1].args[1],'https://api.dabble.com/frontend-api/competitions/nba-id/sport-fixtures')
            self.assertEqual(store.call_count,1)
        with app.db() as c:
            c.execute('DELETE FROM direct_feed_runs')
            c.execute("UPDATE direct_feed_state SET enabled=0 WHERE book='Dabble'")
        client.reset_mock();feeds.tick(app,client,self.now);client.get.assert_not_called()

    def test_client_spacing_cache_backoff_and_block(self):
        os.environ['DIRECT_FEEDS']='on';t=[1000.];starts=[]
        def sleep(n):t[0]+=n
        def open_(request,timeout):starts.append(t[0]);return io.BytesIO(b'{}')
        client=feeds.Client(app,open_,lambda:t[0],sleep);url='https://api.dabble.com/test'
        client.get('Dabble',url);client.get('Dabble',url);self.assertEqual(starts,[1000.])
        client.get('Dabble',url+'/2');self.assertEqual(starts,[1000.,1001.])
        for code in (500,429,403):
            def fail(request,timeout):raise HTTPError(request.full_url,code,'blocked',{},None)
            client.opener=fail;client.get('Dabble',url+'/error'+str(code))
            with app.db() as c:st=dict(c.execute("SELECT * FROM direct_feed_state WHERE book='Dabble'").fetchone())
            self.assertGreater(st['retry_at'],t[0]);before=client.last['api.dabble.com']
            client.get('Dabble',url+'/unfetched');self.assertEqual(client.last['api.dabble.com'],before)
            if code in (403,429):self.assertEqual(st['blocked_until'],t[0]+21600)
            t[0]=max(st['retry_at'],st['blocked_until'])+1
    def test_storage_auto_line_override_and_no_dfs_consensus(self):
        data=sample('dabble_nba_joined');data['fixture']['advertisedStart']=self.start
        url='https://api.dabble.com/saved'
        os.environ['DIRECT_FEEDS']='on'
        client=feeds.Client(app,lambda *a,**k:io.BytesIO(json.dumps(data).encode()))
        client.get('Dabble',url)
        with app.db() as c:events=[dict(r) for r in c.execute('SELECT * FROM events')]
        self.assertEqual(feeds.store(app,'Dabble','nba',data,events,url),2)
        with app.db() as c:
            for book in ('Bovada','DraftKings'):
                for side in ('over','under'):app.add_quote(c,'g','nba',book,'PROP:player_assists',side,7.5,-110,self.now.isoformat(),self.start,1,'Jalen Johnson')
        date=datetime.fromisoformat(self.start).astimezone(app.PT).date().isoformat()
        pred=dict(player='Jalen Johnson',market='player_assists',mean=7,line=7.5)
        with patch('app_picks.predictions',return_value=[pred]),patch('app_picks.model_over',side_effect=lambda a,e,p,l:max(0.,min(1.,.5+.15*(7.5-l)))):
            legs=app_picks.candidates(app,date);leg=next(l for l in legs if l.get('player'))
            self.assertEqual(leg['line'],6.5);self.assertIn('Dabble line (auto)',leg['line_source']);self.assertAlmostEqual(leg['p_market'],.65)
            app_picks.save_line(app,dict(date=[date],league=['nba'],player=['Jalen Johnson'],market=['player_assists'],line=['5.5']))
            leg=next(l for l in app_picks.candidates(app,date) if l.get('player'))
            self.assertEqual(leg['line'],5.5);self.assertIn('user-entered',leg['line_source'])
        with app.db() as c:
            self.assertIsNone(app.prop_consensus(c,'g','PROP:player_assists','Jalen Johnson',6.5)[0])
    def test_quote_identity_migration_retains_ids_and_players(self):
        import sqlite3
        c=sqlite3.connect(':memory:')
        c.execute('CREATE TABLE quotes(id INTEGER PRIMARY KEY,event_id TEXT,book TEXT,market TEXT,selection TEXT,line REAL,price INTEGER,receipt_id INTEGER,player TEXT,UNIQUE(event_id,book,market,selection,line,price,receipt_id))')
        c.execute('CREATE INDEX legacy_quote_player ON quotes(player)')
        c.execute("INSERT INTO quotes VALUES(42,'g','Bovada','PROP:player_points','over',20.5,-110,1,'First Player')")
        feeds.migrate_quote_identity(c)
        c.execute("INSERT INTO quotes(event_id,book,market,selection,line,price,receipt_id,player) VALUES('g','Bovada','PROP:player_points','over',20.5,-110,1,'Second Player')")
        self.assertEqual(c.execute('SELECT id,player FROM quotes ORDER BY id').fetchall(),[(42,'First Player'),(43,'Second Player')])
        self.assertTrue(c.execute("SELECT 1 FROM sqlite_master WHERE name='legacy_quote_player'").fetchone())
        feeds.migrate_quote_identity(c)  # Repeat initialization is idempotent.
        c.close()

    def test_toggle_handler(self):
        body=b'book=Dabble&enabled=0';h=object.__new__(app.H);h.path='/feeds/toggle';h.headers={'Content-Length':str(len(body))};h.rfile=io.BytesIO(body);h.wfile=io.BytesIO();codes=[];h.send_response=codes.append;h.send_header=lambda *a:None;h.end_headers=lambda:None
        h.do_POST();self.assertEqual(codes,[303])
        with app.db() as c:self.assertEqual(c.execute("SELECT enabled FROM direct_feed_state WHERE book='Dabble'").fetchone()[0],0)

class Confidence(unittest.TestCase):
    def test_components_and_missing_data(self):
        good=dict(player='P',line=20.5,p_model=.61,p_market=.60,predictive_sd=3,sample_size=100,agree_books=6,book_disagreement_sd=.005)
        self.assertEqual(picks.uncertainty_label(good),'High')
        self.assertEqual(picks.uncertainty_label(dict(good,p_model=.95)),'Low')
        for key in ('p_model','p_market'):
            self.assertEqual(picks.uncertainty_label({key:.99}),'Low')
        label,tip=picks.uncertainty_components(good)
        for component in ('SD/line','sample n=100','agreeing books=6','dispersion','disagreement','missing-data'):self.assertIn(component,tip)
        sparse=dict(good,sample_size=2,agree_books=1,book_disagreement_sd=.09,predictive_sd=12)
        self.assertIn(picks.uncertainty_label(sparse),('Medium','Low'))
