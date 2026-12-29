"""Offline regression coverage: no sockets, all Odds API responses mocked."""
import io
import json
import os
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import app
import app_picks
import edge_log
import picks
from models.iterate import run_iteration, metrics, grade_pending
from tests import test_app_picks as base

class EdgeLearningTests(unittest.TestCase):
    setUp=base.AppPicksTests.setUp
    tearDown=base.AppPicksTests.tearDown
    fixture=base.AppPicksTests.fixture
    def leg(self,**kw):
        return dict(dict(id='x',league='nba',event_id='g',player='Good',market='PROP:player_points',selection='over',line=20.5,p_model=.7,p_market=.7,p=.7,confidence='Medium',book='Dabble',playable=True,start_utc=datetime.now(timezone.utc).isoformat(),closed=False,started=False,price_american=None),**kw)

    def test_break_even_edges_injury_and_soft_line(self):
        date=self.fixture()
        self.assertAlmostEqual(edge_log.break_even(13),.528,delta=.001)
        self.assertAlmostEqual(edge_log.break_even(16),.529,delta=.001)
        with app.db() as c:
            start=c.execute("SELECT start_utc FROM events WHERE event_id='g'").fetchone()[0]
            for side,price in [('over',-160),('under',120)]: app.add_quote(c,'g','nba','FanDuel','PROP:player_points',side,21.5,price,'2026-01-01T00:00:00+00:00',start,1,'Good')
            c.execute("INSERT INTO news_log(league,player,status,first_seen) VALUES('nba','Good','Questionable','2026-01-01')")
        with app.db() as c:
            for side in ('over','under'): app.add_quote(c,'g','nba','Dabble','PROP:player_points',side,20.5,100,'2026-01-01T00:00:00+00:00',start,1,'Good')
        l=edge_log.enrich(app,[self.leg()])[0]
        self.assertAlmostEqual(l['rel_edge'],l['p']/l['venue_implied']-1)
        self.assertIn('soft line',l['flags']);self.assertIn('injury',l['excluded_reason'])
        self.assertEqual(app_picks.select_legs([l],1,False),[])
        self.assertEqual(l['n_books'],1)

    def test_inline_handler_and_interpolation(self):
        date=self.fixture()
        form=dict(date=[date],league=['nba'],player=['Good'],market=['PROP:player_points'],line=['19.5'])
        handler=object.__new__(app.H);handler.path='/picks/dabble_line'
        import urllib.parse
        raw=urllib.parse.urlencode({k:v[0] for k,v in form.items()}).encode()
        handler.rfile=io.BytesIO(raw);handler.headers={'Content-Length':str(len(raw))};handler.wfile=io.BytesIO();handler.send_response=lambda *a:None;handler.send_header=lambda *a:None;handler.end_headers=lambda:None
        handler.do_POST()
        with app.db() as c: self.assertEqual(c.execute('SELECT line,source FROM dabble_lines').fetchone()[:],(19.5,'manual'))
        p=app_picks.interpolate(lambda x:1/(1+__import__('math').exp(max(-700,min(700,x-20)))),20.5,.55,19.5)
        self.assertGreater(p,.55)

    def test_mock_dfs_cost_source_and_exclusion(self):
        date=self.fixture()
        payload={'bookmakers':[{'key':key,'title':title,'markets':[{'key':'player_points','outcomes':[{'name':'Over','description':'Good','point':20.5,'price':-200},{'name':'Under','description':'Good','point':20.5,'price':100}]}]} for key,title in [('dabble_us_dfs','Dabble DFS'),('prizepicks','PrizePicks'),('underdog','Underdog'),('pick6','Pick6'),('fanduel','FanDuel')]]}
        response=type('Response',(),{'read':lambda self:json.dumps(payload).encode(),'headers':{'x-requests-last':'8','x-requests-remaining':'1000'}})()
        with app.db() as c: c.execute("INSERT INTO meta VALUES('oa_event_g','oa-g')")
        with patch.dict(os.environ,{'ODDS_API_KEY':'mock-only','PROPS_DFS':'1'}),patch('urllib.request.urlopen',return_value=response) as fetch:
            self.assertIn('cost 8',app.load_props('g'))
            self.assertIn('regions=us,us_dfs',fetch.call_args.args[0].full_url)
        with app.db() as c:
            self.assertEqual(c.execute('SELECT source FROM dabble_lines').fetchone()[0],'odds_api_dfs')
            self.assertEqual(c.execute('SELECT cost FROM oa_log').fetchone()[0],8)
            fair,n,_=app.prop_consensus(c,'g','PROP:player_points','Good',20.5)
            self.assertEqual(n,1);self.assertGreater(fair,.5)
            self.assertEqual({r[0] for r in c.execute("SELECT DISTINCT book FROM quotes WHERE market LIKE 'PROP:%'")},edge_log.DFS|{'FanDuel'})
        with patch.dict(os.environ,{'PROPS_DFS':'0'}): self.assertEqual(app.props_regions(),'us')

    def test_request_snapshot_preserves_receipt_pairing(self):
        import request_data
        self.fixture()
        with app.db() as c:
            start=c.execute("SELECT start_utc FROM events WHERE event_id='g'").fetchone()[0]
            for book in ('Bovada','FanDuel','PrizePicks'):
                for side,price in [('over',-160),('under',120)]:
                    app.add_quote(c,'g','nba',book,'PROP:player_points',side,20.5,price,start,start,1,'Good')
            # An unmatched newer receipt must not pair with the older under.
            app.add_quote(c,'g','nba','Bovada','PROP:player_points','over',20.5,-170,start,start,2,'Good')
            rows=c.execute('SELECT * FROM quotes').fetchall()
            expected=app.prop_consensus(c,'g','PROP:player_points','Good',20.5)
            expected_pairs=[app.quote_nv(c,q) for q in rows]
            statements=[]
            c.set_trace_callback(statements.append)
            @request_data.scoped
            def read_snapshot():
                self.assertEqual(app.prop_consensus(c,'g','PROP:player_points','Good',20.5),expected)
                self.assertEqual(app.prop_consensus(c,'g','PROP:player_points','Good',20.5),expected)
                self.assertEqual([app.quote_nv(c,q) for q in rows],expected_pairs)
            read_snapshot()
            self.assertEqual(sum(sql.startswith('SELECT * FROM quotes WHERE event_id=') for sql in statements),1)

    def test_batch_logging_prepares_before_acquiring_writer(self):
        from models.v2.market.ledger import Ledger
        self.fixture()
        leg=edge_log.enrich(app,[self.leg()])[0]
        legs=[dict(leg,leg_key=f'batched-{i}',player=f'Batch {i}',athlete_id=f'batch-{i}') for i in range(60)]
        prepare=Ledger.prepare
        connect=app.db
        statements=[]
        def prepare_without_writer(*args):
            # A separate writer must remain available during serialization.
            with connect() as c:
                c.execute('BEGIN IMMEDIATE')
                c.rollback()
            return prepare(*args)
        def traced_db():
            c=connect()
            c.set_trace_callback(statements.append)
            return c
        with patch.object(Ledger,'prepare',side_effect=prepare_without_writer), patch.object(app,'db',side_effect=traced_db):
            edge_log.log_legs(app,legs)
        inserts=[sql for sql in statements if sql.lstrip().startswith('WITH incoming')]
        self.assertEqual(len(inserts),3)  # 25 + 25 + 10 rows, not 60 writes.
        edge_log.log_legs(app,legs)
        with app.db() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM pick_log').fetchone()[0],60)
            self.assertEqual(c.execute('SELECT count(*) FROM p0_ledger').fetchone()[0],60)

    def test_immutable_dedup_and_ticket_grade(self):
        self.fixture();l=edge_log.enrich(app,[self.leg()])[0]
        edge_log.log_legs(app,[l]);edge_log.log_legs(app,[l])
        with app.db() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM pick_log').fetchone()[0],1)
            with self.assertRaises(sqlite3.IntegrityError): c.execute('UPDATE pick_log SET blended_prob=.9')
            with self.assertRaises(sqlite3.IntegrityError): c.execute('DELETE FROM pick_log')
        l['p']=.72;edge_log.log_legs(app,[l])
        r={'p_joint':.7,'ev':1.1,'stake':5,'payouts':{0:3}}
        edge_log.log_ticket(app,[l],r,'Dabble','all_in');edge_log.log_ticket(app,[l],r,'Dabble','all_in')
        with app.db() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM ticket_log').fetchone()[0],1)
            c.execute("UPDATE events SET completed=1,home_score=100,away_score=90")
        with patch('app.box_stat',return_value=25): grade_pending(app)
        with app.db() as c:
            self.assertEqual(c.execute('SELECT result,actual FROM pick_log LIMIT 1').fetchone()[:],('win',25))
            self.assertIsNotNone(c.execute('SELECT payout FROM ticket_log').fetchone()[0])

    # v1 shrink .85 pinned: the live registry changes when the daily loop promotes.
    @patch.dict(os.environ,{'MB_ITERATION_DIR':tempfile.mkdtemp()})
    def test_close_uses_prestart_quotes_only(self):
        self.fixture();now=datetime.now(timezone.utc);start=(now-timedelta(minutes=5)).isoformat()
        edge_log.log_legs(app,[self.leg()])  # frozen pregame; the game then starts
        with app.db() as c:
            c.execute('UPDATE events SET start_utc=?',(start,))
            for receipt,at,over in [(2,(now-timedelta(minutes=6)).isoformat(),-130),(3,now.isoformat(),-900)]:
                for side,price in [('over',over),('under',110)]: app.add_quote(c,'g','nba','FanDuel','PROP:player_points',side,20.5,price,at,start,receipt,'Good')
        l=edge_log.enrich(app,[self.leg()])[0];self.assertEqual(edge_log.log_legs(app,[l]),0);self.assertIn('started',l['flags'])
        edge_log.capture_close(app,now)
        with app.db() as c: close=c.execute('SELECT close_fair FROM pick_log').fetchone()[0]
        self.assertAlmostEqual(close,.5+.85*(app.novig(-130,110)[0]-.5))

    def test_iteration_guard_metrics_and_registry_runtime(self):
        self.fixture()
        with tempfile.TemporaryDirectory() as directory,patch('app.grade_forecasts'),patch.dict(os.environ,{'MB_ITERATION_DIR':directory}):
            result=run_iteration(app,directory)
            self.assertEqual(result['status'],'insufficient data, kept v1')
            self.assertTrue(os.path.exists(directory+'/latest.md'));self.assertTrue(os.path.exists(directory+'/CHANGELOG.md'))
            from pathlib import Path
            registry=json.loads(Path(directory+'/registry.json').read_text());registry['versions'][0]['params']['prop']={'shrink':.5,'w':0}
            with open(directory+'/registry.json','w') as f: json.dump(registry,f)
            self.assertAlmostEqual(picks.true_prob(dict(player='A',p_market=.7,p_model=.9))[0],.7)
        m=metrics([dict(blended_prob=.8,result='win')],'blended_prob');self.assertAlmostEqual(m['brier'],.04)
        self.assertAlmostEqual(m['bins'][0]['actual'],1)

    def test_walk_forward_promotes_only_with_200_eval_legs(self):
        self.fixture()
        first=datetime(2026,1,1,tzinfo=timezone.utc)
        with app.db() as c:
            # Split whole events across eight nights; no game leaks between train/eval.
            for game in range(8):
                start = first + timedelta(days=game, hours=20)
                c.execute("INSERT INTO events(event_id,league,start_utc,completed,status) VALUES(?,?,?,1,'final')",
                          (f'walk-{game}', 'nba', start.isoformat()))
            for i in range(800):
                shown = first + timedelta(days=i // 100, minutes=i % 100)
                c.execute("INSERT INTO pick_log(shown_at,leg_key,league,event_id,player,market,fair_prob,model_prob,blended_prob,rel_edge,result,flags) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",(shown.isoformat(),str(i),'nba',f'walk-{i // 100}','P'+str(i),'PROP:player_points',.5,.64,.55,.2,'win','[]'))
        with tempfile.TemporaryDirectory() as directory,patch('app.grade_forecasts'):
            summary=run_iteration(app,directory)
            self.assertEqual(summary['eval_n'],200)
            self.assertEqual(summary['status'],'promoted v2')
            self.assertLess(summary['evaluation']['candidate']['log_loss'],summary['evaluation']['current']['log_loss'])
            from pathlib import Path
            registry=json.loads(Path(directory+'/registry.json').read_text())
            self.assertLess(registry['versions'][-1]['fit_window']['end'],registry['versions'][-1]['fit_window']['eval_start'])
            with app.db() as c: c.execute("UPDATE pick_log SET result='loss' WHERE id>600")
            rejected=run_iteration(app,directory+'/rejected')
            self.assertEqual(rejected['status'],'no out-of-sample improvement, kept v1')

    def test_scheduler_runs_once_per_pt_day_after_six(self):
        class Clock(datetime):
            @classmethod
            def now(cls,tz=None):
                return datetime(2026,10,20,18,tzinfo=timezone.utc).astimezone(tz) if tz else datetime(2026,10,20,18)
        with patch('app.datetime',Clock),patch('app.poll_news'),patch('app.refresh'),patch('app.odds_policy'),patch('app.lock_forecasts'),patch('app.grade_forecasts'),patch('app.grade_tickets'),patch('app.update_data'),patch('app.V2_PRED',False),patch('edge_log.capture_close'),patch('models.iterate.run_iteration') as iterate:
            app.tick();app.tick();iterate.assert_called_once()

    def test_kalshi_exact_ask_and_sgp_message(self):
        self.fixture()
        with app.db() as c:
            c.execute("UPDATE quotes SET ask=.4 WHERE book='Kalshi'")
        game=self.leg(player=None,market='ML',selection='home',line=None,p=.65)
        l=edge_log.enrich(app,[game],'Kalshi')[0]
        self.assertAlmostEqual(l['venue_implied'],.4+.07*.4*.6)
        quoted=app_picks.venue_pool(app,[game],'Kalshi')[0]
        self.assertAlmostEqual(quoted['decimal'],1/(.4+.07*.4*.6))
        legs=picks.rank_legs([dict(game,id='sgp1',book='Bovada',price_american=-110,game_label='Away @ Home',line_source='stored quote'),dict(game,id='sgp2',market='TOTAL',line=200.5,selection='over',book='Bovada',price_american=-110,game_label='Away @ Home',line_source='stored quote')])
        legs=edge_log.enrich(app,legs,'Bovada')
        r=picks.entry_ev(legs,'Bovada',5,joint=picks.joint_prob(legs,sims=100))
        self.assertIn('Bovada SGP pricing differs; joint prob via correlation sim',app_picks.ticket(app,legs,r,'Bovada','lock',2))

    def test_lab_formatting_and_edge_order(self):
        self.assertEqual(app_picks.fmt4(.123456),'0.1235')
        self.assertEqual(app_picks.format_ci({'diff':.0186,'lo':.0169,'hi':.0203}),'+0.0186 [+0.0169, +0.0203]')
        pool=[self.leg(id='highp',p=.8,rel_edge=.1),self.leg(id='edge',p=.65,rel_edge=.2)]
        self.assertEqual(app_picks.select_legs(pool,1,False)[0]['id'],'edge')
        self.assertIn('Learning loop',app_picks.lab(app))

if __name__=='__main__': unittest.main()
