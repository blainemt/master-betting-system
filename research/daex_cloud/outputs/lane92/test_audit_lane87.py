#!/usr/bin/env python3
"""Deterministic tests for Lane 92 independent audit of Lane 87 guard."""
from __future__ import annotations

import copy
import csv
import math
import unittest
from datetime import date
from pathlib import Path

import audit_lane87 as a

HERE = Path(__file__).resolve().parent


def valid(**kw):
    return a.mk_case("unit", "unit", **kw)


class TestScopeAndNoLivePath(unittest.TestCase):
    def test_pass_cases_six_sports_two_platforms(self):
        cases = a.build_cases()
        passes = [c for c in cases if c["group"] == "pass"]
        self.assertEqual(len(passes), 12)
        self.assertEqual({c["sport"] for c in passes}, set(a.CORE))
        self.assertEqual({(c["sport"], c["platform"]) for c in passes},
                         {(s, p) for s in a.CORE for p in ("kalshi", "dabble")})
        for c in passes:
            r = a.audit_case(c)
            self.assertEqual(r["status"], "PAPER_PASS", (c["case_id"], r))
            self.assertEqual(r["reasons"], [])
            self.assertFalse(r["live_placement"])

    def test_status_domain_no_live_path_and_independence(self):
        self.assertEqual({"PAPER_PASS", "PAPER_REJECT"},
                         {a.audit_case(c)["status"] for c in a.build_cases()})
        self.assertFalse(a.LIVE_ENABLED)
        self.assertFalse(a.has_live_placement_path())
        self.assertFalse(a.audit_case(valid())["live_placement"])
        source = (HERE / "audit_lane87.py").read_text(encoding="utf-8")
        for forbidden in ("placement_guard", "outputs/lane87", "sqlite3", "urllib",
                          "requests", "socket", "subprocess"):
            self.assertNotIn(forbidden, source)

    def test_deterministic_no_input_mutation(self):
        case = a.build_cases()[0]
        snap = copy.deepcopy(case)
        self.assertEqual(a.audit_case(case), a.audit_case(case))
        self.assertEqual(case, snap)
        self.assertEqual(a.audit_case(case)["reasons"],
                         sorted(a.audit_case(case)["reasons"]))


class TestSportDateStakeProtected(unittest.TestCase):
    def test_core_sports_only(self):
        for s in a.NON_CORE:
            r = a.audit_case(valid(sport=s))
            self.assertEqual(r["status"], "PAPER_REJECT")
            self.assertIn("SPORT_NOT_CORE6", r["reasons"])
        for s in a.CORE:
            self.assertEqual(a.audit_case(valid(sport=s))["status"], "PAPER_PASS")
        self.assertIn("SPORT_NOT_CORE6", a.audit_case(valid(sport=42))["reasons"])

    def test_date_cutoff_holdout_and_format(self):
        self.assertEqual(a.audit_case(valid(date_value="2026-12-26"))["status"], "PAPER_PASS")
        self.assertEqual(a.audit_case(valid(date_value=date(2026, 12, 26)))["status"], "PAPER_PASS")
        for bad in ("2026-12-27", "2026-12-28", "2027-01-01"):
            r = a.audit_case(valid(date_value=bad))
            self.assertIn("DATE_AFTER_2026_12_26", r["reasons"])
        r28 = a.audit_case(valid(date_value="2026-12-28"))
        self.assertIn("HOLDOUT_WINDOW_BLOCKED", r28["reasons"])
        for bad in ("2026-13-01", "2026-02-30", "2026-12-26T00:00:00", "nope", None):
            self.assertIn("DATE_INVALID", a.audit_case(valid(date_value=bad))["reasons"])

    def test_stake_positive_finite_dollars(self):
        for good in (1, 1.0, 5.5, 0.01):
            self.assertEqual(a.audit_case(valid(stake_dollars=good))["status"], "PAPER_PASS")
        for bad in (0, -1, -0.01, True, False, "5", "garbage", None,
                    float("nan"), float("inf"), float("-inf"), [5]):
            r = a.audit_case(valid(stake_dollars=bad))
            self.assertEqual(r["status"], "PAPER_REJECT", repr(bad))
            self.assertIn("STAKE_NOT_POSITIVE_FINITE_DOLLARS", r["reasons"])

    def test_protected_picks_kalshi_enabled(self):
        for bad in (False, None, 0, "true"):
            self.assertIn("PROTECTED_PICKS_DISABLED",
                          a.audit_case(valid(platform="kalshi", protected_picks=bad))["reasons"])
        self.assertEqual(a.audit_case(valid(platform="kalshi", protected_picks=True))["status"],
                         "PAPER_PASS")
        missing = valid(platform="kalshi")
        missing.pop("protected_picks")
        self.assertIn("PROTECTED_PICKS_DISABLED", a.audit_case(missing)["reasons"])


