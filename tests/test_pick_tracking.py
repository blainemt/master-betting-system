import json
import sqlite3
import unittest
from unittest.mock import patch
import app
import app_picks
import edge_log
from models.iterate import grade_pending
from models.pick_tracking import close_for, summary, update
from tests.test_app_picks import AppPicksTests


class TrackingTests(unittest.TestCase):
    setUp=AppPicksTests.setUp
    tearDown=AppPicksTests.tearDown
    fixture=AppPicksTests.fixture

    def leg(self, **kw):
        return dict(dict(league='nba',event_id='g',player='Good',market='PROP:player_points',selection='over',line=20.5,book='Bovada',price=-110,p_model=.6,p_market=.52,p=.57,start_utc='2020-01-01T00:00:00+00:00'),**kw)

    def test_freeze_missing_probability_and_repeat_across_sources(self):
        self.fixture()
        a=self.leg(p=None,p_market=None,p_model=None)
        edge_log.surface(app,[a],'most_likely')
        edge_log.surface(app,[a],'best_value')
        edge_log.surface(app,[a],'most_likely')
        with app.db() as c:
            rows=c.execute('SELECT * FROM pick_log').fetchall()
            self.assertEqual(len(rows),2)
            self.assertTrue(all(r['model_version'] and r['start_utc'] and r['pick_id'] for r in rows))
            self.assertIsNone(rows[0]['blended_prob'])
            with self.assertRaises(sqlite3.IntegrityError): c.execute("UPDATE pick_log SET model_version='changed'")

    def test_api_freezes_before_return(self):
        self.fixture()
        with patch('app_picks.candidates',return_value=[self.leg()]),patch('edge_log.enrich',side_effect=lambda a,ls:ls):
            app_picks.api_candidates(app,{'date':['2026-01-01']})
        with app.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM pick_log').fetchone()[0],1)

    def test_clv_last_capture_no_future_no_cross_time_pair(self):
        row=self.leg(start_utc='2026-01-01T20:00:00+00:00',market_nv=.5)
        def q(side,price,at,line=20.5):return dict(event_id='g',market=row['market'],player='Good',selection=side,price=price,fetched_at=at,line=line,source='book')
        quotes=[q('over',-150,'2026-01-01T19:00:00+00:00'),q('under',130,'2026-01-01T19:00:00+00:00'),q('over',-999,'2026-01-01T21:00:00+00:00')]
        close=close_for(row,quotes)
        self.assertGreater(close['prob_clv'],0)
        self.assertLess(close['close_nv'],.7)
        self.assertEqual(close_for(row,[])['close_status'],'no close captured')
        quotes[1]['fetched_at']='2026-01-01T18:00:00+00:00'
        self.assertIsNone(close_for(row,quotes)['close_nv'])
        spread=dict(row,market='SPREAD',selection='home',line=3.5)
        qs=[dict(q('home',-110,'2026-01-01T19:00:00+00:00',2.5),market='SPREAD'),dict(q('away',-110,'2026-01-01T19:00:00+00:00',-2.5),market='SPREAD')]
        self.assertEqual(close_for(spread,qs)['line_clv'],1)

    def test_grade_push_void_profit_rerun_and_scorecard(self):
        self.fixture()
        edge_log.surface(app,[self.leg()],'test')
        with app.db() as c:c.execute('UPDATE events SET completed=1,home_score=100,away_score=90')
        with patch('app.box_stat',return_value=25):
            grade_pending(app);grade_pending(app)
        with patch.dict('os.environ',{'MB_SNAPSHOT_DB':self.temp.name+'/absent.db'}):
            one=update(app,self.temp.name);two=update(app,self.temp.name)
        self.assertEqual(one['overall'],two['overall'])
        for tag in ('paper:nhl_sog_early','paper:nfl_resid','paper:nhl_sog_b2b_under'):
            self.assertFalse(one['groups']['angle'][tag]['paper_review']['go'])
        self.assertAlmostEqual(one['overall']['roi'],100/110)
        # The frozen row now carries the authoritative future event start;
        # a closing quote is not due yet in this synthetic completed fixture.
        self.assertEqual(one['overall']['no_close_captured'],0)
        # A canceled game cannot receive a new pick. Freeze a separate future
        # event first, then cancel it to exercise the void grading path.
        with app.db() as c:
            c.execute("""INSERT INTO events(event_id,league,start_utc,home,away,state,completed,status)
                SELECT 'cancel-game',league,start_utc,home,away,'pre',0,'Scheduled' FROM events WHERE event_id='g'""")
        edge_log.surface(app,[self.leg(event_id='cancel-game',line=21.5)],'test')
        with app.db() as c:c.execute("UPDATE events SET completed=1,status='Canceled' WHERE event_id='cancel-game'")
        grade_pending(app)
        with app.db() as c:self.assertEqual(c.execute('SELECT result FROM pick_log ORDER BY id DESC').fetchone()[0],'void')

    def test_ticket_frozen_legs_rules_push_and_cap(self):
        self.fixture()
        rows=[self.leg(player='Player '+str(i),book='Dabble',price=None,line=20.5) for i in range(16)]
        edge_log.surface(app,rows,'ticket-test')
        with app.db() as c:
            legs=[dict(r,leg_key=r['leg_key'],p=.7,book_prices=[],flags=[]) for r in c.execute('SELECT * FROM pick_log')]
        result={'p_joint':.1,'ev':1.,'stake':50.,'payouts':{0:10000}}
        edge_log.log_ticket(app,legs,result,'Dabble','hedge')
        # Capture the push contract before the event is completed.
        edge_log.surface(app,[self.leg(line=25.)],'push-test')
        with app.db() as c:c.execute('UPDATE events SET completed=1,home_score=100,away_score=90')
        with patch('app.box_stat',return_value=25):grade_pending(app);grade_pending(app)
        with app.db() as c:
            t=c.execute('SELECT * FROM ticket_log').fetchone()
            self.assertEqual(t['payout'],50000)
            self.assertEqual(len(json.loads(t['legs_ids_json'])),16)
            self.assertTrue(t['rules_json'])
        with patch('app.box_stat',return_value=25):grade_pending(app)
        with app.db() as c:self.assertEqual(c.execute('SELECT result FROM pick_log ORDER BY id DESC').fetchone()[0],'push')

    def test_scorecard_cluster_bootstrap_and_demote(self):
        rows=[dict(event_id=str(i//5),result='loss',profit=-1,prob_clv=-.02,line_clv=-.5,blended_prob=.6,market_nv=.5) for i in range(100)]
        score=summary(rows)
        self.assertEqual(score['games'],20)
        self.assertEqual(score['roi_ci'],[-1,-1])
        self.assertTrue(score['demote_candidate'])
        self.assertAlmostEqual(score['market']['brier'],.25)
        self.assertFalse(summary(rows[:99])['demote_candidate'])
