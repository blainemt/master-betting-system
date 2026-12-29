#!/usr/bin/env python3
"""Parity tests for cla348_legrules.py against the jq outputs stored in this folder.

NEVER EXECUTED IN THIS RUNNER (Python is refused for parallel workers). The expected files were
produced by the inline jq stages; these tests have not been run once. Run from this folder:

    python3 -m unittest test_cla348_legrules -v
"""
import json
import os
import unittest

import cla348_legrules as m

HERE = os.path.dirname(os.path.abspath(__file__))
REPORTS = os.path.dirname(HERE)


def load_json(name):
    with open(os.path.join(HERE, name)) as fh:
        return json.load(fh)


def load_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def codes(row):
    return [(f["code"], f["severity"]) for f in row["findings"]]


class LintParity(unittest.TestCase):
    """fixtures_input_v2.json -> fixtures_expected_v2.jsonl (22 ticket rows and 1 wave row)."""

    input_name = "fixtures_input_v2.json"
    expected_name = "fixtures_expected_v2.jsonl"

    @classmethod
    def setUpClass(cls):
        cls.doc = load_json(cls.input_name)
        cls.expected = load_jsonl(os.path.join(HERE, cls.expected_name))
        cls.got = m.lint_document(cls.doc)

    def test_row_count(self):
        self.assertEqual(len(self.got), len(self.expected))

    def test_ticket_rows(self):
        exp = [r for r in self.expected if r["schema"] == "cla348.ticketlint.v2"]
        got = [r for r in self.got if r["schema"] == "cla348.ticketlint.v2"]
        self.assertEqual(len(got), len(exp))
        for g, e in zip(got, exp):
            with self.subTest(ticket=e["ticket_id"]):
                self.assertEqual(g["ticket_id"], e["ticket_id"])
                self.assertEqual(g["verdict"], e["verdict"])
                self.assertEqual(codes(g), codes(e))
                for key in ("n_legs", "n_games", "max_legs_one_game", "game_cap", "team_cap", "n_boosters"):
                    self.assertEqual(g[key], e[key], key)
                for key in ("p_mid_product", "top_game_leg_share", "top_game_risk_share"):
                    if e[key] is None:
                        self.assertIsNone(g[key], key)
                    else:
                        self.assertAlmostEqual(g[key], e[key], places=4, msg=key)
                for gf, ef in zip(g["findings"], e["findings"]):
                    self.assertEqual(gf["leg_idx"], ef["leg_idx"])
                    self.assertEqual(gf["game_id"], ef["game_id"])
                    if "distance" in ef:
                        self.assertAlmostEqual(gf["distance"], ef["distance"], places=9)

    def test_wave_row(self):
        e = self.expected[-1]
        g = self.got[-1]
        self.assertEqual(e["schema"], "cla348.wavelint.v2")
        self.assertEqual(g["schema"], "cla348.wavelint.v2")
        self.assertAlmostEqual(g["wave_dollars"], e["wave_dollars"], places=9)
        self.assertAlmostEqual(g["game_cap_dollars"], e["game_cap_dollars"], places=9)
        self.assertEqual(g["n_tickets"], e["n_tickets"])
        self.assertEqual(g["over_cap"], e["over_cap"])
        self.assertEqual(g["verdicts"], e["verdicts"])
        self.assertEqual([x["game_id"] for x in g["exposure"]], [x["game_id"] for x in e["exposure"]])
        for gx, ex in zip(g["exposure"], e["exposure"]):
            self.assertAlmostEqual(gx["dollars_touching"], ex["dollars_touching"], places=9)
            self.assertAlmostEqual(gx["dollars_leg_share"], ex["dollars_leg_share"], places=4)
            self.assertEqual(gx["tickets"], ex["tickets"])


class EdgeParity(LintParity):
    """edge_input.json -> edge_expected_v2.jsonl (constructed edge cases; includes the known defects)."""

    input_name = "edge_input.json"
    expected_name = "edge_expected_v2.jsonl"


