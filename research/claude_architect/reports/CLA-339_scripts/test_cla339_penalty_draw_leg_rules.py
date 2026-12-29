#!/usr/bin/env python3
"""Unit tests for cla339_penalty_draw_leg_rules.py.

NOT EXECUTED (python3 is refused in the research runner). The expected values
are the jq outputs of stage_r_rules_fixed.jq on the fixtures in tests/.
Run from this folder: python3 -m unittest test_cla339_penalty_draw_leg_rules -v
"""
import json
import os
import unittest

import cla339_penalty_draw_leg_rules as m

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")


def rows(name):
    return m.read_jsonl(os.path.join(T, name))


def norm(row):
    """Compare as parsed JSON so 2 and 2.0 are equal and key order is ignored."""
    return json.loads(json.dumps(row, sort_keys=True))


class GoldenTest(unittest.TestCase):
    def check(self, tickets_files, golden):
        tickets = []
        for f in tickets_files:
            tickets += rows(f)
        got = m.run(rows("fixture_games.jsonl"), tickets)
        want = rows(golden)
        self.assertEqual(len(got), len(want))
        for g, w in zip(got, want):
            self.assertEqual(norm(g), norm(w), msg=w.get("row_type"))

    def test_main_fixture(self):
        self.check(["fixture_tickets.jsonl"], "out_stage_r_fixed.jsonl")

    def test_edge_fixture(self):
        self.check(["fixture_tickets_edge_side.jsonl", "fixture_tickets_zero_stake.jsonl"],
                   "out_stage_r_fixed_edge.jsonl")


class UnitTest(unittest.TestCase):
    def setUp(self):
        self.games = {m.tok(g["slate_date"]) + m.kal(g["away"]) + m.kal(g["home"]): g
                      for g in rows("fixture_games.jsonl")}

    def leg(self, ticker, side="yes"):
        return m.annotate_leg({"ticker": ticker, "side": side, "ask": 0.9, "bid": 0.88}, self.games)

    def test_game_key_uses_kalshi_codes(self):
        self.assertIn("26DEC20LANJ", self.games)

    def test_class_names_by_rung(self):
        self.assertEqual(self.leg("KXNHLTEAMTOTAL-26DEC20BOSNYR-BOS2")["leg_class"], "TEAM_FLOOR_YES")
        self.assertEqual(self.leg("KXNHLTEAMTOTAL-26DEC20BOSNYR-BOS5")["leg_class"], "TEAM_TAIL_YES")
        self.assertEqual(self.leg("KXNHLTEAMTOTAL-26DEC20BOSNYR-NYR6", "no")["leg_class"], "TEAM_CEILING_NO")
        self.assertEqual(self.leg("KXNHLTEAMTOTAL-26DEC20BOSNYR-NYR2", "no")["leg_class"], "TEAM_LOW_NO")

    def test_eligibility(self):
        self.assertEqual(self.leg("KXNHLPTS-26DEC20LANJ-LAAKEMPE9-1")["eligibility"], "BLOCK_NO_PROT_SERIES")
        self.assertEqual(self.leg("KXNHLPTS-26DEC20LANJ-NJJHUGHES86-2", "no")["eligibility"],
                         "BLOCK_PLAYER_NO_CEILING")
        self.assertEqual(self.leg("KXNHLFIRSTGOAL-26DEC20BOSNYR-NYRAPANARIN10")["eligibility"],
                         "UNCLASSIFIED_SERIES")
        self.assertEqual(self.leg("KXNHLSPREAD-26DEC20BOSNYR-BOS3", "no")["eligibility"], "ELIGIBLE")

    def test_flags_and_orientation(self):
        self.assertEqual(self.leg("KXNHLSPREAD-26DEC20BOSNYR-BOS3", "no")["pp_flag"], "FAVOURABLE")
        self.assertEqual(self.leg("KXNHLSPREAD-26DEC20BOSNYR-NYR3", "no")["pp_flag"], "ADVERSE")
        self.assertEqual(self.leg("KXNHLTEAMTOTAL-26DEC20BOSNYR-NYR2")["pp_flag"], "FAVOURABLE")
        self.assertEqual(self.leg("KXNHLTOTAL-26DEC20LANJ-10", "no")["pp_flag"], "ADVERSE")
        self.assertEqual(self.leg("KXNHLTEAMTOTAL-26DEC20SEAUTA-UTA2")["pp_flag"], "UNKNOWN")
        self.assertEqual(self.leg("KXNHLSPREAD-26DEC20DETBUF-DET3", "no")["game_known"], False)

    def test_side_defaults_and_case(self):
        a = m.annotate_leg({"ticker": "KXNHLTEAMTOTAL-26DEC20BOSNYR-NYR2"}, self.games)
        self.assertEqual((a["side"], a["leg_class"]), ("yes", "TEAM_FLOOR_YES"))
        b = m.annotate_leg({"ticker": "KXNHLSPREAD-26DEC20BOSNYR-BOS3", "side": "NO"}, self.games)
        self.assertEqual(b["leg"], "KXNHLSPREAD-26DEC20BOSNYR-BOS3:no")

    def test_pairs(self):
        f_nyr = self.leg("KXNHLTEAMTOTAL-26DEC20BOSNYR-NYR2")
        f_bos = self.leg("KXNHLTEAMTOTAL-26DEC20BOSNYR-BOS2")
        s_bos = self.leg("KXNHLSPREAD-26DEC20BOSNYR-BOS3", "no")
        s_nyr2 = self.leg("KXNHLSPREAD-26DEC20BOSNYR-NYR2", "no")
        self.assertEqual(m.classify_pair(f_nyr, f_bos)["pair_class"], "NEG")
        self.assertEqual(m.classify_pair(f_nyr, s_bos)["joint_gap_pp"], 5.9)
        self.assertEqual(m.classify_pair(f_bos, s_bos)["pair_class"], "NEG")
        p = m.classify_pair(f_bos, s_nyr2)
        self.assertEqual((p["pair_class"], p["joint_gap_pp"], p["rungs_measured"]), ("POS", None, False))
        g1 = self.leg("KXNHLGAME-26DEC20BOSNYR-NYR")
        g2 = self.leg("KXNHLGAME-26DEC20BOSNYR-BOS")
        self.assertEqual(m.classify_pair(g1, g2)["pair_class"], "CONTRADICTORY")

    def test_zero_and_empty_inputs_do_not_raise(self):
        out = m.run(rows("fixture_games.jsonl"), rows("fixture_tickets_zero_stake.jsonl"))
        self.assertTrue(all(r.get("share_of_day") is None for r in out if r["row_type"] == "leg"))
        out = m.run(rows("fixture_games.jsonl"), [])
        self.assertEqual([r["row_type"] for r in out], ["summary"])
        self.assertEqual(out[0]["day_dollars"], 0)

    def test_never_changes_probability_or_stake(self):
        out = m.run(rows("fixture_games.jsonl"), rows("fixture_tickets.jsonl"))
        self.assertTrue(all(r["prob_adjustment"] == 0 for r in out if r["row_type"] == "leg"))
        self.assertTrue(all(r["stake_change_usd"] == 0 for r in out if r["row_type"] == "ticket"))


if __name__ == "__main__":
    unittest.main()
