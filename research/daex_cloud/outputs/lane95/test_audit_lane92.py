#!/usr/bin/env python3
"""Deterministic tests for Lane 95 independent audit of Lane 92 guard."""
from __future__ import annotations

import copy
import csv
import math
import unittest
from datetime import date
from pathlib import Path

import audit_lane92 as g

HERE = Path(__file__).resolve().parent


def valid(**kw):
    return g.case("unit", "unit", **kw)


class TestIndependentScope(unittest.TestCase):
    def test_twelve_pass_cases_six_sports_two_platforms(self):
        cases = g.build_synthetic_cases()
        passes = [c for c in cases if c["group"] == "pass"]
        self.assertEqual(len(passes), 12)
        self.assertEqual({c["sport"] for c in passes}, set(g.CORE_SPORTS))
        self.assertEqual({(c["sport"], c["platform"]) for c in passes},
                         {(s, p) for s in g.CORE_SPORTS for p in ("kalshi", "dabble")})
        for c in passes:
            r = g.validate_case(c)
            self.assertEqual(r["status"], "PAPER_PASS", (c["case_id"], r))
            self.assertEqual(r["reasons"], [])
            self.assertFalse(r["live_placement"])

    def test_status_domain_no_live_path_and_source_independence(self):
        self.assertEqual({g.validate_case(c)["status"] for c in g.build_synthetic_cases()},
                         {"PAPER_PASS", "PAPER_REJECT"})
        self.assertFalse(g.LIVE_PATH_EXISTS)
        self.assertFalse(g.any_live_placement_path())
        self.assertFalse(g.validate_case(valid())["live_placement"])
        source = (HERE / "audit_lane92.py").read_text(encoding="utf-8")
        for forbidden in ("audit_lane87", "placement_guard", "outputs/lane87",
                          "outputs/lane92", "sqlite3", "urllib", "requests",
                          "socket", "subprocess"):
            self.assertNotIn(forbidden, source)

    def test_deterministic_and_non_mutating(self):
        c = g.build_synthetic_cases()[0]
        before = copy.deepcopy(c)
        r1 = g.validate_case(c)
        r2 = g.validate_case(c)
        self.assertEqual(r1, r2)
        self.assertEqual(c, before)
        self.assertEqual(r1["reasons"], sorted(r1["reasons"]))


class TestSportDateStakeProtected(unittest.TestCase):
    def test_sport_core_six_only(self):
        for s in g.NON_CORE_SPORTS:
            r = g.validate_case(valid(sport=s))
            self.assertEqual(r["status"], "PAPER_REJECT")
            self.assertIn("SPORT_NOT_CORE6", r["reasons"])
        for s in g.CORE_SPORTS:
            self.assertEqual(g.validate_case(valid(sport=s))["status"], "PAPER_PASS")
        self.assertIn("SPORT_NOT_CORE6", g.validate_case(valid(sport=7))["reasons"])

    def test_date_cutoff_holdout_and_parsing(self):
        self.assertEqual(g.validate_case(valid(day="2026-12-26"))["status"], "PAPER_PASS")
        self.assertEqual(g.validate_case(valid(day=date(2026, 12, 26)))[ "status"], "PAPER_PASS")
        for d in ("2026-12-27", "2026-12-28", "2027-02-25"):
            self.assertIn("DATE_AFTER_2026_12_26",
                          g.validate_case(valid(day=d))["reasons"])
        self.assertIn("HOLDOUT_WINDOW_BLOCKED",
                      g.validate_case(valid(day="2026-12-28"))["reasons"])
        for bad in ("2026-13-01", "2026-02-30", "2026-12-26T00:00:00", "bad", None):
            self.assertIn("DATE_INVALID", g.validate_case(valid(day=bad))["reasons"])

    def test_stake_positive_finite_non_bool_dollars(self):
        for good in (1, 1.0, 5.5, 0.01):
            self.assertEqual(g.validate_case(valid(stake_dollars=good))["status"], "PAPER_PASS")
        for bad in (0, -1, -0.01, True, False, "5", None, [5],
                    float("nan"), float("inf"), float("-inf")):
            r = g.validate_case(valid(stake_dollars=bad))
            self.assertEqual(r["status"], "PAPER_REJECT", repr(bad))
            self.assertIn("STAKE_INVALID", r["reasons"])

    def test_kalshi_protected_picks_enabled(self):
        for bad in (False, None, 0, "true"):
            self.assertIn("PROTECTED_PICKS_DISABLED",
                          g.validate_case(valid(platform="kalshi", protected_picks=bad))["reasons"])
        self.assertEqual(g.validate_case(valid(platform="kalshi", protected_picks=True))["status"],
                         "PAPER_PASS")
        c = valid(platform="kalshi")
        c.pop("protected_picks")
        self.assertIn("PROTECTED_PICKS_DISABLED", g.validate_case(c)["reasons"])


