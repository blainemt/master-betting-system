"""Per-sport Props 50 / All 100 lists: sources, pricing, ladders, gap flag, freezing, grading, page. Offline."""
import copy, io, json, os, tempfile, unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import app, daily_top50 as d, top_lists as t


def books(main=-3.5, sel='home', opp='away', market='SPREAD', at='2026-01-01T00:00:00+00:00'):
    out = []
    for b in ('FanDuel', 'BetMGM', 'BetRivers'):
        out += [dict(book=b, price=-110, line=main, selection=sel, captured_at=at), dict(book=b, price=-110, line=-main if market == 'SPREAD' else main, selection=opp, captured_at=at)]
    return json.dumps(out)


def pmf_mean(mu, n=60):
    import math
    return [math.exp(-mu) * mu ** k / math.factorial(k) for k in range(n)]


PRED = {'nba': {'model_version': 'nba-test', 'generated': '2026-01-01T00:00', 'players': {
    'p1': dict(display='P1', injury_status='Not listed', markets={'player_points': dict(family='glm', mean=17.0, pmf=pmf_mean(17.0))}),
    'p3': dict(display='P3', injury_status='Not listed', markets={'player_points': dict(family='glm', mean=12.0, pmf=pmf_mean(12.0))}),
    'p9': dict(display='P9', injury_status='Not listed', markets={'player_points': dict(family='glm', mean=10.0, pmf=pmf_mean(10.0))}),
    'pout': dict(display='POUT', injury_status='Out', markets={'player_points': dict(family='glm', mean=0.0, pmf=[1.0])}),
    'pcold': dict(display='PCOLD', injury_status='Not listed', cold_start=True, markets={'player_points': dict(family='glm', mean=4.0, pmf=pmf_mean(4.0))})}},
    'games': {'games': [dict(league='NBA', home='Home', away='Away', home_abbr='HOM', away_abbr='AWY', p_home_win=0.6, model='glm', features_asof='2026-05-03')]}}


class TopListTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.now = datetime.now(timezone.utc)
        self.pred = copy.deepcopy(PRED)
        self.pred['nba']['generated'] = (self.now - timedelta(minutes=10)).isoformat()
        for player in self.pred['nba']['players'].values():
            player.update(team='AWY', event_id='g1')
        # Quote/name tests use their own injury evidence, independent of live feeds.
        self.p = [patch.object(app, 'DB', self.tmp.name + '/m.db'), patch.dict(os.environ, {'MB_DATA_DIR': self.tmp.name, 'MB_SNAPSHOT_DB': self.tmp.name + '/snapshots.db'}), patch('app.fetch', side_effect=AssertionError('network')),
                  patch('models.v2.runtime._load', side_effect=lambda lg, date: self.pred.get(lg)), patch('top_lists.snap_db', return_value=None),
                  patch('engine.tail_runtime._load', return_value=None)]  # raw ranking here; calibrated path tested in test_tail_runtime_ranking
        for x in self.p: x.start()
        app.init()
        self.start = (self.now + timedelta(minutes=30)).isoformat()
        self.date = datetime.fromisoformat(self.start).astimezone(d.PT).date().isoformat()
        with app.db() as c:
            for eid, lg in (('g1', 'nba'), ('h1', 'nhl')):
                c.execute('INSERT INTO events(event_id,league,start_utc,home,away,home_abbr,away_abbr,state,updated_at) VALUES(?,?,?,?,?,?,?,?,?)', (eid, lg, self.start, 'Home', 'Away', 'HOM', 'AWY', 'pre', self.now.isoformat()))

    def tearDown(self):
        for x in self.p: x.stop()
        self.tmp.cleanup()

    def add(self, **k):
        r = dict(event_id='g1', league='nba', player='P1', market='PROP:player_points', selection='under', line=20.5, venue='Dabble', venue_price=110, venue_implied=.5,
                 model_prob=.7, fair_prob=.6, blended_prob=.65, flags='[]', ranking_source='scheduled_pregame', shown_at=(self.now - timedelta(minutes=5)).isoformat(),
                 start_utc=self.start, n_books=3, confidence='Medium', book_prices_json=json.dumps([dict(book='FanDuel', price=-140, line=20.5, selection='under')]))
        r.update(k)
        with app.db() as c:
            c.execute(f"INSERT INTO pick_log({','.join(r)}) VALUES({','.join('?' * len(r))})", tuple(r.values()))
            if r.get('venue_price') is not None:
                c.execute('INSERT INTO quotes(event_id,league,book,market,selection,line,price,fetched_at,player) VALUES(?,?,?,?,?,?,?,?,?)', (r['event_id'], r['league'], r['venue'], r['market'], r['selection'], r['line'], r['venue_price'], r['shown_at'], r.get('player')))
                if r['venue'] == 'Dabble' and r['venue_price'] == 110:
                    c.execute('INSERT INTO quotes(event_id,league,book,market,selection,line,price,fetched_at,player) VALUES(?,?,?,?,?,?,?,?,?)', (r['event_id'], r['league'], 'Dabble', r['market'], 'over' if r['selection'] == 'under' else 'under', r['line'], -110, r['shown_at'], r.get('player')))

    def game(self, **k):
        base = dict(player=None, market='SPREAD', selection='home', line=-3.5, venue='Kalshi', venue_price=.5, venue_implied=.5175, model_prob=None, fair_prob=None, blended_prob=.5,
                    book_prices_json=books())
        base.update(k); self.add(**base)

    def build(self, kind='all100', sport='nba'):
        with app.db() as c: return t.build(c, self.date, sport, kind)

    def test_kalshi_capture_time_rendered(self):
        self.game(venue_price=.39)
        data = self.build()
        row = (data['rows'] + data['market_only'])[0]
        at = (self.now - timedelta(minutes=5)).astimezone(d.PT).strftime('%-I:%M %p PT')
        self.assertEqual(t.venue_text(row), 'Kalshi 39¢ · ' + at)
        self.assertIn('Kalshi 39¢ · ' + at, t.to_md(data))

    def test_props50_is_dabble_props_only_with_gap_and_check(self):
        self.add()
        self.add(player='P2', venue='Bovada', venue_price=-150)
        self.game(fair_prob=.5)
        self.add(player='P3', blended_prob=.80, model_prob=.85)
        self.add(player='POUT'); self.add(player='PCOLD'); self.add(player='PNOMODEL')
        data = self.build('props50'); rows = data['rows']
        from scipy.stats import poisson
        self.assertEqual([r['who'] for r in rows], ['P3', 'P1'])
        self.assertAlmostEqual(rows[0]['hit_prob'], poisson.cdf(20, 12.0))          # our pmf, not the blended/market number
        self.assertAlmostEqual(rows[1]['hit_prob'], poisson.cdf(20, 17.0))
        self.assertEqual(rows[1]['market_prob'], .6); self.assertEqual(rows[1]['market_source'], 'no-vig consensus')
        self.assertTrue(rows[0]['model_version'].startswith('nba-test:glm'))
        be = t.dabble_break_even(); self.assertAlmostEqual(be, 3**-.5)  # default = 2-pick All-In (US 3x)
        self.assertIn('Dabble 2-pick All-In (57.7%)', rows[1]['styles'])
        self.assertAlmostEqual(rows[1]['break_even'], be); self.assertAlmostEqual(rows[1]['gap'], rows[1]['hit_prob'] - be)
        self.assertTrue(rows[0]['check']); self.assertIn('Model 95%+', rows[0]['styles'])
        self.assertEqual(data['excluded'].get('player listed Out in projection (prop would void, not win)'), 1)
        self.assertEqual({r['who'] for r in data['market_only']}, {'PCOLD', 'PNOMODEL'})   # unranked, never mixed into the ranking
        self.assertEqual([r['who'] for r in t.sort_rows(rows, 'gap')], ['P3', 'P1'])

    def test_tail_runtime_ranking(self):
        cal = {'markets': {'nba|player_points': {'book_strike': {'method': 'beta', 'coef': [1.0, 1.0, -1.0]}}}}
        with patch('engine.tail_runtime._load', side_effect=lambda n: cal if n == 'tail_calibrator.json' else {'table': {'Questionable': {'n': 100, 'played': 70, 'p_play': .7}}}):
            self.add(player='P3', blended_prob=.80, model_prob=.85)
            r = self.build('props50')['rows'][0]
        from scipy.stats import poisson
        raw = poisson.cdf(20, 12.0)
        self.assertAlmostEqual(r['raw_model_prob'], raw)                     # raw kept
        self.assertEqual(r['calibration'], 'book_strike')
        import math
        po = 1 - raw; self.assertAlmostEqual(r['p_if_plays'], 1 - 1 / (1 + math.exp(-(math.log(po) - math.log(1 - po) - 1))))
        self.assertAlmostEqual(r['hit_prob'], r['p_if_plays'] * r['play_prob'])
        md = t.to_md(dict(self.build('props50'), rows=[r]))
        self.assertIn('| Model % |', md)
        self.assertIn(f"{r['hit_prob']:.1%}", md)
        self.assertNotIn('Our model prob', md)
        self.assertNotIn('raw_model_prob', md)

    def test_unpriced_dabble_is_dropped(self):
        self.add(venue_price=None, venue_implied=None)
        self.assertEqual(self.build('props50')['rows'], [])
        self.assertEqual(self.build('all100')['rows'], [])
        self.assertIsNone(t.price_leg(dict(venue='Dabble'))[0])

    def test_stale_dabble_is_dropped(self):
        self.add(shown_at=(self.now-timedelta(hours=3)).isoformat())
        self.assertEqual(self.build('props50')['rows'], [])

    def test_latest_dabble_strike_must_match(self):
        self.add()
        with app.db() as c:
            c.execute("INSERT INTO quotes(event_id,book,market,selection,line,price,fetched_at,player) VALUES('g1','Dabble','PROP:player_points','under',18.5,-110,?,'P1')", (self.now.isoformat(),))
        self.assertEqual(self.build('props50')['rows'], [])

    def test_voids_are_append_only_and_override_old_grades(self):
        from scripts.void_stale_list_rows import void_rows
        self.add()
        with app.db() as c:
            data = t.build(c, self.date, 'nba', 'props50')
            sid, _, _ = d.freeze(c, data)
            before = c.execute('SELECT rows_json FROM list_snapshots WHERE id=?', (sid,)).fetchone()[0]
            c.execute('INSERT INTO list_grades VALUES(?,?,?,?)', (sid, 0, 'win', self.now.isoformat()))
            c.execute("INSERT INTO quotes(event_id,book,market,selection,line,price,fetched_at,player) VALUES('g1','Dabble','PROP:player_points','under',18.5,-110,?,'P1')", (self.now.isoformat(),))
            self.assertEqual(sum(void_rows(c, self.date).values()), 1)
            self.assertEqual(sum(void_rows(c, self.date).values()), 0)
            self.assertEqual(d.grades(c, sid), {0: 'void'})
            self.assertEqual(d.scorecard(c, data['tag'])['graded'], 0)
            self.assertEqual(t.model_calibration(c)['legs'], 0)
            self.assertEqual(c.execute('SELECT rows_json FROM list_snapshots WHERE id=?', (sid,)).fetchone()[0], before)
            self.assertEqual(c.execute('SELECT result FROM list_grades WHERE snapshot_id=?', (sid,)).fetchone()[0], 'win')

    def test_first_name_variant(self):
        self.add(player='Alex Sarr')
        with app.db() as c:
            c.execute("UPDATE quotes SET player='Alexandre Sarr'")
        with patch('top_lists.model_prob', return_value=dict(prob=.7, version='test', note='test')):
            row = self.build('props50')['rows'][0]
        self.assertIn('PT', t.venue_text(row))

    def test_kalshi_props_yes_only(self):
        self.add(venue='Kalshi', venue_price=.4, selection='under', line=24.5)
        self.assertEqual(self.build()['rows'], [])
        self.add(venue='Kalshi', venue_price=.4, selection='over', line=24.5)
        row = self.build()['rows'][0]
        self.assertEqual(row['side_text'], '25+ (YES)')
        self.assertIn('25+ (YES)', t.to_md(self.build()))

    def test_dabble_adjusted_multiplier_pricing(self):
        for price, opposite, multiplier in [(120, -120, 1.1), (-120, 120, .9), (110, -110, 1.)]:
            be, _, _, source = t.price_leg(dict(venue='Dabble', venue_price=price,
                flags=json.dumps([json.dumps(dict(dabble_other_side=opposite))])))
            self.assertAlmostEqual(be, t.dabble_break_even()/multiplier)
            self.assertIn(f'{multiplier:g}x', source)
            if multiplier != 1: self.assertIn('inferred', source)
        self.assertIsNone(t.price_leg(dict(venue='Dabble', venue_price=-200))[0])

    def test_shielded_row_cannot_have_positive_gap(self):
        self.add(venue_price=-200, flags=json.dumps([json.dumps(dict(leg_multiplier=.6))]))
        with patch('top_lists.model_prob', return_value=dict(prob=.75, version='test', note='test probability')):
            row = self.build('props50')['rows'][0]
        self.assertEqual(row['hit_prob'], .75)
        self.assertLess(row['gap'], 0)

    def test_dabble_observed_shield_without_floor_flag(self):
        self.add(venue_price=-270, flags=json.dumps([json.dumps(dict(dabble_other_side=276))]))
        with patch('top_lists.model_prob', return_value=dict(prob=.85, version='test', note='test probability')):
            row = self.build('props50')['rows'][0]
        self.assertAlmostEqual(row['break_even'], 1/(2.1*t.dabble_break_even()))
        self.assertNotIn('Dabble floor value', row['styles'])

    def test_dabble_unknown_standard_partner_payout(self):
        be, venue, price, source = t.price_leg(dict(
            venue='Dabble', venue_price=-200, leg_multiplier=.8))
        self.assertIsNone(be)
        self.assertEqual(price, 'adjusted?')
        self.assertIn('no break-even', source)

    def test_all100_game_model_ladder_and_market_only(self):
        from statistics import NormalDist
        self.add()
        self.game(line=-3.5, venue_price=.5, fair_prob=.5, blended_prob=.5)
        self.game(line=6.5, venue_price=.80, venue_implied=.8112)
        self.game(line=10.5, venue_price=.03)                                                  # penny: excluded
        self.game(market='ML', line=None, venue_price=.6, venue_implied=.6168, model_prob=.7, fair_prob=.55, blended_prob=.62, book_prices_json='[]')
        self.game(market='TOTAL', selection='over', line=220.5, fair_prob=.5, book_prices_json=books(220.5, 'over', 'under', 'TOTAL'))  # no total model
        self.game(event_id='h1', league='nhl', line=-2.5, venue_price=.3, book_prices_json=books(-1.5))
        data = self.build('all100')
        by = {(r['market'], r['line']): r for r in data['rows']}
        # SBR-derived NBA games are market-only, including preexisting daily forecasts.
        self.assertFalse(any(r['kind'] == 'game' for r in data['rows']))
        market_rows = {(r['market'], r['selection']): r for r in data['market_only']}
        self.assertIn(('SPREAD', 'home'), market_rows)
        self.assertIn(('TOTAL', 'over'), market_rows)
        self.assertAlmostEqual(market_rows[('ML', 'home')]['market_prob'], .55)
        self.assertIsNone(market_rows[('ML', 'home')]['hit_prob'])
        self.assertEqual(data['excluded'].get('Kalshi contract priced outside 6¢–97¢'), 1)
        nhl = self.build('all100', 'nhl')
        self.assertEqual(nhl['rows'], []); self.assertEqual(len(nhl['market_only']), 1)

    def test_simulator_adapter_is_used_when_present(self):
        import types, sys, game_model
        sim = types.ModuleType('models.sim'); sim.probability = lambda *a: dict(prob=.77, version='sim-v0', note='sim')
        with patch.dict(sys.modules, {'models.sim': sim}):
            self.assertEqual(game_model.probability('nba', self.date, dict(home='Home', away='Away'), 'TOTAL', 'over', 220.5)['version'], 'sim-v0')

    def test_started_or_late_frozen_excluded(self):
        self.add(shown_at=(datetime.fromisoformat(self.start) + timedelta(minutes=1)).isoformat())
        self.assertEqual(self.build()['rows'], [])

    def test_freeze_tags_changes_grading_and_page(self):
        self.add(); self.game(line=6.5, venue_price=.80, venue_implied=.8112)
        with app.db() as c:
            data = t.build(c, self.date, 'nba', 'all100')
            sid, v, created = d.freeze(c, data)
            self.assertEqual((v, created), (1, True))
            self.assertEqual(c.execute('SELECT tag FROM list_snapshots WHERE id=?', (sid,)).fetchone()[0], 'list:top100_all:nba')
            d.freeze(c, t.build(c, self.date, 'nba', 'props50'))
        self.add(player='P9')
        with app.db() as c:
            v2 = t.build(c, self.date, 'nba', 'all100')
            self.assertEqual(d.freeze(c, v2)[1], 2)
            ch = t.changes(data['rows'], v2['rows'])
            self.assertEqual([r['who'] for r in ch['added']], ['P9'])
            c.execute('UPDATE events SET completed=1,home_score=100,away_score=90 WHERE event_id=?', ('g1',))
        with patch('app.box_stat', return_value=18.0): n = d.grade(app)
        self.assertEqual(n, 2)    # SBR game forecasts are unranked; one prop in each list
        with app.db() as c:
            s = d.scorecard(c, 'list:top100_all:nba'); self.assertEqual((s['wins'], s['graded']), (1, 1))
            cal = t.gap_calibration(c); self.assertFalse(any(b['proven'] for b in cal))
            mc = t.write_calibration(c, self.tmp.name)
        self.assertEqual(mc['legs'], 1)               # unique model-source legs (shared prop counted once)
        self.assertTrue(os.path.exists(os.path.join(self.tmp.name, 'list_model_calibration.md')))
        for r in data['rows']:
            for k in ('model_version', 'model_prob', 'market_prob', 'prob_source'): self.assertIn(k, r)
        for q in ('/top50?sport=nba&list=all100&date=' + self.date, '/top50?sport=nba&list=all100&sort=gap&style=Kalshi&date=' + self.date + '&v=2',
                  '/top50?sport=nba&list=props50&date=' + self.date, '/top50?list=legacy&date=' + self.date, '/top50?sport=mlb&date=' + self.date):
            h = object.__new__(app.H); h.path = q; h.wfile = io.BytesIO(); codes = []
            h.send_response = codes.append; h.send_header = lambda *a: None; h.end_headers = lambda: None
            h.do_GET(); body = h.wfile.getvalue().decode()
            self.assertEqual(codes, [200], q); self.assertIn('PAPER', body)
            if 'all100' in q:
                self.assertIn('Biggest gap', body); self.assertIn('Props 50', body); self.assertIn('NFL', body)
            if 'v=2' in q:
                self.assertIn('What changed since v1', body); self.assertIn('Market no-vig', body); self.assertIn('Model 95%+', body)

    def test_cli_per_sport(self):
        self.add()
        with patch('recorder.kalshi_refresh.refresh', return_value={'skipped': 'offline test'}), patch.object(d, 'ROOT', __import__('pathlib').Path(self.tmp.name)), patch('sys.stdout', new=io.StringIO()) as out:
            d.main(['--date', self.date, '--sport', 'nba', '--list', 'props50'])
        self.assertIn('list:top50_props:nba · 1 rows', out.getvalue())
        self.assertTrue(os.path.exists(os.path.join(self.tmp.name, 'data', 'lists', f'props50_nba_{self.date}.md')))


if __name__ == '__main__':
    unittest.main()