class TestProtTagDabbleProbability(unittest.TestCase):
    def test_prot_tag_exact_and_every_yes_player_prop(self):
        self.assertEqual(a.audit_case(valid())["status"], "PAPER_PASS")
        for ticker in ("KXNBA-AUDIT-00", "KXNBA-AUDIT-00*prot", "KXNBA-AUDIT-00*PROTX",
                       "KXNBA-AUDIT-00PROT", "KXNBA-AUDIT-00*PROT "):
            leg = a.mk_leg(0, sport="NBA", ticker=ticker)
            r = a.audit_case(valid(legs=[leg]))
            self.assertEqual(r["status"], "PAPER_REJECT", ticker)
            self.assertIn("YES_PROP_PROT_TAG_MISSING_OR_NOT_EXACT", r["reasons"])
        mixed = [a.mk_leg(0), a.mk_leg(1), a.mk_leg(2, ticker="KXNBA-AUDIT-02")]
        r = a.audit_case(valid(legs=mixed))
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("YES_PROP_PROT_TAG_MISSING_OR_NOT_EXACT", r["reasons"])

    def test_no_prot_required_for_no_prop_or_game_line(self):
        no_leg = a.mk_leg(0, side="NO", lean="UNDER", line=3.5, main_line=3.0,
                          is_player_prop=True, ticker="KXNBA-AUDIT-NO")
        self.assertEqual(a.audit_case(valid(legs=[no_leg]))["status"], "PAPER_PASS")
        game = a.mk_leg(0, side="YES", lean="OVER", line=2.5, main_line=3.0,
                        is_player_prop=False, ticker="KXNBA-TOTAL-1")
        self.assertEqual(a.audit_case(valid(legs=[game]))["status"], "PAPER_PASS")

    def test_dabble_exact_16_and_kalshi_lengths(self):
        self.assertEqual(a.audit_case(valid(platform="dabble", leg_count=16))["status"], "PAPER_PASS")
        for n in (0, 1, 15, 17, 32):
            r = a.audit_case(valid(platform="dabble", leg_count=n))
            self.assertEqual(r["status"], "PAPER_REJECT", n)
            if n == 0:
                self.assertIn("LEGS_MISSING", r["reasons"])
            else:
                self.assertIn("DABBLE_NOT_16_LEGS", r["reasons"])
        for n in (1, 3, 16, 45):
            self.assertEqual(a.audit_case(valid(platform="kalshi", leg_count=n))["status"], "PAPER_PASS")

    def test_model_probability_boundaries_and_floor_ask(self):
        for p, ask in ((0.85, 0.85), (0.90, 0.90), (0.95, 0.90), (0.90, 0.85)):
            self.assertEqual(a.audit_case(valid(legs=[a.mk_leg(0, model_prob=p, ask=ask)]))["status"],
                             "PAPER_PASS", (p, ask))
        for p, ask, code in ((0.84, 0.80, "MODEL_PROB_BELOW_0_85"),
                             (0.90, 0.91, "MODEL_PROB_BELOW_ASK")):
            r = a.audit_case(valid(legs=[a.mk_leg(0, model_prob=p, ask=ask)]))
            self.assertEqual(r["status"], "PAPER_REJECT")
            self.assertIn(code, r["reasons"])

    def test_model_probability_missing_invalid_types_and_nonfinite(self):
        for name, val in (("missing", None), ("string", "0.95"), ("bool", True),
                          ("nan", float("nan")), ("inf", float("inf")),
                          ("neg_inf", float("-inf")), ("above_one", 1.2),
                          ("negative", -0.1)):
            leg = a.mk_leg(0)
            if name == "missing":
                leg.pop("model_prob")
            else:
                leg["model_prob"] = val
            r = a.audit_case(valid(legs=[leg]))
            self.assertEqual(r["status"], "PAPER_REJECT", name)
            self.assertIn("MODEL_PROB_INVALID", r["reasons"])
        r_zero = a.audit_case(valid(legs=[a.mk_leg(0, model_prob=0.0, ask=0.85)]))
        self.assertEqual(r_zero["status"], "PAPER_REJECT")
        self.assertIn("MODEL_PROB_BELOW_0_85", r_zero["reasons"])
        for ask in (0, 1, -0.1, 1.2, float("nan"), True, "0.9"):
            r = a.audit_case(valid(legs=[a.mk_leg(0, ask=ask)]))
            self.assertIn("ASK_INVALID", r["reasons"])

    def test_every_leg_probability_checked(self):
        legs = [a.mk_leg(0), a.mk_leg(1, model_prob=0.84, ask=0.80), a.mk_leg(2)]
        self.assertIn("MODEL_PROB_BELOW_0_85", a.audit_case(valid(legs=legs))["reasons"])
        legs2 = [a.mk_leg(0), a.mk_leg(1, model_prob=0.90, ask=0.91)]
        self.assertIn("MODEL_PROB_BELOW_ASK", a.audit_case(valid(legs=legs2))["reasons"])


