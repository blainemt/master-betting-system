#!/usr/bin/env python3
"""Tests for cla320_leg_rules.py, the Python port of stage_tagger_v2.jq.

NOT EXECUTED. python3 was refused in the Claude Architect parallel runner on
2026-12-27, so neither this file nor the port has ever run. The reference values
are the outputs of the jq stage, which did run:
  fixtures/expected_<fixture>.jsonl   (stage_tagger_v2.jq on fixtures/<fixture>.jsonl)
  shadow_d27_all_v2.jsonl             (stage_tagger_v2.jq on the Dec 27 pre-bet legs)

Run from this folder:  python3 -m unittest test_cla320_leg_rules -v
"""
import os
import unittest

import cla320_leg_rules as m

HERE = os.path.dirname(os.path.abspath(__file__))
FX = os.path.join(HERE, "fixtures")
REPORTS = os.path.dirname(HERE)
FIXTURES = [
    "fx_main",
    "fx_d1_empty_slate",
    "fx_d2_no_stake_table",
    "fx_d2b_unstaked_unit",
    "fx_d3_rung_token",
    "fx_d4_null_team",
    "fx_d5_wrong_values",
]
D27_INPUTS = [
    os.path.join(REPORTS, "CLA-313_scripts", "shadow_legs_2026-12-27.jsonl"),
    os.path.join(REPORTS, "CLA-313_scripts", "shadow_tickets_2026-12-27.jsonl"),
    os.path.join(REPORTS, "CLA-225_scripts", "shadow_nfl09_upcoming_final.jsonl"),
]
D27_EXPECTED = os.path.join(HERE, "shadow_d27_all_v2.jsonl")


def diffs(got, exp, path="$"):
    """Differences between two parsed JSON values; numbers compared to 1e-9."""
    out = []
    if isinstance(exp, bool) or isinstance(got, bool) or exp is None or got is None:
        if got is not exp:
            out.append("%s: got %r, expected %r" % (path, got, exp))
    elif isinstance(exp, (int, float)) and isinstance(got, (int, float)):
        if abs(got - exp) > 1e-9:
            out.append("%s: got %r, expected %r" % (path, got, exp))
    elif isinstance(exp, dict) and isinstance(got, dict):
        if list(got.keys()) != list(exp.keys()):
            out.append("%s: key order %r, expected %r" % (path, list(got.keys()), list(exp.keys())))
        for k in exp:
            if k in got:
                out.extend(diffs(got[k], exp[k], path + "." + k))
    elif isinstance(exp, list) and isinstance(got, list):
        if len(got) != len(exp):
            out.append("%s: length %d, expected %d" % (path, len(got), len(exp)))
        for i, (g, e) in enumerate(zip(got, exp)):
            out.extend(diffs(g, e, "%s[%d]" % (path, i)))
    elif got != exp:
        out.append("%s: got %r, expected %r" % (path, got, exp))
    return out


def run_fixture(name):
    rows = m.load_jsonl(os.path.join(FX, name + ".jsonl"))
    return m.tag_slate(rows), m.load_jsonl(os.path.join(FX, "expected_" + name + ".jsonl"))


class FixtureParity(unittest.TestCase):
    def check(self, name):
        got, exp = run_fixture(name)
        self.assertEqual(len(got), len(exp), name)
        self.assertEqual(diffs(got, exp), [], name)

    def test_fx_main(self):
        self.check("fx_main")

    def test_fx_d1_empty_slate(self):
        self.check("fx_d1_empty_slate")

    def test_fx_d2_no_stake_table(self):
        self.check("fx_d2_no_stake_table")

    def test_fx_d2b_unstaked_unit(self):
        self.check("fx_d2b_unstaked_unit")

    def test_fx_d3_rung_token(self):
        self.check("fx_d3_rung_token")

    def test_fx_d4_null_team(self):
        self.check("fx_d4_null_team")

    def test_fx_d5_wrong_values(self):
        self.check("fx_d5_wrong_values")


class Dec27Parity(unittest.TestCase):
    def setUp(self):
        for p in D27_INPUTS + [D27_EXPECTED]:
            if not os.path.exists(p):
                self.skipTest("missing " + p)
        rows = []
        for p in D27_INPUTS:
            rows += m.load_jsonl(p)
        self.got = m.tag_slate(rows)
        self.exp = m.load_jsonl(D27_EXPECTED)

    def test_rows_equal_jq_output(self):
        self.assertEqual(len(self.got), 40)
        self.assertEqual(diffs(self.got, self.exp), [])

    def test_counts(self):
        legs = [r for r in self.got if r["schema"] == m.LEG_OUT]
        tix = [r for r in self.got if r["schema"] == m.TICKET_OUT]
        slate = [r for r in self.got if r["schema"] == m.SLATE_OUT]
        self.assertEqual((len(legs), len(tix), len(slate)), (19, 20, 1))
        self.assertEqual(slate[0]["box_feed"], "DARK")
        self.assertEqual(slate[0]["rush_tickets"], 8)

    def test_dog_side_legs(self):
        dog = [(r["ticket"], r["unit"]) for r in self.got
               if r["schema"] == m.LEG_OUT and "RUSH_FLOOR_DOG_SIDE" in r["tags"]]
        self.assertEqual(dog, [
            ("D27_PROT_A_1000X", "TENTPOLLARD20"),
            ("D27_PROT_A_500X", "TENTPOLLARD20"),
            ("D27_PROT_B_250X", "TENTPOLLARD20"),
        ])
        per_ticket = {r["ticket"]: r["n_dog_side_floors"] for r in self.got
                      if r["schema"] == m.TICKET_OUT and r["n_dog_side_floors"] > 0}
        self.assertEqual(per_ticket, {"D27_PROT_A_1000X": 1, "D27_PROT_A_500X": 1, "D27_PROT_B_250X": 1})

    def test_split_files_match(self):
        parts = []
        for name in ("shadow_legs_2026-12-27.jsonl", "shadow_tickets_2026-12-27.jsonl",
                     "shadow_slate_2026-12-27.jsonl"):
            parts += m.load_jsonl(os.path.join(HERE, name))
        self.assertEqual(diffs(parts, self.exp), [])


