"""paper:gap_scan: sharp fair at exact strike vs venue break-even (PREREG_GAP_SCAN.md). Offline."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

import app
import gap_scan as g
from feeds import parsers
from models.harness import norm_name

NOW = datetime(2026, 10, 21, 20, 0, tzinfo=timezone.utc)
START = (NOW + timedelta(hours=3)).isoformat()


def q(book, sel, line, price, market='PROP:player_points', player='Good Player', at=None, ask=None, ask_size=None, eid='g1', qid=1):
    return dict(book=book, league='nba', event_id=eid, market=market, player=player, pnorm=norm_name(player or ''), selection=sel, line=line,
                price=price, ask=ask, ask_size=ask_size, fetched_at=(at or NOW - timedelta(minutes=10)).isoformat(), origin='test', quote_id=qid)


def data(quotes, news=(), start=START):
    return dict(events={'g1': dict(event_id='g1', league='nba', start_utc=start, home='Home', away='Away', home_abbr='HOM', away_abbr='AWY')},
                quotes=list(quotes), news=list(news))


class MathTests(unittest.TestCase):
    def test_devig_and_break_even(self):
        self.assertAlmostEqual(g.power_devig(-110, -110), .5, places=6)
        self.assertGreater(g.power_devig(-150, 130), .55)
        self.assertAlmostEqual(g.kalshi_break_even(.5), .5175)
        self.assertEqual([g.gap_bucket(x) for x in (.05, .12, .25, .4)], ['[5,10)', '[10,20)', '[20,30)', '30+'])
        self.assertEqual(g.age_bucket(5), '<15m'); self.assertEqual(g.age_bucket(200), '3h+')


class ScanTests(unittest.TestCase):
    def test_exact_strike_venue_disagreement(self):
        r = g.scan(NOW, data([q('Pinnacle', 'over', 20.5, -160), q('Pinnacle', 'under', 20.5, 130), q('Dabble', 'over', 20.5, 120)]), overlay={})
        self.assertEqual(len(r['gaps']), 1); x = r['gaps'][0]
        self.assertEqual((x['method'], x['ref'], x['cause'], x['venue']), ('exact', 'Pinnacle', 'venue-disagreement', 'Dabble'))
        self.assertAlmostEqual(x['venue_break_even'], 100 / 220)
        self.assertAlmostEqual(x['gap'], x['fair'] - 100 / 220)
        self.assertEqual(x['artifacts'], ['artifact:dabble-adjusted-multiplier-unknown'])  # +120 one-sided, not near-even
        self.assertAlmostEqual(x['gap_vs_dabble_2leg'], x['fair'] - .5774)
        even = g.scan(NOW, data([q('Pinnacle', 'over', 20.5, -160), q('Pinnacle', 'under', 20.5, 130), q('Dabble', 'over', 20.5, 100), q('Dabble', 'under', 20.5, -102)]), overlay={})['gaps'][0]
        self.assertEqual(even['artifacts'], [])

    def test_ladder_interpolation_monotone(self):
        pin = [q('Pinnacle', 'over', 20.5, -110), q('Pinnacle', 'under', 20.5, -110)]
        lo = g.scan(NOW, data(pin + [q('Kalshi', 'over', 17.5, None, ask=.5, ask_size=10)]), overlay={}, min_gap=-1)['all'][0]
        hi = g.scan(NOW, data(pin + [q('Kalshi', 'over', 23.5, None, ask=.2, ask_size=10)]), overlay={}, min_gap=-1)['all'][0]
        self.assertEqual(lo['method'], 'interpolated'); self.assertEqual(lo['cause'], 'ladder-interpolation')
        self.assertGreater(lo['fair'], .5); self.assertLess(hi['fair'], .5)
        self.assertAlmostEqual(lo['venue_break_even'], g.kalshi_break_even(.5))

    def test_kalshi_thin_ask_ineligible(self):
        pin = [q('Pinnacle', 'over', 20.5, -110), q('Pinnacle', 'under', 20.5, -110)]
        r = g.scan(NOW, data(pin + [q('Kalshi', 'over', 20.5, None, ask=.3, ask_size=0)]), overlay={}, min_gap=-1)
        self.assertEqual(r['all'], []); self.assertEqual(r['dropped']['no_break_even'], 1)

    def test_fd_bovada_fallback_needs_both(self):
        fd = [q('FanDuel', 'over', 20.5, -150), q('FanDuel', 'under', 20.5, 120)]
        one = g.scan(NOW, data(fd + [q('Underdog', 'over', 20.5, 110)]), overlay={}, min_gap=-1)
        self.assertEqual(one['all'], [])
        both = g.scan(NOW, data(fd + [q('Bovada', 'over', 20.5, -140), q('Bovada', 'under', 20.5, 110), q('Underdog', 'over', 20.5, 110)]), overlay={}, min_gap=-1)
        self.assertEqual(both['all'][0]['ref'], 'FD+BOV')

    def test_ambiguous_started_and_news(self):
        pin = [q('Pinnacle', 'over', 20.5, -200, at=NOW - timedelta(minutes=2)), q('Pinnacle', 'under', 20.5, 160, at=NOW - timedelta(minutes=2))]
        dup = g.scan(NOW, data(pin + [q('Underdog', 'over', 20.5, 110), q('Underdog', 'over', 20.5, 900)]), overlay={})
        self.assertEqual(dup['all'], []); self.assertEqual(dup['dropped']['ambiguous'], 1)
        started = g.scan(NOW, data(pin + [q('Dabble', 'over', 20.5, 110)], start=(NOW + timedelta(minutes=2)).isoformat()), overlay={})
        self.assertEqual(started['all'], [])
        news = [dict(id=7, event_id='g1', player='Teammate', old_status='active', new_status='out', first_seen_at=(NOW - timedelta(minutes=5)).isoformat())]
        x = g.scan(NOW, data(pin + [q('Dabble', 'over', 20.5, 110, at=NOW - timedelta(minutes=30))], news=news), overlay={'k': 1})['gaps'][0]
        self.assertEqual(x['cause'], 'stale-after-news'); self.assertEqual(x['news_ids'], [7])
        self.assertIn('news_event:7', g.flags_for(x))

    def test_model_overlay_and_flags(self):
        key = g.leg_key('nba', 'g1', 'Good Player', 'PROP:player_points', 'over', 20.5)
        x = g.scan(NOW, data([q('Pinnacle', 'over', 20.5, -160), q('Pinnacle', 'under', 20.5, 130), q('Dabble', 'over', 20.5, 120)]), overlay={key: .61})['gaps'][0]
        self.assertEqual(x['model_prob'], .61)
        f = g.flags_for(x)
        self.assertIn(g.TAG, f); self.assertIn('cause:venue-disagreement', f); self.assertTrue(any(v.startswith('gap_bucket:') for v in f))
        self.assertIn('r3:pinnacle_vs_dabble', f)


class SharpMoveTests(unittest.TestCase):
    def test_venue_unmoved_after_sharp_move(self):
        t = [(NOW - timedelta(hours=h)).isoformat() for h in (4, 3, 1)]
        over = q('Pinnacle', 'over', 11.5, -177, at=NOW - timedelta(hours=1)); under = q('Pinnacle', 'under', 11.5, 132, at=NOW - timedelta(hours=1))
        hist = {('Pinnacle', 'g1', 'PROP:player_points', 'good player', 'over', 11.5): {t[0]: -135, t[1]: -177, t[2]: -177},
                ('Pinnacle', 'g1', 'PROP:player_points', 'good player', 'under', 11.5): {t[0]: 102, t[1]: 132, t[2]: 132},
                ('Dabble', 'g1', 'PROP:player_points', 'good player', 'over', 11.5): {t[0]: 120, t[1]: 120, t[2]: 120}}
        key = ('Dabble', 'g1', 'PROP:player_points', 'good player', 'over', 11.5)
        self.assertAlmostEqual(g.sharp_move(hist, [over, under], 'PROP:player_points', key), 120, delta=1)
        hist[key][t[2]] = 140  # venue repriced after the move
        self.assertIsNone(g.sharp_move(hist, [over, under], 'PROP:player_points', key))


class UnderdogTests(unittest.TestCase):
    def test_parser_skips_period_contracts(self):
        payload = dict(appearances=[dict(id='a1', player_id='p1', match_id='m1')], players=[dict(id='p1', first_name='Sean', last_name='Couturier', sport_id='NHL')],
                       games=[dict(id='m1', scheduled_at='2026-10-21T23:30:00Z', full_team_names_title='PHI @ BUF')],
                       over_under_lines=[dict(status='active', stat_value='0.5', over_under=dict(appearance_stat=dict(appearance_id='a1', display_stat='1st Period Shots on Goal', stat='period_1_shots')), options=[dict(choice='higher', american_price='+135')]),
                                         dict(status='active', stat_value='1.5', over_under=dict(appearance_stat=dict(appearance_id='a1', display_stat='Shots on Goal', stat='shots')), options=[dict(choice='higher', american_price='+117'), dict(choice='lower', american_price='-145')])])
        out = parsers.parse('Underdog', payload, 'nhl')
        self.assertEqual({(o['market'], float(o['line'])) for o in out}, {('PROP:player_shots_on_goal', 1.5)})

    def test_clean_without_raw_keeps_single_line_only(self):
        rows = [q('Underdog', 'over', 0.5, 135, market='PROP:player_shots_on_goal'), q('Underdog', 'over', 1.5, 117, market='PROP:player_shots_on_goal'),
                q('Underdog', 'over', 20.5, 110)]
        kept = g._clean_underdog(rows, '/nonexistent.db')
        self.assertEqual([(r['market'], r['line']) for r in kept], [('PROP:player_points', 20.5)])


class ReviewTests(unittest.TestCase):
    def test_review_buckets_and_first_only(self):
        rows = []
        for i in range(10):
            flags = json.dumps([g.TAG, 'gap_bucket:[5,10)'])
            rows.append(dict(id=i, shown_at='2026-10-21T20:00:%02d' % i, leg_key='k%d' % (i % 5), venue='Dabble', flags=flags, result='win' if i % 2 else 'loss',
                             venue_implied=.5, market_nv=.57, prob_clv=.02, event_id='e%d' % i))
        out = g.review(rows)
        self.assertEqual(out['[5,10)']['frozen'], 5); self.assertFalse(out['[5,10)']['go'])
        self.assertEqual(out['30+']['frozen'], 0)
        self.assertAlmostEqual(g.profit(dict(result='win', venue_implied=.5)), 1.0); self.assertEqual(g.profit(dict(result='loss', venue_implied=.5)), -1.)


class FreezeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.old = app.DB
        app.DB = os.path.join(self.temp.name, 'fresh.db'); app.init()
        self.start = (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat()
        with app.db() as c:
            c.execute("INSERT INTO events(event_id,league,start_utc,home,away,home_abbr,away_abbr,state,completed,status) VALUES('g1','nba',?,'Home','Away','HOM','AWY','pre',0,'Scheduled')", (self.start,))

    def tearDown(self):
        app.DB = self.old; self.temp.cleanup()

    def test_freeze_once_per_leg_venue(self):
        now = datetime.now(timezone.utc)
        qs = [q('Pinnacle', 'over', 20.5, -160, at=now - timedelta(minutes=5)), q('Pinnacle', 'under', 20.5, 130, at=now - timedelta(minutes=5)), q('Dabble', 'over', 20.5, 120, at=now - timedelta(minutes=5))]
        res = g.scan(now, data(qs, start=self.start), overlay={})
        self.assertEqual(g.freeze(app, res), 1)
        res2 = g.scan(now, data(qs[:2] + [q('Dabble', 'over', 20.5, 130, at=now - timedelta(minutes=1))], start=self.start), overlay={})
        self.assertEqual(g.freeze(app, res2), 0)
        with app.db() as c:
            rows = c.execute('SELECT venue,venue_implied,blended_prob,flags,book_prices_json FROM pick_log').fetchall()
        self.assertEqual(len(rows), 1)
        self.assertIn(g.TAG, json.loads(rows[0][3]))
        self.assertEqual(len(json.loads(rows[0][4])), 3)  # venue quote + both Pinnacle sides, with capture timestamps
        self.assertAlmostEqual(rows[0][1], 100 / 220)

    def test_latest_file_lives_next_to_store(self):
        self.assertEqual(g.latest_path(app.DB).parent, os.path.dirname(app.DB) and __import__('pathlib').Path(app.DB).parent)
        g.write_latest(dict(at=datetime.now(timezone.utc).isoformat(), compared=0, dropped={}, gaps=[], all=[]), app.DB)
        self.assertEqual(g.read_latest(master=app.DB)['compared'], 0)
        import ui_gaps
        self.assertIn('Gap scanner', ui_gaps.view(app, {}))


if __name__ == '__main__':
    unittest.main()