class TestDirectionAndOutputs(unittest.TestCase):
    def test_valid_side_first_mapping_and_game_line(self):
        over_yes = a.mk_leg(0, lean="OVER", side="YES", line=2.5, main_line=3.0)
        under_no = a.mk_leg(1, lean="UNDER", side="NO", line=3.5, main_line=3.0,
                            ticker="KXNBA-AUDIT-NO")
        self.assertEqual(a.audit_case(valid(legs=[over_yes, under_no]))["status"], "PAPER_PASS")
        game = a.mk_leg(0, lean="UNDER", side="NO", line=3.5, main_line=3.0,
                        is_player_prop=False, ticker="KXNBA-TOTAL-2")
        self.assertEqual(a.audit_case(valid(legs=[game]))["status"], "PAPER_PASS")

    def test_side_mapping_inversions_reject(self):
        for lean, side, line, code in (("OVER", "NO", 2.5, "SIDE_FIRST_OVER_MUST_BE_YES"),
                                       ("UNDER", "YES", 3.5, "SIDE_FIRST_UNDER_MUST_BE_NO")):
            leg = a.mk_leg(0, lean=lean, side=side, line=line, main_line=3.0)
            r = a.audit_case(valid(legs=[leg]))
            self.assertEqual(r["status"], "PAPER_REJECT")
            self.assertIn(code, r["reasons"])

    def test_line_relationship_strict_lower_higher_alt(self):
        for lean, side, line, main, code in (
            ("OVER", "YES", 3.0, 3.0, "OVER_NOT_LOWER_ALT_LINE"),
            ("OVER", "YES", 3.5, 3.0, "OVER_NOT_LOWER_ALT_LINE"),
            ("UNDER", "NO", 3.0, 3.0, "UNDER_NOT_HIGHER_ALT_LINE"),
            ("UNDER", "NO", 2.5, 3.0, "UNDER_NOT_HIGHER_ALT_LINE"),
        ):
            leg = a.mk_leg(0, lean=lean, side=side, line=line, main_line=main)
            r = a.audit_case(valid(legs=[leg]))
            self.assertEqual(r["status"], "PAPER_REJECT")
            self.assertIn(code, r["reasons"])

    def test_invalid_direction_fields_and_every_leg(self):
        for kw, code in (({"lean": "UP"}, "LEAN_INVALID"),
                         ({"side": "MAYBE"}, "SIDE_INVALID"),
                         ({"line": float("nan")}, "LINE_INVALID"),
                         ({"main_line": float("inf")}, "LINE_INVALID")):
            leg = a.mk_leg(0, **kw)
            self.assertIn(code, a.audit_case(valid(legs=[leg]))["reasons"])
        mixed = [a.mk_leg(0), a.mk_leg(1, lean="OVER", side="NO", line=2.5, main_line=3.0)]
        self.assertEqual(a.audit_case(valid(legs=mixed))["status"], "PAPER_REJECT")

    def test_synthetic_case_coverage_and_counts(self):
        cases = a.build_cases()
        self.assertEqual(len(cases), 44)
        groups = {}
        for c in cases:
            groups.setdefault(c["group"], []).append(c)
        self.assertEqual(len(groups["pass"]), 12)
        for g in ("sport", "date", "stake", "protected_picks", "prot_tag",
                  "dabble_legs", "model_prob", "direction"):
            self.assertIn(g, groups)
            self.assertGreaterEqual(len(groups[g]), 2)
            for c in groups[g]:
                self.assertEqual(a.audit_case(c)["status"], "PAPER_REJECT")
                self.assertTrue(a.audit_case(c)["reasons"])
        counts = {st: sum(a.audit_case(c)["status"] == st for c in cases)
                  for st in ("PAPER_PASS", "PAPER_REJECT")}
        self.assertEqual(counts, {"PAPER_PASS": 12, "PAPER_REJECT": 32})
        self.assertTrue(set(a.CORE).issubset({c["sport"] for c in cases}))
        self.assertTrue(set(a.NON_CORE).issubset({c["sport"] for c in cases}))

    def test_csv_ledger_matches_and_report_labels(self):
        csv_path = HERE / "placement_cases.csv"
        self.assertTrue(csv_path.is_file(), "run audit_lane87.py --write-cases")
        with csv_path.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 44)
        self.assertEqual(set(rows[0].keys()), set(a.FIELDS))
        cases = {c["case_id"]: c for c in a.build_cases()}
        self.assertEqual({r["case_id"] for r in rows}, set(cases))
        for row in rows:
            res = a.audit_case(cases[row["case_id"]])
            self.assertEqual(row["actual_status"], res["status"])
            self.assertEqual(row["expected_status"], res["status"])
            self.assertEqual(row["reasons"], "|".join(res["reasons"]))
            self.assertIn(row["actual_status"], ("PAPER_PASS", "PAPER_REJECT"))
        report = (HERE / "REPORT.md").read_text(encoding="utf-8")
        self.assertIn("SYNTHETIC", report.upper())
        self.assertIn("REPRODUCED", report)
        self.assertIn("no live placement path", report.lower())
        self.assertIn("Blaine", report)


if __name__ == "__main__":
    unittest.main(verbosity=2)
