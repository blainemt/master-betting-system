#!/usr/bin/env python3
"""Parity tests: cla336_rules.py against the jq goldens in tests/.

NOT executed in the build session (python3 was refused). Run with
    python3 -m unittest test_cla336_rules -v
from this folder, or  python3 cla336_rules.py --selftest
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla336_rules as m  # noqa: E402

T = os.path.join(HERE, "tests")


def L(name):
    return m.load_jsonl(os.path.join(T, name))


class TestRounding(unittest.TestCase):
    def test_r4_half_away_from_zero(self):
        self.assertEqual(m.r4(0.00005), 0.0001)
        self.assertEqual(m.r4(0.89996), 0.9)
        self.assertEqual(m.r4(0.99995), 1)
        self.assertIsNone(m.r4(None))

    def test_under_edge(self):
        # jq: (1 - 0.08) >= 0.92 is true
        self.assertTrue((1 - 0.08) >= 0.92)


class TestRules(unittest.TestCase):
    def test_v1_matches_golden(self):
        self.assertEqual(m.build_rules(L("fixture_feed.jsonl"), "v1"), L("expected_rules.jsonl"))

    def test_v2_matches_golden(self):
        self.assertEqual(m.build_rules(L("fixture_feed.jsonl"), "v2"), L("expected_rules_v2.jsonl"))

    def test_v2_keeps_anchor_when_second_rung_clears_85(self):
        rows = [r for r in m.build_rules(L("fixture_feed.jsonl"), "v2") if r["player"] == "Neutral Star"]
        self.assertEqual(sorted((r["role"], r["k"]) for r in rows),
                         [("FLOOR_90", 1), ("OVER_80", 2), ("UNDER_92", 6)])
        rows1 = [r for r in m.build_rules(L("fixture_feed.jsonl"), "v1") if r["player"] == "Neutral Star"]
        self.assertEqual(sorted((r["role"], r["k"]) for r in rows1), [("FLOOR_85", 2), ("UNDER_92", 6)])

    def test_s1_boundaries(self):
        rows = {(r["player"], r["role"]): r for r in m.build_rules(L("fixture_feed.jsonl"), "v2")}
        self.assertIn("S1_HIGH_RINK_THIN_FLOOR", rows[("Thin High", "FLOOR_90")]["shadow_flags"])
        self.assertIn("S1_HIGH_RINK_THIN_FLOOR", rows[("Kalshi Road", "FLOOR_90")]["shadow_flags"])  # v = 0.008 exactly
        self.assertNotIn("S1_HIGH_RINK_THIN_FLOOR", rows[("Exact Ninetythree", "FLOOR_90")]["shadow_flags"])
        self.assertNotIn("S1_HIGH_RINK_THIN_FLOOR", rows[("Thick High", "FLOOR_90")]["shadow_flags"])
        self.assertEqual(rows[("Exact Ninety", "FLOOR_90")]["rink_bucket"], "na")

    def test_null_rink_not_flagged_in_v2(self):
        v1 = {(r["player"], r["role"]): r for r in m.build_rules(L("fixture_feed.jsonl"), "v1")}
        v2 = {(r["player"], r["role"]): r for r in m.build_rules(L("fixture_feed.jsonl"), "v2")}
        self.assertIn("S2_ROAD_LOW_HOME_RINK_CEILING", v1[("Null Rink", "UNDER_92")]["shadow_flags"])
        self.assertEqual(v2[("Null Rink", "UNDER_92")]["shadow_flags"], [])

    def test_no_rink_action_and_no_stake(self):
        for v in ("v1", "v2"):
            for r in m.build_rules(L("fixture_feed.jsonl"), v):
                self.assertEqual(r["rink_action"], "NONE")
                self.assertEqual(r["stake_usd_change"], 0)
                self.assertEqual(r["p_used"], r["p_model"])
                self.assertTrue(r["prot_required_on_yes"])

    def test_defect_feed_v2(self):
        p = os.path.join(T, "expected_defect_rules_v2.jsonl")
        if os.path.exists(p):
            self.assertEqual(m.build_rules(L("defect_feed.jsonl"), "v2"), m.load_jsonl(p))


class TestLint(unittest.TestCase):
    def test_v1_matches_golden(self):
        self.assertEqual([m.lint_slip(s, "v1") for s in L("fixture_slips.jsonl")], L("expected_sliplint.jsonl"))

    def test_v2_matches_golden(self):
        self.assertEqual([m.lint_slip(s, "v2") for s in L("fixture_slips.jsonl")], L("expected_sliplint_v2.jsonl"))

    def test_defect_slips_v2(self):
        p = os.path.join(T, "expected_defect_sliplint_v2.jsonl")
        if os.path.exists(p):
            self.assertEqual([m.lint_slip(s, "v2") for s in L("defect_slips.jsonl")], m.load_jsonl(p))

    def test_v1_raises_where_jq_fails(self):
        slips = {s["slip_id"]: s for s in L("defect_slips.jsonl")}
        with self.assertRaises(ZeroDivisionError):
            m.lint_slip(slips["DX_P0"], "v1")
        with self.assertRaises(KeyError):
            m.lint_slip(slips["DX_NOLEGS"], "v1")


class TestGrade(unittest.TestCase):
    def test_v1_matches_golden(self):
        self.assertEqual(m.grade_rules(L("expected_rules.jsonl"), L("fixture_postmortem.jsonl"), "v1"),
                         L("expected_grade.jsonl"))

    def test_v2_matches_golden(self):
        self.assertEqual(m.grade_rules(L("expected_rules_v2.jsonl"), L("fixture_postmortem.jsonl"), "v2"),
                         L("expected_grade_v2.jsonl"))

    def test_dnp_and_missing_box_are_ungraded(self):
        rows = m.grade_rules(L("expected_rules_v2.jsonl"), L("fixture_postmortem.jsonl"), "v2")
        for r in rows:
            if r["grade_status"] != "GRADED" or r["actual_sog"] is None:
                self.assertIsNone(r["leg_hit"])
        self.assertTrue(any(r["grade_status"] == "NO_BOX" for r in rows))
        self.assertTrue(any(r["grade_status"] == "DNP" and r["actual_sog"] == 0 for r in rows))

    def test_defect_grade_v2(self):
        p = os.path.join(T, "expected_defect_grade_v2.jsonl")
        q = os.path.join(T, "expected_defect_rules_v2.jsonl")
        if os.path.exists(p) and os.path.exists(q):
            self.assertEqual(m.grade_rules(m.load_jsonl(q), L("defect_postmortem.jsonl"), "v2"), m.load_jsonl(p))


if __name__ == "__main__":
    unittest.main()
