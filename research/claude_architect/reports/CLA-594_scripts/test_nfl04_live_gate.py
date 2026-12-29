import sys, unittest
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-594_scripts")
from nfl04_live_gate import Leg, Context, LineState, evaluate, implied_team_total, SCHEMA

NOW = "2026-12-20T17:00:00Z"


def ctx(**kw):
    base = dict(now=NOW, listed_qb_id="Q1", listed_qb_games=8, injury_report_ts="2026-12-20T16:30:00Z",
                line_at_prob=LineState(ts="2026-12-20T15:00:00Z", home_spread=-3.0, total=44.0),
                line_now=LineState(ts="2026-12-20T16:55:00Z", home_spread=-3.0, total=44.0,
                                   sharp_book_last_update="2026-12-20T16:58:00Z"))
    base.update(kw)
    return Context(**base)


def leg(**kw):
    base = dict(ticker="KXNFLPASSYDS-26DEC20AB-XQB-200", side="yes", fam="qb", offence="XX", is_home=True,
                prob_ts="2026-12-20T15:00:00Z", p_leg=0.9, prot=True, tag_qb_id="Q1", tag="NEUTRAL")
    base.update(kw)
    return Leg(**base)


class T(unittest.TestCase):
    def test_itt(self):
        self.assertAlmostEqual(implied_team_total(44, -3, True), 23.5)
        self.assertAlmostEqual(implied_team_total(44, -3, False), 20.5)

    def test_clean(self):
        r = evaluate(leg(), ctx())
        self.assertEqual(r.schema, SCHEMA)
        self.assertEqual((r.g0_freshness, r.g1_qb_rekey, r.g2_refresh, r.action), ("FRESH", "OK", "NO_MOVE", "NONE"))
        self.assertFalse(r.decision_used)

    def test_stale_sharp(self):
        c = ctx(line_now=LineState(ts="2026-12-20T16:55:00Z", home_spread=-3, total=44, sharp_book_last_update="2026-12-20T16:30:00Z"))
        r = evaluate(leg(), c)
        self.assertEqual(r.g0_freshness, "UNVERIFIED")
        self.assertEqual(r.action, "REFRESH_FEEDS")

    def test_stale_injury(self):
        r = evaluate(leg(), ctx(injury_report_ts="2026-12-20T14:00:00Z"))
        self.assertIn("injury_age_min=180.0", r.g0_reasons)

    def test_qb_change_rekey(self):
        r = evaluate(leg(), ctx(listed_qb_id="Q2", listed_qb_games=5))
        self.assertEqual(r.g1_qb_rekey, "REKEY_REQUIRED")
        self.assertIsNone(r.tag_out)
        self.assertEqual(r.action, "REQUOTE_AND_RETAG")

    def test_qb_change_no_history(self):
        r = evaluate(leg(), ctx(listed_qb_id="Q2", listed_qb_games=1))
        self.assertEqual(r.g1_qb_rekey, "NO_QB_HISTORY")
        self.assertEqual(r.action, "DROP_TAG")

    def test_qb_news_jump(self):
        r = evaluate(leg(), ctx(max_poll_jump_since_prob=3.0))
        self.assertEqual(r.g1_qb_rekey, "CHECK_QB_NEWS")

    def test_itt_move_requote(self):
        # total 44 -> 42, spread -3 -> -2: home itt 23.5 -> 22.0 (move -1.5)
        c = ctx(line_now=LineState(ts="2026-12-20T16:55:00Z", home_spread=-2.0, total=42.0, sharp_book_last_update="2026-12-20T16:58:00Z"))
        r = evaluate(leg(), c)
        self.assertEqual(r.g2_move_pts, -1.5)
        self.assertEqual(r.g2_refresh, "REQUOTE_REQUIRED")

    def test_small_itt_move_no_requote(self):
        c = ctx(line_now=LineState(ts="2026-12-20T16:55:00Z", home_spread=-3.5, total=44.5, sharp_book_last_update="2026-12-20T16:58:00Z"))
        r = evaluate(leg(), c)
        self.assertEqual(r.g2_refresh, "NO_MOVE")

    def test_tail_total(self):
        c = ctx(line_now=LineState(ts="2026-12-20T16:55:00Z", home_spread=-3, total=46.0, sharp_book_last_update="2026-12-20T16:58:00Z"))
        r = evaluate(leg(fam="total_tail", offence=None, is_home=None, tag=None, tag_qb_id=None), c)
        self.assertEqual((r.g2_move_pts, r.g2_refresh), (2.0, "REQUOTE_REQUIRED"))
        self.assertEqual(r.g1_qb_rekey, "OK")

    def test_live_log_only(self):
        r = evaluate(leg(in_game=True), ctx(tape_row_age_s=200))
        self.assertEqual(r.g3_live, "UNMODELED_LOG_ONLY")
        self.assertEqual(r.action, "LOG_ONLY")
        self.assertIn("tape_stale", r.g0_reasons)

    def test_tag_never_vetoes(self):
        r = evaluate(leg(tag="RISK"), ctx())
        self.assertEqual(r.action, "NONE")
        self.assertEqual(r.tag_out, "RISK")


if __name__ == "__main__":
    unittest.main()
