"""Tests for live_catch_gate.py. NOT EXECUTED in the authoring session (python refused).
Golden values were computed with inline jq (README program R7)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_catch_gate as g  # noqa: E402


def leg(**kw):
    base = dict(ticker="KXNFLRECPROT-26DEC20CINCAR-CARXMOORE4-4", side="no", market="rec", rung=6,
                player_key="X.Moore", team="CAR", event_id="1", kickoff_utc="2026-12-20T18:05:00Z",
                lead_min=60, p_model=0.93, model_age_s=600, rated_before_last_news=False, vol4=7.0,
                mu_full=5.0)
    base.update(kw)
    return g.Leg(**base)


Q_OK = g.Quote(mid=0.955, ask=0.96, bid=0.95, age_s=10)
B_OK = g.Book(fair_now=0.10, fair_ref=0.10, n_books=3, age_s=60)


class Classifier(unittest.TestCase):
    def test_classes(self):
        self.assertEqual(g.classify("J.Burrow pass short right to J.Chase to CIN 40 for 8 yards")["cls"], "CMP")
        self.assertEqual(g.classify("J.Burrow pass incomplete short left to T.Higgins (J.Horn).")["cls"], "PD")
        self.assertEqual(g.classify("J.Burrow pass incomplete deep right to T.Higgins.")["cls"], "CLEAN")
        self.assertEqual(g.classify("J.Burrow pass incomplete short middle to T.Higgins [B.Burns].")["cls"], "HIT")
        self.assertIsNone(g.classify("PENALTY on CIN, False Start, 5 yards, enforced at CIN 30 - No Play."))


class StateModel(unittest.TestCase):
    def test_rec_yes_need2(self):
        # mu_full 5, c1 2, t1 3: lambda 2.20775, P(N >= 2) = 0.647315
        p = g.p_state("rec", "yes", 4, 5.0, {"c": 2, "y": 0, "t": 3})
        self.assertAlmostEqual(p, 0.6473151, places=5)

    def test_yds_no(self):
        # mu_full 60, y1 30, t1 4: fit 28.6873; need 45; ratio 1.48424 -> F 0.752435
        p = g.p_state("recy", "no", 75, 60.0, {"c": 3, "y": 30, "t": 4})
        self.assertAlmostEqual(p, 0.7524351, places=5)

    def test_settled_is_none(self):
        self.assertIsNone(g.p_state("rec", "yes", 3, 5.0, {"c": 3, "y": 20, "t": 4}))


class Rules(unittest.TestCase):
    def test_pre_allow_uses_min(self):
        r = g.decide(leg(), Q_OK, B_OK, g.News())
        self.assertEqual(r["decision"], "ALLOW")
        self.assertAlmostEqual(r["p_use"], 0.93)

    def test_wide_quote_requote(self):
        r = g.decide(leg(), g.Quote(mid=0.9, ask=0.93, bid=0.87, age_s=5), B_OK, g.News())
        self.assertEqual(r["decision"], "REQUOTE")

    def test_steam_against_no(self):
        # over-probability up 3 pp is against a NO ceiling
        r = g.decide(leg(), Q_OK, g.Book(fair_now=0.13, fair_ref=0.10, n_books=3, age_s=60), g.News())
        self.assertEqual(r["steam_state"], "AGAINST")
        self.assertEqual(r["decision"], "REQUOTE")

    def test_missing_book_unknown_not_block(self):
        r = g.decide(leg(), Q_OK, g.Book(), g.News())
        self.assertEqual(r["steam_state"], "UNKNOWN")
        self.assertEqual(r["decision"], "ALLOW")

    def test_qb_change_blocks_yes_only(self):
        n = g.News(qb_changed_unrated=True)
        self.assertEqual(g.decide(leg(side="yes", rung=3), Q_OK, B_OK, n)["decision"], "BLOCK")
        self.assertEqual(g.decide(leg(), Q_OK, B_OK, n)["decision"], "ALLOW")

    def test_news_pending_hold(self):
        n = g.News(teammate_out=True, stamp_age_s=300, mid_moved_since_stamp=False)
        self.assertEqual(g.decide(leg(), Q_OK, B_OK, n)["decision"], "HOLD")

    def test_live_yes_blocked(self):
        lv = g.LiveState(period=3, clock="15:00", last_play_age_s=20, score_mismatch=False,
                         score_consistent_with_prev=True)
        r = g.decide(leg(side="yes", rung=4, lead_min=-80), Q_OK, B_OK, g.News(), lv,
                     {"c": 2, "y": 15, "t": 3, "tt": 15, "tu": 3})
        self.assertEqual(r["decision"], "BLOCK")
        self.assertIn("G1_live_yes_receiving", r["reasons"])

    def test_live_no_allowed_when_state_and_ask_high(self):
        lv = g.LiveState(period=3, clock="15:00", last_play_age_s=20, score_mismatch=False,
                         score_consistent_with_prev=True)
        # rung 8, c1 1, t1 1, mu 5: fit about 2.0, need 7 -> P(N >= 7) small -> NO state > 0.99
        r = g.decide(leg(rung=8, lead_min=-80), g.Quote(mid=0.975, ask=0.98, bid=0.97, age_s=5), B_OK,
                     g.News(), lv, {"c": 1, "y": 8, "t": 1, "tt": 14, "tu": 2})
        self.assertEqual(r["decision"], "ALLOW")
        self.assertAlmostEqual(r["p_use"], 0.975)

    def test_live_stale_state_blocks(self):
        lv = g.LiveState(period=3, clock="15:00", last_play_age_s=400, score_mismatch=False,
                         score_consistent_with_prev=True)
        r = g.decide(leg(rung=8, lead_min=-80), Q_OK, B_OK, g.News(), lv, {"c": 1, "y": 8, "t": 1})
        self.assertIn("S5_stale_state", r["reasons"])


if __name__ == "__main__":
    unittest.main()