class TestProtDabbleProbability(unittest.TestCase):
    def test_prot_tag_exact_on_every_yes_player_prop(self):
        self.assertEqual(g.validate_case(valid())["status"], "PAPER_PASS")
        for t in ("KXNBA-L95-00", "KXNBA-L95-00*prot", "KXNBA-L95-00*PROTX",
                  "KXNBA-L95-00PROT", "KXNBA-L95-00*PROT "):
            l = g.leg(0, sport="NBA", ticker=t)
            r = g.validate_case(valid(legs=[l]))
            self.assertEqual(r["status"], "PAPER_REJECT", t)
            self.assertIn("YES_PROP_MISSING_EXACT_PROT_TAG", r["reasons"])
        mixed = [g.leg(0), g.leg(1), g.leg(2, ticker="KXNBA-L95-02")]
        r = g.validate_case(valid(legs=mixed))
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("YES_PROP_MISSING_EXACT_PROT_TAG", r["reasons"])

    def test_no_prot_needed_for_no_prop_or_game_line(self):
        no = g.leg(0, side="NO", lean="UNDER", line=3.5, main_line=3.0,
                   is_player_prop=True, ticker="KXNBA-L95-NO")
        self.assertEqual(g.validate_case(valid(legs=[no]))["status"], "PAPER_PASS")
        game = g.leg(0, side="YES", lean="OVER", line=2.5, main_line=3.0,
                     is_player_prop=False, ticker="KXNBA-TOTAL-1")
        self.assertEqual(g.validate_case(valid(legs=[game]))["status"], "PAPER_PASS")

    def test_dabble_exactly_16_legs_kalshi_lengths(self):
        self.assertEqual(g.validate_case(valid(platform="dabble", count=16))["status"], "PAPER_PASS")
        for n in (0, 1, 15, 17, 32):
            r = g.validate_case(valid(platform="dabble", count=n))
            self.assertEqual(r["status"], "PAPER_REJECT", n)
            if n == 0:
                self.assertIn("LEGS_INVALID", r["reasons"])
            else:
                self.assertIn("DABBLE_NOT_16_LEGS", r["reasons"])
        for n in (1, 3, 16, 45):
            self.assertEqual(g.validate_case(valid(platform="kalshi", count=n))["status"], "PAPER_PASS")

    def test_model_prob_boundaries_pass(self):
        for p, ask in ((0.85, 0.85), (0.90, 0.90), (0.95, 0.90), (0.90, 0.85)):
            r = g.validate_case(valid(legs=[g.leg(0, model_prob=p, ask=ask)]))
            self.assertEqual(r["status"], "PAPER_PASS", (p, ask))

    def test_model_prob_invalid_types_and_nonfinite(self):
        for name, val in (("missing", None), ("string", "0.95"), ("bool", True),
                          ("nan", float("nan")), ("inf", float("inf")),
                          ("neg_inf", float("-inf")), ("above_one", 1.2),
                          ("negative", -0.1)):
            l = g.leg(0)
            if name == "missing":
                l.pop("model_prob")
            else:
                l["model_prob"] = val
            r = g.validate_case(valid(legs=[l]))
            self.assertEqual(r["status"], "PAPER_REJECT", name)
            self.assertIn("MODEL_PROB_INVALID", r["reasons"])

    def test_model_prob_floor_ask_and_ask_validity(self):
        r1 = g.validate_case(valid(legs=[g.leg(0, model_prob=0.849, ask=0.80)]))
        self.assertIn("MODEL_PROB_BELOW_0_85", r1["reasons"])
        r2 = g.validate_case(valid(legs=[g.leg(0, model_prob=0.90, ask=0.91)]))
        self.assertIn("MODEL_PROB_BELOW_ASK", r2["reasons"])
        r0 = g.validate_case(valid(legs=[g.leg(0, model_prob=0.0, ask=0.85)]))
        self.assertIn("MODEL_PROB_BELOW_0_85", r0["reasons"])
        for ask in (0, 1, -0.1, 1.2, float("nan"), True, "0.9"):
            r = g.validate_case(valid(legs=[g.leg(0, ask=ask)]))
            self.assertIn("ASK_INVALID", r["reasons"])

    def test_every_leg_probability_checked(self):
        mixed = [g.leg(0), g.leg(1, model_prob=0.84, ask=0.80), g.leg(2)]
        self.assertIn("MODEL_PROB_BELOW_0_85", g.validate_case(valid(legs=mixed))["reasons"])
        mixed2 = [g.leg(0), g.leg(1, model_prob=0.90, ask=0.91)]
        self.assertIn("MODEL_PROB_BELOW_ASK", g.validate_case(valid(legs=mixed2))["reasons"])


