"""Evidence presentation, snapshot deltas and offline handler coverage."""
import io
import json
import math
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import picks_view as pv
import app
import app_picks as ap


class PicksViewTests(unittest.TestCase):
    def leg(self, **kw):
        return dict(dict(id='a',event_id='g',league='nba',player='P',team='A',market='PROP:player_points',selection='over',line=20.5,p=.6,p_model=.6,p_market=.58,price_american=-110,book='Bovada',playable=True,started=False),**kw)

    def test_two_rankings_use_offered_price_and_overlap(self):
        high=self.leg(id='high',player='High',p=.8,p_model=.8,price_american=-500)
        value=self.leg(id='value',player='Value',p=.6,price_american=150)
        result=pv.rankings([high,value],12.5)
        self.assertEqual(result['most_likely'][0]['player'],'High')
        self.assertEqual(result['best_value'][0]['player'],'Value')
        self.assertAlmostEqual(result['best_value'][0]['ev_per_dollar'],.5)
        self.assertAlmostEqual(result['best_value'][0]['ev_stake'],6.25)
        self.assertTrue(all(l['in_both'] for l in result['most_likely']))

    def test_unsupported_never_ranked_even_if_fallback_probability(self):
        for kw in [dict(p_model=None,p_market=None),dict(degenerate=True),dict(model_degenerate=True)]:
            data=pv.rankings([self.leg(**kw)])
            self.assertEqual(data['best_value'],[])
            self.assertIsNone(data['unsupported'][0]['probability'])
            self.assertIn('unsupported',pv.render_rankings(data,{},5))

    def test_dabble_uses_payout_break_even_and_requires_standard(self):
        be=ap.edge_log.break_even(16,'hedge')
        l=self.leg(book='Dabble',dabble_standard=True,break_even=be,price_american=100)
        self.assertAlmostEqual(pv.evaluate(l)['ev_per_dollar'],.6/be-1)
        self.assertIsNone(pv.evaluate(dict(l,dabble_standard=False))['ev_per_dollar'])
        self.assertIsNone(pv.evaluate(dict(l,break_even=None))['ev_per_dollar'])

    def test_real_reasons_and_escaped_detail(self):
        l=self.leg(player='<script>',p_model=.8,p_market=.55,sample_size=4,injury_status='Questionable',projection_margin=3)
        good,bad,failure=pv.reasons(l)
        self.assertLessEqual(len(good),3);self.assertLessEqual(len(bad),3)
        self.assertIn('Questionable',failure)
        rendered=pv.render_rankings(pv.rankings([l]),{},5)
        self.assertNotIn('<script>',rendered)
        self.assertIn('no alt lines from feeds',rendered)
        self.assertIn('$5.00',rendered)
        self.assertIn('missing',rendered)

    def test_drawer_cached_price_history_stages(self):
        for movement,closed in [
            ('Opening: -110 / 20.5 → Current: missing',False),
            ('Opening: -110 / 20.5 → Current: -120 / 21.5',False),
            ('Opening: -110 / 20.5 → Current: -120 / 21.5 → Closing: -120 / 21.5',True),
            ('Opening: -110 / 20.5 → Current: missing → Closing: missing',True),
        ]:
            with self.subTest(movement=movement):
                html=pv.render_rankings(pv.rankings([self.leg(movement=movement,closed=closed)]),{},5)
                self.assertEqual(html.count('<h4>Price history</h4><p>'+movement+'</p>'),2)
                self.assertIn('<template id="pick-most_likely-1">',html)
        html=pv.render_rankings(pv.rankings([self.leg(closed=True)]),{},5)
        self.assertIn('Opening: missing → Current: missing → Closing: missing',html)
        html=pv.render_rankings(pv.rankings([self.leg(movement='<script>')]),{},5)
        self.assertIn('&lt;script&gt;',html)
        self.assertNotIn('<script>',html)

    def test_alternates_recompute_and_mark_contributions(self):
        main=self.leg(p=.6)
        alt=self.leg(line=18.5,p=.7,price_american=-120)
        row=pv.alternatives(main,[main,alt])[0]
        self.assertAlmostEqual(row['ev_per_dollar'],.7*(1+100/120)-1)
        self.assertTrue(row['single_better']);self.assertTrue(row['ticket_better'])
        self.assertIsNone(pv.alternatives(main,[dict(alt,p_model=None,p_market=None)])[0]['probability'])

    def test_changes_use_latest_distinct_fetch_and_event_team_scope(self):
        events=[dict(league='nba',event_id='g',home_abbr='A',away_abbr='B')]
        base=dict(source='feed',league='nba',event_id='g',market='points',player='P',selection='over',price=-110)
        lines=[dict(base,line=20.5,fetched_at='2026-10-21T18:00:00Z'),dict(base,line=21.5,fetched_at='2026-10-21T19:00:00Z'),dict(base,line=22.5,fetched_at='2026-10-21T20:00:00Z'),dict(base,event_id='other',line=99,fetched_at='2026-10-21T21:00:00Z')]
        injuries=[dict(source='official',league='nba',team=team,player='P',status=status,fetched_at=stamp) for team in ('A','Z') for status,stamp in [('Available','2026-10-21T18:00:00Z'),('Out','2026-10-21T20:00:00Z')]]
        d=pv.changes(lines,injuries,events)
        self.assertEqual(d['count'],2)
        self.assertEqual(d['lines'][0]['old']['line'],21.5)
        self.assertEqual(d['injuries'][0]['team'],'A')
        self.assertIn('01:00 PM PT',d['lines'][0]['time_pt'])
        self.assertEqual(pv.pt('2026-01-21T20:00:00Z'),'2026-01-21 12:00 PM PT')

    def test_shared_risks_replacements_and_exposure(self):
        a=self.leg();b=self.leg(id='b',player='Q',p=.55)
        other=self.leg(id='c',player='R',event_id='other',p=.59)
        reports,exposure=pv.ticket_analysis([('Lock',[a,b]),('Core',[a,b])],[a,b,other],5)
        self.assertEqual(exposure[0]['dollars'],10)
        self.assertEqual(exposure[0]['count'],2)
        self.assertEqual(reports[0]['weakest'][0]['player'],'Q')
        self.assertEqual(reports[0]['replacements'][0][1][0]['event_id'],'other')
        self.assertIn('P:',reports[0]['failure'])
        s=reports[0]['sensitivity']
        self.assertAlmostEqual(s['independence'],.33)
        self.assertGreater(s['0.25'],s['independence'])
        html=pv.render_tickets([('Lock',[a,b]),('Core',[a,b])],[other],5)
        for literal in ('not validated','Shared risk','Weakest legs:','What must happen to win (all-hit):','Plausible failure scenario:','Replacement candidates','Cross-ticket repeated exposure','not independent','Paper EV at stake'):
            self.assertIn(literal,html)

    def test_independent_joint_exact_distribution(self):
        j=pv.independent_joint([self.leg(p=.6),self.leg(p=.7)])
        self.assertAlmostEqual(j['p_joint'],.42)
        self.assertAlmostEqual(sum(j['miss_count_dist']),1)

    def test_handlers_empty_db_and_missing_snapshots_no_network(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(app,'DB',directory+'/main.db'), patch.dict(os.environ,{'MB_SNAPSHOT_DB':directory+'/absent.db'}), patch('app.fetch',side_effect=AssertionError('network forbidden')), patch('app.refresh_oddsapi',side_effect=AssertionError('network forbidden')):
            app.init();ap._render_cache.clear()
            for path in ['/picks?date=2026-10-21&league=nba','/api/picks?rankings=1&date=2026-10-21&league=nba','/picks?date=2026-10-21&league=nba&tickets=1']:
                h=object.__new__(app.H);h.path=path;h.wfile=io.BytesIO();codes=[];h.send_response=codes.append;h.send_header=lambda *a:None;h.end_headers=lambda:None
                h.do_GET();self.assertEqual(codes,[200]);body=h.wfile.getvalue().decode()
                if path.startswith('/api'):
                    self.assertEqual(json.loads(body)['best_value'],[])
                    self.assertEqual(json.loads(body)['evidence']['status'], pv.PAPER_STATUS)
                else:
                    for text in ['Most likely to hit','Best value at offered price','What changed since last update','Snapshots missing or empty']:
                        self.assertIn(text,body)
                if 'tickets=1' in path:
                    self.assertIn('Ticket dependencies and failure scenarios',body)
            self.assertFalse(os.path.exists(directory+'/absent.db'))

    def test_market_filter(self):
        self.assertEqual(ap.filter_view_legs([self.leg()],{'market':['player_rebounds']}),[])
        self.assertEqual(len(ap.filter_view_legs([self.leg()],{'market':['player_points']})),1)

    def test_injury_normal_status_requires_checked_source(self):
        for status in ('Not listed','active','available','healthy','none',''):
            good,bad,_=pv.reasons(self.leg(injury_status=status,injury_checked=True))
            self.assertIn('Not on injury report',good)
            self.assertFalse(any('Recorded injury' in x for x in bad))
            good,bad,_=pv.reasons(self.leg(injury_status=status))
            self.assertIn('Injury status missing',bad)
        for status in ('Questionable','Doubtful','Out','Probable','GTD','Day-To-Day'):
            self.assertIn('Recorded injury status: '+status,pv.reasons(self.leg(injury_status=status))[1])

    def test_rankings_share_playability_model_and_top_rules(self):
        model=self.leg()
        market=self.leg(player='Market',p_model=None,p=.9)
        blocked=[self.leg(player='Started',started=True),self.leg(player='Unplayable',playable=False)]
        for key in ('most_likely','best_value'):
            self.assertEqual([l['player'] for l in pv.rankings([model,market]+blocked)[key]],['P'])
            rows=pv.rankings([model,market]+blocked,top=1,include_market_only=True)[key]
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['player'],'Market')
            self.assertTrue(rows[0]['market_only'])

    def test_small_lock_ignores_edge_large_fallback_marks_below(self):
        pool=[self.leg(id=str(i),player=str(i),event_id=str(i//2),team=str(i%2),p=.8-i*.01,rel_edge=.01,dabble_standard=True) for i in range(16)]
        lock=ap.analysis_build(pool,2,'Dabble',.08,lock=True)
        self.assertEqual([l['player'] for l in lock],['0','1'])
        for size in (10,12,16):
            built=ap.analysis_build(pool,size,'Dabble',.08,fallback=True)
            self.assertEqual(len(built),size)
            self.assertTrue(ap.valid(built,True,True))
            self.assertTrue(all(l['below_edge_threshold'] for l in built))
        self.assertEqual(ap.analysis_build(pool[:9],10,'Dabble',.08,fallback=True),[])
        self.assertEqual(ap.analysis_build([dict(l,p_model=None) for l in pool],10,'Dabble',.08,fallback=True),[])

    def test_changes_skip_repeated_quotes_and_cap_rendered_rows(self):
        events=[dict(league='nba',event_id='g')]
        lines=[]
        for i in range(45):
            for price,stamp in [(-110,'18'),(-120,'19'),(-120,'20')]:
                lines.append(dict(source='app quote history: Book',league='nba',event_id='g',market='PROP:player_points',player=str(i),selection='over',line=20.5,price=price,fetched_at=f'2026-10-21T{stamp}:00:00Z'))
        data=pv.changes(lines,[],events)
        self.assertEqual(data['count'],45)
        self.assertEqual(data['lines'][0]['old']['price'],-110)
        html=pv.render_changes(data)
        self.assertEqual(html.count('app quote history: Book'),40)
        self.assertIn('none recorded',html)

    def test_readable_dependencies_and_pipeline_evidence(self):
        a=self.leg(game_label='AWAY @ HOME',angles=['Rest advantage'],signals={'usage':.25},minutes_trend=3,agree_books=3,n_books=4)
        b=dict(a,player='Q',id='b')
        text='; '.join(pv.dependency_text(k,rows) for k,rows in pv.dependencies([a,b]))
        self.assertIn('Same game: AWAY @ HOME (2 legs)',text)
        self.assertIn('Shared over direction in AWAY @ HOME',text)
        self.assertIn('Teammates on A sharing Points',text)
        self.assertIn('Points + Assists',pv.condition(dict(a,market='PROP:player_points_assists')))
        good,_,_=pv.reasons(a)
        self.assertTrue(any('Rest advantage' in x for x in good))
        self.assertTrue(any('3 of 4' in x for x in good))

    def test_app_quote_and_news_history_without_recorder(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(app,'DB',directory+'/main.db'), patch.dict(os.environ,{'MB_SNAPSHOT_DB':directory+'/absent.db'}):
            app.init()
            with app.db() as c:
                c.execute("INSERT INTO events(event_id,league,start_utc,home,away,home_abbr,away_abbr) VALUES('g','nba','2026-10-22T02:00:00Z','Home','Away','A','B')")
                for i,(price,status) in enumerate([(-110,'Available'),(-120,'Questionable')]):
                    stamp=f'2026-10-21T{18+i}:00:00Z'
                    c.execute("INSERT INTO quotes(event_id,league,book,market,selection,line,price,fetched_at,player,receipt_id) VALUES('g','nba','Book','PROP:player_points','over',20.5,?,?, 'P',?)",(price,stamp,i))
                    c.execute("INSERT INTO news_log(league,source,team,player,status,first_seen) VALUES('nba','news','A','P',?,?)",(status,stamp))
            data=ap.snapshot_changes(app,'2026-10-21','nba')
            self.assertEqual(data['count'],2)
            self.assertEqual(data['lines'][0]['source'],'app quote history: Book')
            self.assertEqual(data['injuries'][0]['old']['status'],'Available')
            self.assertFalse(data['missing'])

class ClosingEvidenceTests(unittest.TestCase):
    def test_fixture_fields_ci_mapping_and_escaping(self):
        fixture = {'fdr': {'tests': 277, 'winners': []}, 'caveat': '<blind>', 'sports': {}}
        for sport, markets in {'nba': ['player_points','player_rebounds','player_assists','player_threes'], 'nfl': ['player_reception_yds','player_receptions','player_rush_yds'], 'nhl': ['player_points','player_shots_on_goal']}.items():
            fixture['sports'][sport] = {'markets': {m: {'market': {'games': 12, 'brier': .24}, 'model': {'brier': .26}, 'model_matched_market': {'brier': .99}, 'paper': {'roi': .99}, 'post_selection_temporal': {'paper': {'roi': -.033, 'wilson95': [.4,.6], 'break_even': .5}, 'edge5': {'roi': -.037}}} for m in markets}, 'tests': [{'market': m, 'name': 'production family vs closing market', 'bh_pass_05': False} for m in markets], 'untestable': ['<injury>']}
        with tempfile.TemporaryDirectory() as d, patch.object(pv, 'EVIDENCE_PATH', d+'/report.json'):
            path = pv.Path(pv.EVIDENCE_PATH)
            path.write_text(json.dumps(fixture))
            e = pv.closing_evidence()
            self.assertEqual(len(e['markets']),9)
            self.assertAlmostEqual(e['markets'][0]['paper_roi_ci95_approx'][0],-.2)
            html = pv.render_evidence()
            for text in ['0 of 277', '0.2400', '0.2600', '-3.3%', '-3.7%', '-20.0% to 20.0%', '&lt;blind&gt;', '&lt;injury&gt;']:
                self.assertIn(text, html)
            for sport, data in fixture['sports'].items():
                for market in data['markets']:
                    leg = PicksViewTests().leg(league=sport,market='PROP:'+market)
                    r = pv.rankings([leg])
                    self.assertIn('edge not demonstrated (model Brier 0.2600 vs market 0.2400)', r['most_likely'][0]['evidence_status'])
                    self.assertIn(pv.PAPER_STATUS, pv.render_rankings(r,{},5))
                    self.assertIn(pv.PAPER_STATUS, pv.render_tickets([('Test',[leg])],[],5))
            self.assertIn('not tested vs closing lines',pv.leg_evidence({'league':'mlb','market':'player_points'}))
            # Same path changes are noticed, including disappearance; no stale success banner.
            fixture['fdr']['tests'] = 278
            path.write_text(json.dumps(fixture))
            self.assertIn('0 of 278',pv.closing_evidence()['banner'])
            path.unlink()
            self.assertIn('Evidence status unknown: no closing-line report found',pv.render_evidence())
            self.assertIn(pv.PAPER_STATUS,pv.evaluate(PicksViewTests().leg())['evidence_status'])
