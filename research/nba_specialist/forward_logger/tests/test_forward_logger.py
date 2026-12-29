"""Offline unit tests for the NBA forward logger. Run: cd research/nba_specialist/forward_logger && python3 -m unittest -v tests.test_forward_logger"""
import json, os, sys, tempfile, unittest
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import fl_common as C
import sources as SRC
import history as H
import log_pregame as LP
import summarize

PDF_TEXT = """                                         Injury Report: 12/16/26 05:00 PM
Game Date    Game Time    Matchup   Team                          Player Name         Current Status   Reason
12/16/2026   07:00 (ET)   CLE@ORL   Cleveland Cavaliers           Austin, Zack        Out              G League - Two-Way
                                                                  Tomlin, Nae'Qwan    Questionable
                                    Orlando Magic                 Banchero, Paolo     Doubtful
                          GSW@IND   Golden State Warriors         Butler III, Jimmy   Out
                                                                  Green, Draymond     Probable
12/17/2026   07:00 (ET)   POR@IND   Portland Trail Blazers        Holiday, Jrue       Available
"""
TEAMS = {'Cleveland Cavaliers': 'CLE', 'Orlando Magic': 'ORL', 'Golden State Warriors': 'GS', 'Portland Trail Blazers': 'POR'}

RW = '''<div class="lineup is-nba" data-lnum="1"><div class="lineup__abbr">WAS</div><div class="lineup__abbr">BOS</div>
<ul class="lineup__list is-visit"><li class="lineup__status is-expected">Expected Lineup</li>
<li class="lineup__player"><div class="lineup__pos" >PG</div><a title="Trae Young" href="x">Trae Young</a></li>
<li class="lineup__title is-middle">MAY NOT PLAY</li>
<li class="lineup__player"><div class="lineup__pos" >F</div><a title="Justin Champagnie" href="x">J. Champagnie</a><span class="lineup__inj">GTD</span></li></ul>
<ul class="lineup__list is-home"><li class="lineup__status is-confirmed">Confirmed Lineup</li>
<li class="lineup__player"><div class="lineup__pos" >PG</div><a title="Devin Carter" href="x">Devin Carter</a></li></ul></div>'''


