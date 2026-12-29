#!/usr/bin/env python3
"""Tests for leg_rules_nba01.py (CLA-323). NEVER EXECUTED: Python is refused in
the research runner. Golden values are the outputs of the FIXED jq stages
(tests/expected_s1_fixed.jsonl, tests/expected_s2_fixed.json), which did run.
The port follows the fixed stages, not s1_leg_rules.jq / s2_ticket_lint.jq.

Run:  python3 -m unittest test_leg_rules_nba01 -v   (from this folder)
"""
import os
import unittest

import leg_rules_nba01 as lr

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests")
SHADOW = os.path.join(HERE, "fixture_shadow.jsonl")
POOL = os.path.join(HERE, "fixture_pool.json")
TICKETS = [os.path.join(HERE, "fixture_tickets.json"),
           os.path.join(HERE, "fixture_tickets_edge.json")]


def same(a, b, tol=1e-9):
    """Deep equality with a float tolerance."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(same(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y, tol) for x, y in zip(a, b))
    return a == b


class S1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = lr.run_pool(SHADOW, POOL)
        cls.exp = lr.read_json_stream(os.path.join(HERE, "expected_s1_fixed.jsonl"))
        cls.by = {r["ticker"]: r for r in cls.rows}

    def test_row_count_keeps_every_rebound_leg(self):
        # 21 fixture legs, one is a points leg; the unparsed ticker is kept
        self.assertEqual(len(self.rows), 20)
        self.assertEqual(len(self.exp), 20)

    def test_rows_match_jq(self):
        for got, exp in zip(self.rows, self.exp):
            self.assertEqual(got["ticker"], exp["ticker"])
            for key in exp:
                self.assertTrue(same(got.get(key), exp[key]),
                                "%s field %s: %r != %r" % (exp["ticker"], key, got.get(key), exp[key]))
            self.assertEqual(set(got), set(exp))

    def test_anchor_is_review_while_history_is_stale(self):
        r = self.by["KXNBAREBPROT-26DEC27MEMLAL-MEMCBOOZER27-2"]
        self.assertEqual((r["klass"], r["class_rate"], r["decision"]), ("ANCHOR", 0.983, "REVIEW"))
        self.assertEqual(r["vetoes"], [])
        self.assertIn("STALE_HISTORY", r["flags"])
        self.assertEqual(r["anchor_rung"], 2)

    def test_p_book_is_the_mid_not_the_class_rate(self):
        r = self.by["KXNBAREBPROT-26DEC27MEMLAL-MEMCBOOZER27-2"]
        self.assertAlmostEqual(r["p_book"], 0.96)
        self.assertTrue(r["class_rate_is_gate_only"])

    def test_support_and_thin_are_vetoed(self):
        self.assertEqual(self.by["KXNBAREBPROT-26DEC27MILORL-ORLJSUGGS4-2"]["vetoes"], ["CUSHION_UNDER_3"])
        self.assertEqual(self.by["KXNBAREBPROT-26DEC27PORDET-PORDCLINGAN23-6"]["vetoes"], ["THIN_CUSHION"])

    def test_no_side_and_non_prot(self):
        tight = self.by["KXNBAREB-26DEC27INDDEN-DENNJOKIC15-20"]
        self.assertEqual((tight["klass"], tight["decision"]), ("CEIL_TIGHT", "VETO"))
        self.assertIn("NO_PLAYER_CEILING", tight["vetoes"])
        self.assertEqual(self.by["KXNBAREB-26DEC27INDDEN-DENNJOKIC15-32"]["klass"], "CEIL_3X")
        self.assertIn("YES_NOT_PROT", self.by["KXNBAREB-26DEC27MEMLAL-MEMCBOOZER27-2"]["vetoes"])

    def test_book_injury_phase_vetoes(self):
        self.assertIn("EMPTY_BOOK", self.by["KXNBAREBPROT-26DEC27UTASAC-UTAJHAYES11-4"]["vetoes"])
        ask_null = self.by["KXNBAREBPROT-26DEC27UTASAC-UTAJHAYES11-6"]
        self.assertIsNone(ask_null["p_book"])
        self.assertIsNone(ask_null["eff"])
        self.assertEqual(self.by["KXNBAREBPROT-26DEC27MINGSW-MINJMCDANIELS3-2"]["vetoes"], ["INJURY_TAG"])
        self.assertEqual(self.by["KXNBAREBPROT-26DEC27OKCHOU-HOUTEASON17-2"]["vetoes"], ["NOT_PREGAME"])

    def test_position_code_token_resolves(self):
        r = self.by["KXNBAREBPROT-26DEC27MILORL-ORLJSUGGSPG-2"]
        self.assertEqual((r["athlete_id"], r["klass"]), ("4432165", "SUPPORT"))

    def test_missing_rows(self):
        self.assertEqual(self.by["KXNBAREBPROT-26DEC27MEMLAL-LALXNOBODY99-2"]["vetoes"], ["NO_SHADOW_ROW"])
        self.assertEqual(self.by["KXNBAREBPROT-26DEC27ATLSAS-SASTHARRIS23-2"]["vetoes"], ["HISTORY_LT_8"])

    def test_fixed_behaviours(self):
        bad = self.by["KXNBAREBPROT-26DEC27MEMLAL-MEMCBOOZER27"]
        self.assertEqual((bad["decision"], bad["vetoes"]), ("VETO", ["TICKER_UNPARSED"]))
        zero = self.by["KXNBAREBPROT-26DEC27INDDEN-INDZZERO1-2"]
        self.assertEqual((zero["klass"], zero["decision"]), ("NONE", "VETO"))
        self.assertIn("NO_CUSHION", zero["vetoes"])

    def test_minutes_below_window_uses_projection(self):
        r = self.by["KXNBAREBPROT-26DEC27MILORL-ORLJCAIN8-2"]
        self.assertIn("MINUTES_BELOW_WINDOW", r["flags"])
        self.assertLess(r["features"]["minutes_used"], r["features"]["pmin_20"])

    def test_ambiguous_token_is_vetoed(self):
        feats = {"pmin_20": 30.0, "reb_conv_20": 0.15}
        rows = [{"athlete_id": "1", "kalshi_player_tokens": ["OKCJWILLIAMS"], "status": "OK",
                 "prod_projected_minutes": 30.0, "features": feats, "history": {}},
                {"athlete_id": "2", "kalshi_player_tokens": ["OKCJWILLIAMS"], "status": "OK",
                 "prod_projected_minutes": 30.0, "features": feats, "history": {}}]
        leg = {"ticker": "KXNBAREBPROT-26DEC27OKCHOU-OKCJWILLIAMS8-2", "series": "KXNBAREBPROT",
               "side": "yes", "side_ask": 0.98, "side_bid": 0.95, "phase": "pregame"}
        out = lr.leg_rule(leg, lr.build_lookup(rows))
        self.assertEqual((out["klass"], out["decision"]), ("NONE", "VETO"))
        self.assertIn("AMBIGUOUS_PLAYER_TOKEN", out["vetoes"])
        one = lr.leg_rule(leg, lr.build_lookup(rows[:1]))
        self.assertEqual((one["klass"], one["decision"]), ("ANCHOR", "INCLUDE"))

    def test_band_edges(self):
        self.assertEqual([lr.klass(v) for v in (None, 3, 2.999, 2, 1.999)],
                         ["NONE", "ANCHOR", "SUPPORT", "SUPPORT", "THIN"])
        self.assertEqual([lr.band_rate(v) for v in (3, 2.5, 2, 1.5, 1, 0.99)],
                         [0.983, 0.934, 0.910, 0.837, 0.661, 0.362])
        self.assertEqual([lr.no_rate(v) for v in (3, 2.5, 2, 1.5, 1.49)],
                         [0.990, 0.972, 0.943, 0.857, 0.639])
        self.assertEqual(lr.r4(0.98766), 0.9877)


class S2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = lr.run_tickets(SHADOW, TICKETS)
        cls.exp = lr.read_json_stream(os.path.join(HERE, "expected_s2_fixed.json"))[0]
        cls.by = {t["tag"]: t for t in cls.out["tickets"]}

    def test_output_matches_jq(self):
        self.assertTrue(same(self.out["tickets"], self.exp["tickets"]))
        self.assertTrue(same(self.out["wave"], self.exp["wave"]))
        self.assertTrue(same(self.out["total_stake"], self.exp["total_stake"]))
        self.assertTrue(same(self.out["lint_counts"], self.exp["lint_counts"]))

    def test_ticket_that_breaks_every_cap(self):
        t = self.by["FIX_BREAKS_ALL"]
        self.assertEqual(t["lint"], ["REB_NO_SIDE", "REB_NON_ANCHOR", "REB_DUP_PLAYER", "REB_TEAM_CAP",
                                     "REB_GAME_CAP", "REB_COUNT_CAP", "REB_MISS_BUDGET",
                                     "REB_STACKED_PLAYER"])
        self.assertEqual((t["n_reb"], t["anchor"], t["no_side"], t["max_team"], t["max_game"]),
                         (9, 3, 1, 3, 4))
        self.assertEqual(t["stacked_players"], 1)   # two rebound rungs alone are not a stack

    def test_clean_anchor_ticket(self):
        t = self.by["FIX_CLEAN_ANCHORS"]
        self.assertEqual(t["lint"], [])
        self.assertEqual((t["n_reb"], t["anchor"]), (4, 4))
        self.assertAlmostEqual(t["exp_reb_miss"], 0.068)
        self.assertAlmostEqual(t["p_all_reb_class"], 0.9337)

    def test_edge_ticket(self):
        t = self.by["FIX_EDGE"]
        self.assertEqual((t["n_reb"], t["unparsed"], t["ask_missing"]), (7, 1, 1))
        self.assertEqual(t["dup_player"], 1)        # same token in two games is not a duplicate
        self.assertEqual(t["stacked_players"], 0)
        self.assertIn("REB_TICKER_UNPARSED", t["lint"])
        self.assertIn("REB_ASK_MISSING", t["lint"])

    def test_wave_totals(self):
        self.assertAlmostEqual(self.out["total_stake"], 5.0)   # the edge ticket has no stake
        self.assertEqual(self.out["wave"]["distinct_legs"], 16)
        self.assertEqual(self.out["wave"]["on_3_plus"], 1)

    def test_zero_stake_wave_has_null_share(self):
        lookup = lr.build_lookup(lr.read_json_stream(SHADOW))
        edge = lr.read_json_stream(TICKETS[1])
        out = lr.wave_lint(edge, lookup)
        self.assertEqual(out["total_stake"], 0)
        self.assertTrue(all(l["share"] is None for l in out["wave"]["top"]))

    def test_ticket_without_legs(self):
        lookup = lr.build_lookup([])
        row, legs = lr.ticket_lint({"tag": "EMPTY", "stake": 1.0}, lookup)
        self.assertEqual((row["n_reb"], row["lint"], legs), (0, [], []))
        self.assertEqual(row["p_all_reb_asks"], 1)


if __name__ == "__main__":
    unittest.main()
