#!/usr/bin/env python3
"""Tests for live_threes_gate.py (CLA-605). NOT EXECUTED in the CLA-605 session.

Fixture probabilities come from README program R7 (jq, unrounded Split-A
coefficients); the module ships coefficients rounded to 3 dp, so the
tolerance is 0.002.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_threes_gate as g  # noqa: E402

# Three real Dec 3 legs from ht_legs.jsonl (R7). p1 is the jq value.
FIX = [
    {"player": "Keyonte George", "thr": 5, "side": "no", "mu3": 2.1875359692768566, "a1": 2, "m1": 1, "p1": 0.976211, "hit": 1},
    {"player": "Ace Bailey", "thr": 1, "side": "yes", "mu3": 1.623742003207209, "a1": 2, "m1": 0, "p1": 0.542577, "hit": 1},
    {"player": "Scoot Henderson", "thr": 4, "side": "no", "mu3": 0.9099068514177999, "a1": 4, "m1": 3, "p1": 0.495351, "hit": 0},
]


def q(ask=0.96, bid=0.95, age=10, first=None):
    return g.Quote(ask=ask, bid=bid, age_s=age, first_mid=first)


def fresh_book():
    return g.Book(fair_now=0.9, fair_ref=0.9, n_books=3, age_s=60)


def live(period=3, a1=2, m1=1, age=20):
    return g.Live(period=period, last_play_age_s=age, a1=a1, m1=m1)


def leg(side="no", rung=5, phase="LIVE", ticker="KXNBA3PT-26DEC30AAABBB-AAAXPLAYER1-5", mu3=2.19, lead=-60, p_pre=None, model_age=600):
    return g.Leg(ticker=ticker, side=side, rung=rung, player="x", event_id="e", phase=phase,
                 lead_min=lead, mu3=mu3, p_model_pre=p_pre, model_age_s=model_age)


class TestModel(unittest.TestCase):
    def test_fixture_probabilities(self):
        for f in FIX:
            lam = g.halftime_lambda(f["mu3"], f["a1"], f["m1"], g.M1_SPLIT_A)
            p = g.p_leg_halftime(f["side"], f["thr"], f["m1"], lam)
            self.assertAlmostEqual(p, f["p1"], delta=0.002, msg=f["player"])

    def test_leg_state(self):
        self.assertEqual(g.leg_state("yes", 1, 1), "WON")
        self.assertEqual(g.leg_state("no", 3, 3), "LOST")
        self.assertEqual(g.leg_state("no", 3, 2), "OPEN")
        self.assertEqual(g.p_leg_halftime("yes", 2, 2, 0.5), 1.0)
        self.assertEqual(g.p_leg_halftime("no", 2, 2, 0.5), 0.0)

    def test_lambda_floor(self):
        self.assertEqual(g.halftime_lambda(0.0, 0, 0, (-1, 0, 0, 0)), g.LAMBDA_FLOOR)

    def test_poisson_cdf(self):
        self.assertAlmostEqual(g.poisson_cdf(0, 1.0), 0.367879, places=5)
        self.assertEqual(g.poisson_cdf(-1, 1.0), 0.0)


class TestClassifier(unittest.TestCase):
    def test_classes(self):
        self.assertTrue(g.classify_three("Jump Shot", 5, 0, 0)["open"])          # corner set
        self.assertFalse(g.classify_three("Jump Shot", 25, 0, 0)["open"])        # wing set, no tag
        self.assertTrue(g.classify_three("Jump Shot", 25, 1, 0)["open"])         # transition set
        self.assertTrue(g.classify_three("Pullup Jump Shot", 5, 0, 0)["pu"])
        self.assertFalse(g.classify_three("Pullup Jump Shot", 5, 0, 0)["open"])
        self.assertTrue(g.classify_three("Heave", 5, 0, 0)["skip"])

    def test_half_counts(self):
        rows = [["1", "2", 1, "Jump Shot", 0, 3, 0, 0, 1, 1, 600, 23],
                ["1", "2", 0, "Pullup Jump Shot", 0, 20, 0, 0, 0, 2, 300, 26],
                ["1", "2", 1, "Jump Shot", 0, 20, 0, 0, 1, 3, 500, 25],
                ["1", "2", 0, "Heave", 0, 20, 0, 0, 0, 2, 0, 60],
                ["9", "2", 1, "Jump Shot", 0, 3, 0, 0, 1, 1, 600, 23]]
        self.assertEqual(g.half_counts(rows, "1"), {"a": 2, "m": 1, "s": 1, "o": 1, "p": 1})


class TestGate(unittest.TestCase):
    def test_live_yes_blocked(self):
        d = g.evaluate(leg(side="yes", rung=2), q(), fresh_book(), g.News(), live(m1=1))
        self.assertEqual(d.decision, "BLOCK")
        self.assertIn("G1_live_yes_threes", d.reasons)

    def test_live_no_allowed_high_state_and_ask(self):
        d = g.evaluate(leg(), q(ask=0.97, bid=0.96), fresh_book(), g.News(), live(a1=2, m1=1))
        self.assertEqual(d.decision, "ALLOW", d.reasons)
        self.assertGreaterEqual(d.p_state, 0.95)
        self.assertAlmostEqual(d.p_use, min(d.p_state, 0.965), places=9)

    def test_live_no_blocked_low_ask(self):
        d = g.evaluate(leg(), q(ask=0.93, bid=0.92), fresh_book(), g.News(), live())
        self.assertIn("G1_ask_below_0.95", d.reasons)

    def test_live_no_room_zero_blocked(self):
        d = g.evaluate(leg(rung=4, mu3=0.91), q(), fresh_book(), g.News(), live(a1=4, m1=3))
        self.assertIn("G1_state_below_0.95", d.reasons)

    def test_live_before_half_and_q4_blocked(self):
        self.assertIn("G1_pre_halftime_unmodeled", g.evaluate(leg(), q(), fresh_book(), g.News(), live(period=2)).reasons)
        self.assertIn("G1_q4_unmodeled", g.evaluate(leg(), q(), fresh_book(), g.News(), live(period=4)).reasons)

    def test_stale_live_state(self):
        d = g.evaluate(leg(), q(), fresh_book(), g.News(), live(age=200))
        self.assertEqual(d.decision, "BLOCK")
        self.assertIn("S5", d.stale_flags)

    def test_wide_quote_requotes(self):
        d = g.evaluate(leg(phase="PRE", lead=300, side="yes", rung=1), q(ask=0.90, bid=0.84), fresh_book(), g.News())
        self.assertIn("S1", d.stale_flags)
        self.assertEqual(d.decision, "REQUOTE")

    def test_book_steam_against_not_moved_blocks(self):
        b = g.Book(fair_now=0.86, fair_ref=0.90, n_books=3, age_s=60)
        d = g.evaluate(leg(phase="PRE", lead=300, side="yes", rung=1), q(ask=0.88, bid=0.87, first=0.875), b, g.News())
        self.assertEqual(d.steam_state, "AGAINST")
        self.assertIn("ST1_against_steam_kalshi_not_moved", d.reasons)

    def test_book_steam_against_moved_requotes(self):
        b = g.Book(fair_now=0.86, fair_ref=0.90, n_books=3, age_s=60)
        d = g.evaluate(leg(phase="PRE", lead=300, side="yes", rung=1), q(ask=0.86, bid=0.85, first=0.885), b, g.News())
        self.assertIn("ST1_against_steam_requote", d.reasons)
        self.assertNotIn("ST1_against_steam_kalshi_not_moved", d.reasons)

    def test_for_steam_no_boost(self):
        b = g.Book(fair_now=0.95, fair_ref=0.90, n_books=3, age_s=60)
        d = g.evaluate(leg(phase="PRE", lead=300, side="yes", rung=1, p_pre=0.99), q(ask=0.90, bid=0.89), b, g.News())
        self.assertEqual(d.steam_state, "FOR")
        self.assertAlmostEqual(d.p_use, 0.895, places=9)

    def test_thin_book_is_unknown_not_block(self):
        b = g.Book(fair_now=0.80, fair_ref=0.90, n_books=1, age_s=60)
        d = g.evaluate(leg(phase="PRE", lead=300, side="yes", rung=1), q(ask=0.90, bid=0.89), b, g.News())
        self.assertEqual(d.steam_state, "UNKNOWN")
        self.assertEqual(d.decision, "ALLOW")

    def test_news_pending_holds(self):
        n = g.News(teammate_out_stamp_age_s=300, teammate_out_mid_moved=False)
        d = g.evaluate(leg(phase="PRE", lead=300, side="yes", rung=1), q(ask=0.90, bid=0.89), fresh_book(), n)
        self.assertEqual(d.decision, "HOLD")
        self.assertEqual(d.news_state, "PENDING")

    def test_teammate_out_requote(self):
        n = g.News(teammate_out_stamp_age_s=1500)
        d = g.evaluate(leg(phase="PRE", lead=300, side="yes", rung=1), q(ask=0.90, bid=0.89), fresh_book(), n)
        self.assertEqual(d.decision, "REQUOTE")

    def test_own_status_blocks(self):
        d = g.evaluate(leg(phase="PRE", lead=300, side="yes", rung=1), q(ask=0.90, bid=0.89), fresh_book(), g.News(own_status_changed=True))
        self.assertEqual(d.decision, "BLOCK")

    def test_prot_yes_flag(self):
        lg = leg(phase="PRE", lead=300, side="yes", rung=1, ticker="KXNBA3PTPROT-26DEC30AAABBB-AAAXPLAYER1-1")
        d = g.evaluate(lg, q(ask=0.93, bid=0.92), fresh_book(), g.News())
        self.assertIn("FLAG_prot_yes_under_96c", d.reasons)

    def test_late_model_stale_holds(self):
        d = g.evaluate(leg(phase="PRE", lead=60, side="yes", rung=1, model_age=4000), q(ask=0.90, bid=0.89), fresh_book(), g.News())
        self.assertIn("S4", d.stale_flags)

    def test_shadow_row_fields(self):
        lg, qq, b, n, lv = leg(), q(), fresh_book(), g.News(), live()
        d = g.evaluate(lg, qq, b, n, lv)
        r = g.shadow_row("2026-12-30T03:00:00Z", lg, qq, b, n, lv, d)
        self.assertEqual(r["schema"], g.SCHEMA)
        self.assertFalse(r["promoted"])
        self.assertEqual(r["stake_delta_usd"], 0.0)
        self.assertIsNone(r["result"])
        self.assertIn("open_audit", r)


if __name__ == "__main__":
    unittest.main()