class ShadowInvariants(unittest.TestCase):
    def test_no_row_ever_acts(self):
        for name in FIXTURES:
            got, _ = run_fixture(name)
            for r in got:
                if r["schema"] == m.LEG_OUT:
                    self.assertEqual((r["action"], r["leg_adjust_pp"], r["stake_change_usd"]), ("NONE", 0, 0))
                elif r["schema"] == m.TICKET_OUT:
                    self.assertEqual((r["action"], r["stake_change_usd"]), ("NONE", 0))

    def test_one_slate_row_last(self):
        for name in FIXTURES:
            got, _ = run_fixture(name)
            self.assertEqual(got[-1]["schema"], m.SLATE_OUT)
            self.assertEqual(len([r for r in got if r["schema"] == m.SLATE_OUT]), 1)


class V1DefectRegressions(unittest.TestCase):
    """Each case crashed or gave a wrong value in stage_tagger.jq (v1)."""

    def test_empty_slate_gives_one_slate_row(self):
        got, _ = run_fixture("fx_d1_empty_slate")
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["rush_ticket_legs"], 0)
        self.assertIsNone(got[0]["slate_date"])

    def test_no_stake_table_gives_null_shares(self):
        got, _ = run_fixture("fx_d2_no_stake_table")
        slate = got[-1]
        self.assertEqual(slate["n_tickets"], 0)
        self.assertIsNone(slate["slate_stake_usd"])
        self.assertIsNone(slate["units"][0]["ticket_share"])
        self.assertIsNone(slate["units"][0]["stake_share"])

    def test_unit_only_on_unstaked_ticket(self):
        got, _ = run_fixture("fx_d2b_unstaked_unit")
        units = {u["unit"]: u for u in got[-1]["units"]}
        self.assertIsNone(units["LVAJEANTY2"]["stake_usd"])
        self.assertIsNone(units["LVAJEANTY2"]["stake_share"])

    def test_missing_rung_token(self):
        got, _ = run_fixture("fx_d3_rung_token")
        self.assertIsNone(got[0]["rung"])

    def test_null_team_rush_leg(self):
        got, _ = run_fixture("fx_d4_null_team")
        self.assertEqual(got[0]["side_link"], "NONE")
        self.assertEqual(got[0]["box_status"], "NO_BOX_ROW")

    def test_pair_count_and_null_team_side_leg(self):
        got, _ = run_fixture("fx_d5_wrong_values")
        tix = {r["ticket"]: r for r in got if r["schema"] == m.TICKET_OUT}
        self.assertEqual(tix["W01_NO_LEG_PAIR_COUNT"]["n_opposing_floor_pairs"], 0)
        self.assertEqual(tix["W02_NULL_TEAM_SIDE_LEG"]["n_aligned"], 0)


class Helpers(unittest.TestCase):
    def test_r4(self):
        self.assertIsNone(m.r4(None))
        self.assertEqual(m.r4(2.4 - 1.8), 0.6)
        self.assertEqual(m.r4(0.123449), 0.1234)
        self.assertEqual(m.r4(0.123451), 0.1235)
        self.assertEqual(m.r4(-0.123451), -0.1235)

    def test_spread_side(self):
        self.assertEqual([m.spread_side(v) for v in (3, 2.5, -2.5, -3, None)],
                         ["fav", "pk", "pk", "dog", None])

    def test_box_flag(self):
        self.assertEqual([m.box_flag(v) for v in (-0.45, -0.44, 0.34, 0.35, None)],
                         ["LIGHT", "NEUTRAL", "NEUTRAL", "HEAVY", None])

    def test_leg_role(self):
        self.assertEqual(m.leg_role("no", 0.9, None), "no_ceiling")
        self.assertEqual(m.leg_role("yes", None, None), "unknown")
        self.assertEqual(m.leg_role("yes", 0.75, None), "floor")
        self.assertEqual(m.leg_role("yes", None, 0.9), "floor")
        self.assertEqual(m.leg_role("yes", 0.34, 0.9), "breakout")
        self.assertEqual(m.leg_role("yes", 0.5, None), "mid")

    def test_alias_and_numbers(self):
        self.assertEqual([m.alias(t) for t in ("JAC", "LAR", "WSH", "SF", None)],
                         ["JAX", "LA", "WAS", "SF", None])
        self.assertEqual([m.to_number(t) for t in ("30", "ABC", None)], [30, None, None])

    def test_jq_helpers(self):
        self.assertIsNone(m.jq_add([]))
        self.assertIsNone(m.jq_add([None, None]))
        self.assertEqual(m.jq_add([None, 2.5, None, 2.5]), 5.0)
        self.assertEqual(m.jq_unique(["b", None, 3, "a", 3]), [None, 3, "a", "b"])


if __name__ == "__main__":
    unittest.main()