class T(unittest.TestCase):
    def test_official_pdf_parse(self):
        rows = SRC.parse_official_text(PDF_TEXT, TEAMS)
        by = {r['player']: r for r in rows}
        self.assertEqual(by['Zack Austin']['status'], 'OUT'); self.assertEqual(by['Zack Austin']['team_abbr'], 'CLE')
        self.assertEqual(by["Nae'Qwan Tomlin"]['status'], 'QUESTIONABLE'); self.assertEqual(by["Nae'Qwan Tomlin"]['team_abbr'], 'CLE')
        self.assertEqual(by['Paolo Banchero']['team_abbr'], 'ORL'); self.assertEqual(by['Paolo Banchero']['status'], 'DOUBTFUL')
        self.assertEqual(by['Jimmy Butler III']['matchup'], 'GS@IND')
        self.assertEqual(by['Draymond Green']['status'], 'PROBABLE')
        self.assertEqual(by['Jrue Holiday']['game_date'], '2026-12-17'); self.assertEqual(by['Jrue Holiday']['status'], 'AVAILABLE')

    def test_status_norm(self):
        for raw, n in (('Day-To-Day', 'DTD'), ('GTD', 'DTD'), ('Ques', 'QUESTIONABLE'), ('OFS', 'OUT'), ('Inactive', 'OUT'), ('Prob', 'PROBABLE')):
            self.assertEqual(SRC.norm_status(raw), n)

    def test_rotowire_parse(self):
        g = SRC.parse_rotowire(RW)
        self.assertEqual((g[0][0], g[0][1]), ('WSH', 'BOS'))
        self.assertEqual(g[0][2]['away']['status'], 'expected'); self.assertEqual(g[0][2]['home']['status'], 'confirmed')
        self.assertEqual(g[0][2]['away']['starters'], [('PG', 'Trae Young')])
        self.assertEqual(g[0][2]['away']['injuries'], [('Justin Champagnie', 'GTD')])

    def test_history_no_lookahead_and_semantics(self):
        with tempfile.TemporaryDirectory(dir='/tmp') as d:
            p = Path(d) / 'h.jsonl'
            games = [dict(eid=str(i), date=f'2026-12-{i:02d}', tip=None, players=[dict(pid='9', name='A B', team='X', min=30, starter=True, PTS=10 + i, REB=i % 5, AST=1, **{'3PT': 1})]) for i in range(1, 11)]
            with open(p, 'w') as fh:
                for g in games: fh.write(json.dumps(g) + '\n')
            h = H.History(p)
            pr = h.prior('2026-12-06', pid='9')
            self.assertEqual([x['date'] for x in pr], ['2026-12-01', '2026-12-02', '2026-12-03', '2026-12-04', '2026-12-05'])   # strictly before
            self.assertEqual(len(h.prior('2026-12-06', pid='9', exclude_eid='5')), 4)
            f = H.feats(pr, 'player_rebounds', 3, 'yes')   # REB = 1,2,3,4,0 -> misses (<3): 1,2,0 -> 3/5
            self.assertAlmostEqual(f['hist_miss_rate'], 0.6); self.assertEqual(f['hist_n'], 5)
            f = H.feats(pr, 'player_rebounds', 3, 'no')    # NO misses when >=3: 3,4 -> 2/5
            self.assertAlmostEqual(f['hist_miss_rate'], 0.4)
            self.assertIsNone(H.feats(pr[:2], 'player_rebounds', 3, 'yes')['hist_miss_rate'])

    def test_paper_flags(self):
        f = dict(hist_miss_rate=0.2, hist_n=10)
        x = LP.paper_flags('yes', 0.90, 0.88, 0.86, 4, 'player_rebounds', f)
        self.assertTrue(x['is_low_alt_yes']); self.assertTrue(x['flag_drop_lowalt_yes_miss15']); self.assertTrue(x['flag_trap_miss_gt15'])
        self.assertAlmostEqual(x['cal_p_blend40'], round(0.6 * 0.88 + 0.4 * 0.8, 4)); self.assertTrue(x['model_below_ask'])
        self.assertTrue(x['is_lowalt_yes_thr'])
        x = LP.paper_flags('yes', 0.90, 0.95, 0.9, 4, 'player_rebounds', dict(hist_miss_rate=0.15, hist_n=10))
        self.assertTrue(x['flag_drop_lowalt_yes_miss15']); self.assertFalse(x['flag_trap_miss_gt15']); self.assertFalse(x['model_below_ask'])
        x = LP.paper_flags('yes', 0.90, 0.95, 0.9, 4, 'player_rebounds', dict(hist_miss_rate=0.5, hist_n=4))   # n < 5: no flags, blend = cal
        self.assertFalse(x['flag_drop_lowalt_yes_miss15']); self.assertFalse(x['flag_trap_miss_gt15']); self.assertEqual(x['cal_p_blend40'], 0.95)
        x = LP.paper_flags('no', 0.88, 0.9, 0.9, 20, 'player_points', dict(hist_miss_rate=0.3, hist_n=12))
        self.assertFalse(x['is_low_alt_yes']); self.assertTrue(x['flag_trap_miss_gt15']); self.assertTrue(x['is_highalt_no_thr'])

    def test_price_band_and_checkpoints(self):
        self.assertEqual(LP.price_band(0.5), 'mid_40_60'); self.assertEqual(LP.price_band(0.72), 'alt_70_85'); self.assertEqual(LP.price_band(0.9), 'alt_85_95')
        self.assertEqual(LP.price_band(None), 'no_quote')
        self.assertEqual(C.checkpoint_label(4), 'T-5'); self.assertEqual(C.checkpoint_label(33), 'T-30'); self.assertEqual(C.checkpoint_label(95), 'T-90')
        self.assertEqual(C.checkpoint_label(300), 'adhoc'); self.assertEqual(C.checkpoint_label(-3), 'post_tip')

    def test_kalshi_lines(self):
        self.assertAlmostEqual(SRC.interp_half([(3.5, 0.7), (5.5, 0.5), (7.5, 0.3)]), 5.5)
        g = dict(home='PHI', away='DAL', home_name='Philadelphia 76ers', away_name='Dallas Mavericks')
        ms = [dict(event_ticker='KXNBASPREAD-26DEC17DALPHI', ticker=f'KXNBASPREAD-26DEC17DALPHI-PHI{s}', floor_strike=s - 0.5, yes_bid_dollars=str(p - .01), yes_ask_dollars=str(p + .01))
              for s, p in ((6, 0.6), (8, 0.5), (10, 0.4))] + \
             [dict(event_ticker='KXNBATOTAL-26DEC17DALPHI', ticker=f'KXNBATOTAL-26DEC17DALPHI-{s}', floor_strike=s, yes_bid_dollars='0.49', yes_ask_dollars='0.51') for s in (224.5,)] + \
             [dict(event_ticker='KXNBATOTAL-26DEC17DALPHI', ticker='KXNBATOTAL-26DEC17DALPHI-220', floor_strike=219.5, yes_bid_dollars='0.69', yes_ask_dollars='0.71')]
        r = SRC.kalshi_main_lines(ms, g)
        self.assertAlmostEqual(r['home_spread'], -7.5); self.assertAlmostEqual(r['total'], 224.5)

    def test_pmf(self):
        pmf = [0.1, 0.2, 0.3, 0.4]
        self.assertAlmostEqual(C.p_no(pmf, 2), 0.3)
        self.assertGreater(C.p_no(pmf, 2), C.p_no(pmf, 2, 1.3))   # a bigger mean lowers P(stat < strike)

    def test_append_idempotent(self):
        with tempfile.TemporaryDirectory(dir='/tmp') as d:
            p = Path(d) / 'x.jsonl'
            self.assertEqual(C.append_unique(p, [dict(a=1), dict(a=2)], key=lambda r: r['a'])[0], 2)
            self.assertEqual(C.append_unique(p, [dict(a=1), dict(a=3)], key=lambda r: r['a'])[0], 1)
            self.assertEqual(len(C.read_jsonl(p)), 3)

    def test_db_guard(self):
        with self.assertRaises(PermissionError): open('/tmp/forward_logger_guard_test.db', 'w')
        with self.assertRaises(PermissionError): open(str(C.ROOT / 'data' / 'master.db'), 'rb')
        import sqlite3
        with self.assertRaises(Exception): sqlite3.connect(':memory:')
        with self.assertRaises(PermissionError): open(str(C.ROOT / 'engine' / 'should_not_write.py'), 'w')   # write outside forward_logger
        self.assertGreaterEqual(C.AUDIT['db_touches'], 2)
        C.AUDIT['db_touches'] = 0; C.AUDIT['blocked'].clear()

    def test_summarize_smoke(self):
        with tempfile.TemporaryDirectory(dir='/tmp') as d:
            day = Path(d) / '2026-12-20'; day.mkdir()
            legs = []
            for i in range(30):
                legs.append(dict(event_id=str(i % 6), ticker=f't{i}', side='yes' if i % 2 else 'no', ask=0.9 if i % 3 else 0.5, cal_p=0.9, raw_model_p=0.88,
                                 hit=int(i % 4 != 0), result='hit', hist_miss_rate=0.2 if i % 5 == 0 else 0.05, hist_n=10, is_low_alt_yes=bool(i % 2 and i % 3),
                                 is_lowalt_yes_thr=True, flag_drop_lowalt_yes_miss15=i % 5 == 0 and bool(i % 2 and i % 3), cal_p_blend40=0.85, blend40_used_hist=True,
                                 model_below_ask=False, flag_trap_miss_gt15=i % 5 == 0, is_mid_40_60=not i % 3, ladder_key=f'p{i%6}|e|m|s', has_qdtd_teammate=i % 7 == 0, p_mix=0.88))
            with open(day / 'graded_ladder.jsonl', 'w') as fh:
                for x in legs: fh.write(json.dumps(x) + '\n')
            with open(day / 'graded_games.jsonl', 'w') as fh:
                for g in range(6): fh.write(json.dumps(dict(event_id=str(g), final=True, clean_blowout_game=g < 2, clean_qdtd_game=g < 3, holdout_eligible=False)) + '\n')
            s = summarize.build(Path(d), dry=True)
            self.assertEqual(s['legs_graded'], 30); self.assertEqual(s['clean_blowout_games'], 2)
            self.assertTrue((Path(d) / 'summary.md').exists())


if __name__ == '__main__':
    unittest.main()