class FixtureDesign(unittest.TestCase):
    """The v2 fixture was designed to give 7 BLOCK, 6 WARN, 9 PASS and one game over the wave cap."""

    def test_design_counts(self):
        rows = m.lint_document(load_json("fixtures_input_v2.json"))
        wave = rows[-1]
        self.assertEqual(wave["verdicts"], {"BLOCK": 7, "PASS": 9, "WARN": 6})
        self.assertEqual(wave["over_cap"], ["401910205"])

    def test_standing_orders(self):
        rows = {r["ticket_id"]: r for r in m.lint_document(load_json("fixtures_input_v2.json"))
                if r["schema"] == "cla348.ticketlint.v2"}
        self.assertIn(("PROT_REQUIRED", "BLOCK"), codes(rows["T02_block_unprotected_floor"]))
        self.assertIn(("PLAYER_NO_CEILING", "BLOCK"), codes(rows["T03_block_player_no_ceiling"]))
        self.assertIn(("NCAAB_LIVE_EXCLUDED", "BLOCK"), codes(rows["T12_block_ncaab_on_live_ticket"]))
        self.assertIn(("DABBLE_NOT_16", "BLOCK"), codes(rows["T14_block_dabble_15_legs"]))
        self.assertIn(("SPORT_NOT_CORE", "BLOCK"), codes(rows["T17_block_non_core_sport"]))
        self.assertEqual(rows["T15_pass_dabble_16_legs"]["n_legs"], 16)
        for row in rows.values():
            self.assertEqual(row["prob_adjustment"], 0)


class TagParity(unittest.TestCase):
    """S1: CLA-253 shadow rows -> shadow_cla348_legrules_2026-12-27_28.jsonl (48 rows)."""

    def test_stored_shadow_file(self):
        src = [os.path.join(REPORTS, "CLA-253_scripts", "shadow_poss_nba_2026-12-27.jsonl"),
               os.path.join(REPORTS, "CLA-253_scripts", "shadow_poss_ncaab_2026-12-28.jsonl")]
        if not all(os.path.exists(p) for p in src):
            self.skipTest("CLA-253 shadow inputs not present")
        rows = []
        for p in src:
            rows.extend(load_jsonl(p))
        got = m.tag_games(rows)
        exp = load_jsonl(os.path.join(HERE, "shadow_cla348_legrules_2026-12-27_28.jsonl"))
        self.assertEqual(len(got), len(exp))
        for g, e in zip(got, exp):
            with self.subTest(game=e["game_id"]):
                self.assertEqual(g, e)

    def test_class_edges(self):
        base = {"schema": "cla253.poss.v1", "row": "game_side", "home_away": "home"}
        rows = [
            dict(base, sport="NBA", game_id="E1", rank={"apl_g_pct": 0.3333, "tr_g_pct": 0.6667},
                 market={"total": 220.5, "spread": 0}),
            dict(base, sport="NCAAB", game_id="E3", rank=None, market={"spread": -3}),
            dict(base, sport="NCAAB", game_id="E4", rank={"apl_g_pct": 0, "tr_g_pct": 1}, market={"spread": 0}),
            dict(base, sport="NCAAB", game_id="E7", rank={"apl_g_pct": 0.5, "tr_g_pct": 0.5}, market={"spread": -13}),
            dict(base, sport="NBA", game_id="E2", home_away="away"),
        ]
        got = {r["game_id"]: r for r in m.tag_games(rows)}
        self.assertEqual(sorted(got), ["E1", "E3", "E4", "E7"])
        self.assertEqual((got["E1"]["pace_class"], got["E1"]["transition_class"], got["E1"]["ot_risk"]),
                         ("MID", "MID", "BASE"))
        self.assertEqual((got["E3"]["pace_class"], got["E3"]["ot_risk"], got["E3"]["live_ok"]), ("NA", "MID", False))
        self.assertEqual((got["E4"]["pace_class"], got["E4"]["transition_class"], got["E4"]["ot_risk"]),
                         ("FAST", "HI", "HI"))
        self.assertEqual(got["E7"]["ot_risk"], "LO")
        self.assertEqual(got["E1"]["no_over_ref"]["hit_at_close_plus_25"], 0.93)


if __name__ == "__main__":
    unittest.main()
