import os, tempfile, unittest, unittest.mock
"""Regression coverage for Top Picks review; no network or socket listeners."""
import io
import json
import math
import os
import tempfile
import unittest
from unittest.mock import patch
import app
import app_picks as ap
import picks
from test_app_picks import AppPicksTests


class ReviewTests(AppPicksTests):
    def leg(self,i,**kw):
        return dict(dict(id=str(i),event_id='g'+str(i//3),player='P'+str(i),team='A' if i%2 else 'B',market='PROP:player_points',selection='over',line=10.5,p=.60,p_model=.60,dabble_standard=True,playable=True,started=False,start_utc='2099-01-01T00:00:00+00:00',league='nba',book='Dabble'),**kw)

    # Pin the v1 default weights: the live data/iteration/registry.json changes when the daily loop promotes.
    @unittest.mock.patch.dict(os.environ, {'MB_ITERATION_DIR': tempfile.mkdtemp()})
    def test_probability_weights_and_cap(self):
        for prop,w in [(True,.35),(False,.15)]:
            l=dict(p_model=.7,p_market=.6,player='P' if prop else None)
            expected=picks._logistic(w*picks._logit(.7)+(1-w)*picks._logit(.585))
            self.assertAlmostEqual(picks.true_prob(l)[0],expected)
        self.assertEqual(picks.true_prob(dict(p_model=.99))[0],.62)
        self.assertEqual(picks.true_prob(dict(p_model=.99))[1],'model-only (testing)')
        self.assertAlmostEqual(picks.true_prob(dict(p_market=.6))[0],.585)

    def test_model_only_degenerate_and_incomplete(self):
        date=self.fixture()
        preds=[dict(player='Good',market='player_points',mean=20,team='H'),
               dict(player='Tiny',market='player_points',mean=.2,team='H'),
               dict(player='Bench',market='player_points',mean=20,minutes=2,team='H')]
        with patch('app_picks.predictions',return_value=preds),patch.object(app._reg,'prop_prob',return_value=.8):
            legs=ap.candidates(app,date)
            props=[l for l in legs if l['player']]
            self.assertEqual([l['player'] for l in props],['Good'])
            self.assertFalse(props[0]['playable'])
            self.assertEqual(ap.optimize(props,2,'Dabble')[0],[])
            page=ap.view(app,{'date':[date]})
            self.assertIn('Model-only projections (no market line, not playable)',page)
            self.assertIn('Need lines:',page)
            self.assertNotIn('Add ticket to slip',page)
            with app.db() as c:
                app.add_quote(c,'g','nba','Book','PROP:player_points','over',20.5,-110,'now','2099-01-01',1,'Good')
                self.assertIsNone(app.prop_consensus(c,'g','PROP:player_points','Good',20.5)[0])
            leg=next(l for l in ap.candidates(app,date) if l['player'])
            self.assertFalse(leg['playable'])
            self.assertTrue(leg['incomplete'])

    def test_new_one_sided_snapshot_does_not_reuse_old_opposite(self):
        date=self.fixture()
        with app.db() as c:
            for side in ('over','under'):
                app.add_quote(c,'g','nba','Book','PROP:player_points',side,20.5,-110,'now','2099-01-01',1,'Good')
            self.assertAlmostEqual(app.prop_consensus(c,'g','PROP:player_points','Good',20.5)[0],.5)
            app.add_quote(c,'g','nba','Book','PROP:player_points','over',20.5,-120,'later','2099-01-01',2,'Good')
            self.assertIsNone(app.prop_consensus(c,'g','PROP:player_points','Good',20.5)[0])

    def test_interpolation_and_board_precedence(self):
        date=self.fixture()
        pred=dict(player='Good',market='player_points',mean=20,team='H')
        survival=lambda x: 1/(1+math.exp((x-20)/5))
        with app.db() as c:
            for side in ('over','under'):
                app.add_quote(c,'g','nba','Book','PROP:player_points',side,20.5,-110,'now','2099-01-01',1,'Good')
            c.execute('INSERT INTO dabble_lines(date,league,player,market,line,created_at) VALUES(?,?,?,?,?,?)',(date,'nba','Good','player_points',18.5,'now'))
        with patch('app_picks.predictions',return_value=[pred]),patch.object(app._reg,'prop_prob',side_effect=lambda e,m,l,p:survival(l)):
            l=next(l for l in ap.candidates(app,date) if l['player'])
            self.assertEqual(l['line'],18.5)
            self.assertIn('interpolated',l['line_source'])
            self.assertGreater(l['p_market'],.5)
            self.assertTrue(l['model_confirmed'])
        self.assertAlmostEqual(ap.interpolate(survival,20.5,.55,20.5),.55,places=6)
        self.assertGreater(ap.interpolate(survival,20.5,.55,18.5),.55)

    def test_rules_and_probability_filter(self):
        self.assertFalse(ap.valid([self.leg(i,event_id='same') for i in range(4)],True))
        with patch.dict(os.environ,{'PICKS_MAX_PER_GAME':'4'}):
            self.assertTrue(ap.valid([self.leg(i,event_id='same') for i in range(4)],True))
        self.assertFalse(ap.valid([self.leg(0),self.leg(1,player='P0')],True))
        self.assertFalse(ap.valid([self.leg(0,team='A'),self.leg(1,team='A')],True,True))
        for stat in ('player_reception_yds','player_receptions'):
            self.assertFalse(ap.valid([self.leg(0,team='A',market='PROP:player_pass_yds'),self.leg(1,team='A',market='PROP:'+stat)],True))
        self.assertEqual(ap.select_legs([self.leg(0,p=.98),self.leg(1,p=.02)],2,True),[])

    def test_all_sizes_cap_growth_and_cache(self):
        tables=picks.load_dabble_payouts()
        self.assertFalse(picks.DABBLE_PAYOUTS_ARE_PLACEHOLDERS)
        self.assertEqual(set(tables['all_in']),set(range(2,13)))
        self.assertEqual(set(tables['hedge']),set(range(3,17)))
        legs=[self.leg(i) for i in range(16)]
        joint=dict(p_joint=.01,p_independent=.01,miss_count_dist=[.01]+[0]*15+[.99],se=.001)
        r=picks.entry_ev(legs,'Dabble',10,'hedge',joint,500)
        self.assertEqual(r['payouts'][0],5000)
        self.assertEqual(r['expected_return'],500)
        self.assertAlmostEqual(r['log_growth'],.01*math.log(1+10/500*4999)+.99*math.log(.98))
        ap._joint_cache.clear()
        with patch('picks.joint_prob',return_value=joint) as sim:
            ap.cached_joint(legs,5,4000);ap.cached_joint(legs,5,4000)
            self.assertEqual(sim.call_count,1)
            ap.cached_joint(legs,10,4000);ap.cached_joint(legs,5,20000)
            self.assertEqual(sim.call_count,3)
        with app.db() as c:
            for l in legs:
                for side in ('over','under'):
                    app.add_quote(c,l['event_id'],'nba','Dabble',l['market'],side,l['line'],100,'2026-01-01T00:00:00+00:00','2099-01-01T00:00:00+00:00',1,l['player'])
        with patch('app_picks.candidates',return_value=legs),patch('app_picks.table',return_value=''),patch('app_picks.ticket',return_value='ticket'):
            page=ap.view(app,{'details':['1']})
        self.assertIn('Recommended:',page)
        self.assertIn('Log growth',page)
        ap._render_cache.clear()
        ap._candidate_cache.clear()
        ap._enriched_cache.clear()
        with patch('app_picks.candidates',return_value=legs),patch('app_picks.table',return_value=''),patch('app_picks.ticket',return_value='ticket'),patch('app_picks.optimize',return_value=(legs,r)):
            guarded=ap.view(app,{'details':['1']})
        self.assertNotIn('Recommended:',guarded)
        self.assertIn('implausible — check pricing',guarded)
        for size in range(3,17): self.assertIn(f'<td>{size}</td>',page)

    def test_lock_preserves_stake_and_rejects_no_line_legs(self):
        legs=[dict(self.leg(i),start_utc='2099-01-01T00:00:00+00:00') for i in range(2)]
        with app.db() as c:
            for l in legs:
                for side in ('over','under'):
                    app.add_quote(c,l['event_id'],'nba','Dabble',l['market'],side,l['line'],100,'2026-01-01T00:00:00+00:00',l['start_utc'],1,l['player'])
        req=dict(book='Dabble',mode='all_in',legs=legs,stake=12.5)
        with patch('app_picks.candidates',return_value=legs),patch('app_picks.venue_pool',return_value=[]):
            ap.lock(app,{'ticket':[json.dumps(req)]})
        with app.db() as c:
            self.assertEqual(c.execute('SELECT stake FROM tickets').fetchone()[0],12.5)
        for leg in legs: leg['playable']=False
        with patch('app_picks.candidates',return_value=legs),patch('app_picks.venue_pool',return_value=[]):
            with self.assertRaisesRegex(ValueError,'Market line'):
                ap.lock(app,{'ticket':[json.dumps(req)]})

    def test_formatting_liquidity_rollover(self):
        self.assertEqual(ap.leg_name(self.leg(0,market='PROP:player_threes')),'P0 — 3-Pointers Over 10.5')
        self.assertEqual(ap.signed_pct(.482),'+48.2%')
        self.assertIn('wide spread',ap.liquidity(dict(book='Kalshi',spread=.05,volume=99)))
        self.assertIn('thin',ap.liquidity(dict(book='Kalshi',spread=.05,volume=99)))
        self.assertIn('overflow-x:auto',ap.comparison_table([]))
        roll=picks.rollover_plan(5,[dict(p_joint=.5,decimal=2)],sims=10)
        html=ap.roll_table(roll,1)
        self.assertNotIn('<pre>',html)
        self.assertIn('P(bust)',html)
        self.assertIn('$',html)

    def test_kalshi_refresh_stores_spread_and_volume(self):
        from datetime import datetime, timezone
        now=datetime.now(timezone.utc).isoformat()
        today=datetime.now(app.PT).date()
        start=datetime.combine(today,datetime.min.time()).replace(hour=12,tzinfo=app.PT).astimezone(timezone.utc).isoformat()
        token=today.strftime('%y%b%d').upper()
        with app.db() as c:
            c.execute("INSERT INTO events(event_id,league,start_utc,home,away,completed) VALUES('k','nba',?,'Home','Away',0)",(start,))
        market=dict(status='active',yes_sub_title='Home',yes_ask_dollars='.60',yes_bid_dollars='.52',no_ask_dollars='.48',no_bid_dollars='.40',volume=42)
        data=dict(events=[dict(event_ticker='KXNBA-'+token+'AWAYHOME',title='Away at Home',markets=[market])])
        with patch('app.fetch',return_value=(data,1,now)):
            app.refresh_kalshi('nba',True)
        with app.db() as c:
            q=c.execute("SELECT * FROM quotes WHERE event_id='k' AND market='ML'").fetchone()
            self.assertAlmostEqual(q['spread'],.08)
            self.assertEqual(q['volume'],42)
        self.assertIn('wide spread',ap.liquidity(dict(q)))
        self.assertIn('thin',ap.liquidity(dict(q)))
        self.assertEqual(app.kd({'yes_bid_dollars':'0'},'yes_bid'),0)
        self.assertEqual(app.kd({'no_bid':25},'no_bid'),.25)

    def test_ticket_title_stake_payouts_and_fewer_leg_message(self):
        date=self.fixture()
        ap._render_cache.clear()
        ap._candidate_cache.clear()
        ap._enriched_cache.clear()
        legs=[]
        for i in range(3):
            legs.append(dict(self.leg(i),start_utc='2099-01-01T00:00:00+00:00',game_label='A @ B',closed=False,p_model=.6,p_market=.55,ev=None,confidence='Low',source='blended',line_source='book line',q=None))
        result=picks.entry_ev(legs,'Dabble',5,'hedge',joint=picks.joint_prob(legs,sims=100))
        page=ap.ticket(app,legs,result,'Dabble','hedge',3)
        self.assertIn('Dabble HEDGE - 3 legs',page)
        self.assertIn('$12.50',page)
        unsafe=dict(result,ev=1.01,recommended_eligible=False)
        with patch('edge_log.log_ticket'):
            warning=ap.ticket(app,legs,unsafe,'Dabble','hedge',3)
        self.assertIn('color:#ff3333',warning)
        self.assertIn('implausible — check pricing',warning)
        self.assertNotIn('Suggested forecast',warning)
        self.assertIn('implausible — check pricing',ap.comparison_table([(3,'hedge',unsafe)]))
        self.assertIn('P0 — Points Over 10.5',page)
        with app.db() as c:
            for l in legs:
                for side in ('over','under'):
                    app.add_quote(c,l['event_id'],'nba','Dabble',l['market'],side,l['line'],100,'2026-01-01T00:00:00+00:00','2099-01-01T00:00:00+00:00',1,l['player'])
        with patch('app_picks.candidates',return_value=legs),patch('app_picks.table',return_value=''):
            page=ap.view(app,{'date':[date],'details':['1']})
        self.assertIn('play fewer legs rather than padding with ~52% legs',page)
        self.assertIn('<td>16</td><td>hedge</td><td>Need lines</td>',page)
        self.assertNotIn('return_distribution',page)

    def test_news_changes_throttle_and_views(self):
        def response(status):
            return dict(injuries=[dict(displayName='Team',injuries=[dict(athlete=dict(displayName='Player'),status=status,shortComment='Detail')])]),1,'2026-10-20T12:00:00+00:00'
        with patch('app.fetch',return_value=response('Out')) as fetch:
            app.poll_news();app.poll_news()
            self.assertEqual(fetch.call_count,3)
            self.assertIn('/basketball/nba/injuries',fetch.call_args_list[0].args[0])
            with app.db() as c: c.execute("DELETE FROM meta WHERE k='last_news_poll'")
            app.poll_news()
            with app.db() as c:
                self.assertEqual(c.execute('SELECT count(*) FROM news_log').fetchone()[0],3)
                c.execute("DELETE FROM meta WHERE k='last_news_poll'")
            fetch.return_value=response('Questionable');app.poll_news()
            with app.db() as c: self.assertEqual(c.execute('SELECT count(*) FROM news_log').fetchone()[0],6)
        with patch('app.fetch',side_effect=AssertionError('No page fetch')):
            self.assertIn('News log — when status changes were first seen',ap.view(app,{'view':['edges']}))
            self.assertIn('Questionable',ap.lab(app))
        with app.db() as c:
            cols={r[1] for r in c.execute('PRAGMA table_info(quotes)')}
            self.assertTrue({'spread','volume'}<=cols)

if __name__=='__main__': unittest.main()
