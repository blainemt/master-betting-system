#!/usr/bin/env python3
"""Tests for cla319_leg_rules.py.

NEVER EXECUTED (python3 was refused in the runner on 2026-12-27). The expected
files under fixtures/ were produced by the jq stage s2_tagger_v2.jq, which did run.
Run from any directory:  python3 -m unittest test_cla319_leg_rules.py
"""
import json
import os
import unittest

import cla319_leg_rules as m

HERE = os.path.dirname(os.path.abspath(__file__))
FX = os.path.join(HERE, "fixtures")


def norm(o):
    if isinstance(o, bool) or o is None:
        return o
    if isinstance(o, (int, float)):
        return round(float(o), 6)
    if isinstance(o, dict):
        return {k: norm(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [norm(v) for v in o]
    return o


def load(name):
    return m.read_jsonl(os.path.join(FX, name))


class TeamCode(unittest.TestCase):
    def test_four_letter_game(self):
        self.assertEqual(m.kteam("SFKC", "SFKALLEN10"), "SF")
        self.assertEqual(m.kteam("SFKC", "KC10"), "KC")

    def test_five_letter_game(self):
        self.assertEqual(m.kteam("TENLV", "TENCWARD1"), "TEN")
        self.assertEqual(m.kteam("TENLV", "LVFMENDOZA15"), "LV")
        self.assertEqual(m.kteam("TENLV", "LVAJEANTY2"), "LV")

    def test_three_letter_prefix_trap(self):
        self.assertEqual(m.kteam_old("NENYJ", "NENHARRY1"), "NEN")   # first-version defect
        self.assertEqual(m.kteam("NENYJ", "NENHARRY1"), "NE")
        self.assertEqual(m.kteam("TBATL", "TBAEVANS13"), "TB")

    def test_alias(self):
        self.assertEqual(m.ALIAS.get(m.kteam("JACDAL", "JACTLAWRENCE16")), "JAX")

    def test_total_has_no_team(self):
        self.assertIsNone(m.kteam("JACDAL", "75"))


class LegClass(unittest.TestCase):
    def leg(self, tk, side="yes"):
        return {"tk": tk, "ser": tk.split("-")[0], "side": side, "ask": 0.9}

    def test_classes(self):
        c = m.classify
        self.assertEqual(c(self.leg("KXNFLPASSTDSPROT-26DEC27JACDAL-JACTLAWRENCE16-1")), "QB_PASS_TD_FLOOR")
        self.assertEqual(c(self.leg("KXNFLPASSTDSPROT-26DEC27JACDAL-JACTLAWRENCE16-2")), "QB_PASS_TD_FLOOR_2PLUS")
        self.assertEqual(c(self.leg("KXNFLPASSTDSPROT-26DEC27JACDAL-JACTLAWRENCE16-1", "no")), "QB_PASS_TD_NO")
        self.assertEqual(c(self.leg("KXNFLTD-26DEC27SFKC-SFKALLEN10-1", "no")), "NO_TD_1")
        self.assertEqual(c(self.leg("KXNFLTD-26DEC27SFKC-SFCMCCAFFREY23-2", "no")), "NO_TD_2PLUS")
        self.assertEqual(c(self.leg("KXNFLTD-26DEC27SFKC-SFCMCCAFFREY23-1")), "YES_TD")
        self.assertEqual(c(self.leg("KXNFLRECYDSPROT-26DEC27SFKC-SFGKITTLE85-20")), "REC_FLOOR")
        self.assertEqual(c(self.leg("KXNFLTOTAL-26DEC27JACDAL-75", "no")), "GAME_TOTAL_NO")
        self.assertEqual(c(self.leg("KXNFLTEAMTOTAL-26DEC27JACDAL-DAL15")), "TEAM_TOTAL_YES")


class TeamContext(unittest.TestCase):
    # The two game histories below are made up for arithmetic checks; they are not real teams' logs.
    def test_synthetic_pass_tilt(self):
        ptd = [2, 2, 2, 2, 2, 2, 1, 0]
        rtd = [1, 1, 1, 1, 0, 0, 0, 0]
        games = [{"ptd": p, "rtd": r} for p, r in zip(ptd, rtd)]
        cx = m.team_passtd_context(games, 27.25)
        self.assertEqual(cx["band"], "7")
        self.assertAlmostEqual(cx["p_band"], 0.8856)
        self.assertAlmostEqual(cx["rsh"], 0.288)        # (4 + 3.2) / (17 + 8)
        self.assertAlmostEqual(cx["p8"], 0.875)
        self.assertEqual(cx["flags"], ["RZ_PASS_TILT"])

    def test_synthetic_run_tilt(self):
        games = [{"ptd": p, "rtd": r} for p, r in zip([3, 2, 2, 1, 1, 0, 0, 0], [2, 2, 2, 2, 2, 1, 1, 1])]
        cx = m.team_passtd_context(games, 29)
        self.assertEqual(cx["band"], "8")
        self.assertAlmostEqual(cx["rsh"], 0.54)         # (13 + 3.2) / (22 + 8)
        self.assertAlmostEqual(cx["p8"], 0.625)
        self.assertEqual(cx["flags"], ["RZ_RUN_TILT", "PASS_TD_GAPS"])

    def test_short_history(self):
        self.assertIsNone(m.team_passtd_context([{"ptd": 1, "rtd": 1}] * 3, 24))

    def test_band_clip(self):
        self.assertEqual(m.itt_band(9), "0")
        self.assertEqual(m.itt_band(35), "8")


class TaggerParity(unittest.TestCase):
    def run_slate(self, receipts):
        tickets = [m.reduce_receipt(r) for r in receipts]
        return m.tag_slate(tickets, load("fx_team_ctx.jsonl"), load("fx_player_rows.jsonl"))

    def test_main_fixture_equals_jq(self):
        got = self.run_slate(load("fx_receipts.jsonl"))
        exp = load("expected_v2_all.jsonl")
        self.assertEqual(len(got), len(exp))
        for g, e in zip(got, exp):
            self.assertEqual(norm(g), norm(e))

    def test_edge_fixture_equals_jq(self):
        receipts = load("fx_receipts_zero_stake.jsonl") + load("fx_receipts_null_ask.jsonl")
        tickets = [m.reduce_receipt(r) for r in receipts]
        for t in tickets:
            t["stake"] = 0                       # the jq run applied  .stake = 0  after step 1
        got = m.tag_slate(tickets, load("fx_team_ctx.jsonl"), load("fx_player_rows.jsonl"))
        exp = load("expected_v2_edge.jsonl")
        self.assertEqual(len(got), len(exp))
        for g, e in zip(got, exp):
            self.assertEqual(norm(g), norm(e))

    def test_pair_counts(self):
        rows = {r["ticket"]: r for r in self.run_slate(load("fx_receipts.jsonl")) if r["kind"] == "ticket"}
        self.assertEqual(rows["FX_D1"]["pairs"]["D1"], 1)          # running back 2+ leg not counted
        self.assertEqual(rows["FX_D2_D3"]["pairs"], {"D1": 0, "D2": 2, "D3": 1, "D4": 0, "D1_pos_unknown": 0})
        self.assertEqual(rows["FX_D4"]["pairs"]["D4"], 1)
        self.assertEqual(rows["FX_R3"]["pairs"]["D1"], 1)          # needs the NENYJ team fix
        self.assertEqual(rows["FX_NONFL"]["n_nfl"], 0)
        self.assertAlmostEqual(rows["FX_D1"]["rel_joint_adj"], -0.0288)

    def test_slate_share(self):
        rows = {r["key"]: r for r in self.run_slate(load("fx_receipts.jsonl")) if r["kind"] == "slate"}
        law = rows["KXNFLPASSTDSPROT-26DEC27JACDAL-JACTLAWRENCE16-1"]
        self.assertEqual(law["tickets"], 2)                        # the NO-side copy is excluded
        self.assertAlmostEqual(law["share_of_slate_dollars"], 0.5)
        self.assertEqual(law["flags"], ["E1_OVER_25PCT_SLATE_DOLLARS"])

    def test_empty_slate(self):
        # The jq stage run on context rows with no receipts wrote a 0-row file.
        self.assertEqual(load("expected_v2_empty.jsonl"), [])
        self.assertEqual(m.tag_slate([], load("fx_team_ctx.jsonl"), load("fx_player_rows.jsonl")), [])


if __name__ == "__main__":
    unittest.main()
