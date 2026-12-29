#!/usr/bin/env python3
"""Unit tests for cla712_thread_live_gate_v2.py. NOT EXECUTED in the CLA-712 session.

Run (once Python is approved):
  python3 -m unittest /workspace/master-betting/research/claude_architect/reports/CLA-712_scripts/test_cla712_thread_live_gate_v2.py

The expected_*.jsonl files were produced by the executed jq stage programs/stage_gate_v2b.jq
on fixtures/legs_fixture.jsonl. v2b equals v2 byte for byte on all 32,356 e645 rows.
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla712_thread_live_gate_v2 as g  # noqa: E402

FIX = os.path.join(HERE, "fixtures")
FIELDS = ("id", "action", "reasons", "flags", "p_leg", "is_prot", "is_prot_yes", "leg_class",
          "series", "drift_c", "width_place_c", "width_screen_c", "quote_age_s", "rq_priority",
          "lead_min")


def load(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


class ParityWithJq(unittest.TestCase):
    def _check(self, product):
        legs = load("legs_fixture.jsonl")
        exp = load("expected_%s.jsonl" % product)
        self.assertEqual(len(legs), len(exp))
        for leg, e in zip(legs, exp):
            got = g.gate(leg, product, 0.90)
            for f in FIELDS:
                with self.subTest(product=product, leg=leg["id"], field=f):
                    if isinstance(e[f], float) or isinstance(got[f], float):
                        self.assertAlmostEqual(got[f], e[f], places=9)
                    else:
                        self.assertEqual(got[f], e[f])

    def test_research(self):
        self._check("research")

    def test_kalshi(self):
        self._check("kalshi")

    def test_dabble(self):
        self._check("dabble")


class SpotChecks(unittest.TestCase):
    def setUp(self):
        self.legs = {l["id"]: l for l in load("legs_fixture.jsonl")}

    def test_protas_is_not_prot(self):
        r = g.gate(self.legs["L15_protas_standard_yes"], "kalshi")
        self.assertFalse(r["is_prot"])
        self.assertIn("G9_YES_PROP_NOT_PROT", r["reasons"])
        self.assertEqual(r["action"], "BLOCK")

    def test_real_prot_series(self):
        self.assertTrue(g.is_prot_series("KXNBAPTSPROT-26DEC03CLECHI-CHIDROSE1-15"))
        self.assertFalse(g.is_prot_series("KXNHLPTS-26DEC03WSHEDM-WSHAPROTAS21-2"))

    def test_float_traps(self):
        r = g.gate(self.legs["L18_float_trap_3c_not_wide"])
        self.assertNotIn("WIDE_SCREEN", r["flags"])
        r = g.gate(self.legs["L19_drift_exact_minus_2c"])
        self.assertEqual(r["drift_c"], -2)
        self.assertIn("G4_DRIFT_AGAINST_LOGGED", r["reasons"])

    def test_stale_quote_never_drops(self):
        r = g.gate(self.legs["L06_g1_stale_121s"])
        self.assertEqual(r["action"], "REQUOTE")
        self.assertIsNone(r["p_leg"])

    def test_negative_quote_age_is_not_fresh(self):
        leg = dict(self.legs["L01_clean_keep"], t_quote=self.legs["L01_clean_keep"]["now"] + 5)
        self.assertEqual(g.gate(leg)["action"], "REQUOTE")

    def test_missing_tip_blocks(self):
        leg = dict(self.legs["L01_clean_keep"], tip=None)
        self.assertEqual(g.gate(leg)["action"], "BLOCK")

    def test_jq_round(self):
        self.assertEqual(g.jq_round(2.5), 3)
        self.assertEqual(g.jq_round(-2.5), -3)
        self.assertEqual(g.cents(0.29), 29)
        self.assertEqual(g.cents(0.57), 57)


class NewsGate(unittest.TestCase):
    NOW = 1799990000

    def leg(self, **kw):
        base = {"ticker": "KXNBAPTS-26DEC20CLECHI-CHIAPLAYER1-10", "side": "no", "sport": "nba",
                "mk": "player_points", "game_id": "G1", "player": "A Player", "team": "CHI",
                "tip": 1800000000, "t_screen": self.NOW - 3600, "ask_screen": 0.95,
                "bid_screen": 0.94, "t_quote": self.NOW, "ask": 0.95, "bid": 0.94,
                "now": self.NOW, "start_verified": True, "news": [], "book": None}
        base.update(kw)
        return base

    def ev(self, **kw):
        e = {"t": self.NOW - 300, "player": "B Player", "team": "CHI", "game_id": "G1",
             "status_from": "Not listed", "status_to": "Out", "source": "espn"}
        e.update(kw)
        return e

    def test_teammate_out_holds_until_quote_moves(self):
        r = g.gate(self.leg(news=[self.ev()], kalshi_last_change_t=self.NOW - 900))
        self.assertEqual(r["action"], "HOLD")
        self.assertIn("G5_NEWS_NOT_YET_IN_QUOTE:teammate", r["reasons"])
        r = g.gate(self.leg(news=[self.ev()], kalshi_last_change_t=self.NOW - 60))
        self.assertNotEqual(r["action"], "HOLD")

    def test_case_insensitive_and_non_severe(self):
        hits = g.news_hits([self.ev(status_to="questionable")], self.leg(), self.NOW)
        self.assertEqual(hits, [])
        hits = g.news_hits([self.ev(status_to="OUT")], self.leg(), self.NOW)
        self.assertEqual([h for h, _ in hits], ["teammate"])
        hits = g.news_hits([self.ev(status_from="Out", status_to="Not listed")], self.leg(), self.NOW)
        self.assertEqual(len(hits), 1)

    def test_window_and_relations(self):
        self.assertEqual(g.news_hits([self.ev(t=self.NOW - 1201)], self.leg(), self.NOW), [])
        hits = g.news_hits([self.ev(player="A Player")], self.leg(), self.NOW)
        self.assertEqual(hits[0][0], "self")
        hits = g.news_hits([self.ev(team="CLE")], self.leg(), self.NOW)
        self.assertEqual(hits[0][0], "opponent")
        self.assertEqual(g.news_hits([self.ev(team="CLE", game_id="G9")], self.leg(), self.NOW), [])

    def test_absent_news_not_evaluated(self):
        r = g.gate(self.leg(news=None))
        self.assertIn("G5_NOT_EVALUATED", r["reasons"])


class BookGate(unittest.TestCase):
    NOW = 1799990000

    def test_move_against_stale_kalshi_requotes(self):
        since = self.NOW - 2400
        book = [{"t_poll": since - 100, "p_consensus": 0.95, "n_books": 4},
                {"t_poll": self.NOW - 60, "p_consensus": 0.93, "n_books": 4}]
        r, a, dp = g.g6({"book": book, "kalshi_last_change_t": since}, self.NOW)
        self.assertEqual((r, a), ("G6_BOOK_MOVED_AGAINST_STALE_KALSHI", "REQUOTE"))
        self.assertAlmostEqual(dp, -0.02, places=9)

    def test_no_poll_before_since_is_not_evaluated(self):
        since = self.NOW - 2400
        book = [{"t_poll": since + 100, "p_consensus": 0.95, "n_books": 4},
                {"t_poll": self.NOW - 60, "p_consensus": 0.90, "n_books": 4}]
        r, a, dp = g.g6({"book": book, "kalshi_last_change_t": since}, self.NOW)
        self.assertEqual(r, "G6_NOT_EVALUATED")
        self.assertIsNone(dp)

    def test_thin_consensus_ignored_and_fresh_kalshi_passes(self):
        since = self.NOW - 600
        book = [{"t_poll": since - 100, "p_consensus": 0.95, "n_books": 2},
                {"t_poll": self.NOW - 60, "p_consensus": 0.90, "n_books": 2}]
        self.assertEqual(g.g6({"book": book, "kalshi_last_change_t": since}, self.NOW)[0],
                         "G6_NOT_EVALUATED")
        book = [dict(b, n_books=5) for b in book]
        r, a, dp = g.g6({"book": book, "kalshi_last_change_t": since}, self.NOW)
        self.assertIsNone(r)  # moved 5 pp but Kalshi changed 10 min ago -> no action

    def test_empty_book_not_evaluated(self):
        self.assertEqual(g.g6({"book": []}, self.NOW)[0], "G6_NOT_EVALUATED")


class Ticket(unittest.TestCase):
    def row(self, i, p=0.95, ticker=None, cls="game_yes"):
        return {"ticker": ticker or "KXNHLGAME-26DEC20T%02d-X" % i, "side": "yes",
                "leg_class": cls, "game_id": "G%d" % i, "p_leg": p, "action": "KEEP"}

    def test_fee_break_even(self):
        rows = [self.row(i, 0.9) for i in range(6)]
        t = g.ticket_summary(rows, "kalshi", stake_usd=5.0, fee=0.07)
        # p = 0.9^6 = 0.531441; 1/p = 1.881676; x 1.07 = 2.013
        self.assertAlmostEqual(t["p_ticket"], 0.531441, places=6)
        self.assertEqual(t["break_even_multiplier"], 2.013)
        self.assertEqual(t["fair_payout_usd"], 9.41)
        self.assertTrue(t["ok"])

    def test_dabble_exactly_16(self):
        self.assertTrue(g.ticket_summary([self.row(i) for i in range(16)], "dabble")["ok"])
        t = g.ticket_summary([self.row(i) for i in range(15)], "dabble")
        self.assertIn("DABBLE_NOT_16", t["errors"])

    def test_same_player_two_rungs_flagged(self):
        a = self.row(1, ticker="KXNBAPTSPROT-26DEC20CLECHI-CHIDROSE1-15", cls="prop_yes_floor")
        b = self.row(2, ticker="KXNBAPTSPROT-26DEC20CLECHI-CHIDROSE1-20", cls="prop_yes_floor")
        t = g.ticket_summary([a, b], "kalshi")
        self.assertIn("SAME_PLAYER_MULTI_RUNG", t["errors"])

    def test_duplicate_and_protected_picks(self):
        r = self.row(1)
        t = g.ticket_summary([r, dict(r)], "kalshi", protected_picks=False)
        self.assertIn("DUPLICATE_LEG", t["errors"])
        self.assertIn("PROTECTED_PICKS_OFF", t["errors"])

    def test_dropped_rows_excluded(self):
        rows = [self.row(1), dict(self.row(2), action="DROP", p_leg=None)]
        t = g.ticket_summary(rows, "kalshi")
        self.assertEqual((t["legs_kept"], t["legs_dropped"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