class TestDirectionAndDeliverables(unittest.TestCase):
    def test_valid_side_first_direction_and_game_line(self):
        a = g.leg(0, lean="OVER", side="YES", line=2.5, main_line=3.0)
        b = g.leg(1, lean="UNDER", side="NO", line=3.5, main_line=3.0,
                  ticker="KXNBA-L95-NO")
        self.assertEqual(g.validate_case(valid(legs=[a, b]))["status"], "PAPER_PASS")
        game = g.leg(0, lean="UNDER", side="NO", line=3.5, main_line=3.0,
                     is_player_prop=False, ticker="KXNBA-TOTAL-2")
        self.assertEqual(g.validate_case(valid(legs=[game]))["status"], "PAPER_PASS")

    def test_side_first_inversions_reject(self):
        for lean, side, line, code in (("OVER", "NO", 2.5, "SIDE_FIRST_OVER_NOT_YES"),
                                       ("UNDER", "YES", 3.5, "SIDE_FIRST_UNDER_NOT_NO")):
            l = g.leg(0, lean=lean, side=side, line=line, main_line=3.0)
            r = g.validate_case(valid(legs=[l]))
            self.assertEqual(r["status"], "PAPER_REJECT")
            self.assertIn(code, r["reasons"])

    def test_line_relation_strict_lower_higher_alt(self):
        for lean, side, line, main, code in (
            ("OVER", "YES", 3.0, 3.0, "OVER_LINE_NOT_LOWER"),
            ("OVER", "YES", 3.5, 3.0, "OVER_LINE_NOT_LOWER"),
            ("UNDER", "NO", 3.0, 3.0, "UNDER_LINE_NOT_HIGHER"),
            ("UNDER", "NO", 2.5, 3.0, "UNDER_LINE_NOT_HIGHER"),
        ):
            l = g.leg(0, lean=lean, side=side, line=line, main_line=main)
            r = g.validate_case(valid(legs=[l]))
            self.assertEqual(r["status"], "PAPER_REJECT")
            self.assertIn(code, r["reasons"])

    def test_invalid_direction_fields_and_every_leg(self):
        for kw, code in (({"lean": "SIDE"}, "LEAN_INVALID"),
                         ({"side": "NOPE"}, "SIDE_INVALID"),
                         ({"line": float("nan")}, "LINE_INVALID"),
                         ({"main_line": float("inf")}, "LINE_INVALID")):
            l = g.leg(0, **kw)
            self.assertIn(code, g.validate_case(valid(legs=[l]))["reasons"])
        mixed = [g.leg(0), g.leg(1, lean="OVER", side="NO", line=2.5, main_line=3.0)]
        self.assertEqual(g.validate_case(valid(legs=mixed))["status"], "PAPER_REJECT")

    def test_synthetic_counts_and_group_coverage(self):
        cases = g.build_synthetic_cases()
        self.assertEqual(len(cases), 44)
        groups = {}
        for c in cases:
            groups.setdefault(c["group"], []).append(c)
        self.assertEqual(len(groups["pass"]), 12)
        for grp in ("sport", "date", "stake", "protected_picks", "prot_tag",
                    "dabble_legs", "model_prob", "direction"):
            self.assertIn(grp, groups)
            self.assertGreaterEqual(len(groups[grp]), 2)
            for c in groups[grp]:
                res = g.validate_case(c)
                self.assertEqual(res["status"], "PAPER_REJECT")
                self.assertTrue(res["reasons"])
        counts = {st: sum(g.validate_case(c)["status"] == st for c in cases)
                  for st in ("PAPER_PASS", "PAPER_REJECT")}
        self.assertEqual(counts, {"PAPER_PASS": 12, "PAPER_REJECT": 32})
        self.assertTrue(set(g.CORE_SPORTS).issubset({c["sport"] for c in cases}))
        self.assertTrue(set(g.NON_CORE_SPORTS).issubset({c["sport"] for c in cases}))

    def test_csv_matches_guard_and_report_labels(self):
        p = HERE / "placement_cases.csv"
        self.assertTrue(p.is_file(), "run audit_lane92.py --write-cases")
        with p.open(encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), 44)
        self.assertEqual(set(rows[0].keys()), set(g.CSV_COLUMNS))
        cases = {c["case_id"]: c for c in g.build_synthetic_cases()}
        self.assertEqual({r["case_id"] for r in rows}, set(cases))
        for row in rows:
            res = g.validate_case(cases[row["case_id"]])
            self.assertEqual(row["status"], res["status"])
            self.assertEqual(row["expected_status"], res["status"])
            self.assertEqual(row["reasons"], "|".join(res["reasons"]))
            self.assertIn(row["status"], ("PAPER_PASS", "PAPER_REJECT"))
        report = (HERE / "REPORT.md").read_text(encoding="utf-8")
        self.assertIn("SYNTHETIC", report.upper())
        self.assertIn("REPRODUCED", report)
        self.assertIn("no live placement path", report.lower())
        self.assertIn("Blaine", report)


if __name__ == "__main__":
    unittest.main(verbosity=2)
