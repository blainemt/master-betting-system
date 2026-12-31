#!/usr/bin/env python3
"""Deterministic tests for Lane 98 independent audit of Lane 95 guard."""
from __future__ import annotations

import copy
import csv
import unittest
from datetime import date
from pathlib import Path

import audit_lane95 as guard

HERE = Path(__file__).resolve().parent


def valid(**values):
    return guard.make_case("unit", "unit", **values)


class TestScopeAndIndependence(unittest.TestCase):
    def test_twelve_pass_cases_cover_six_sports_and_two_platforms(self):
        passes = [c for c in guard.build_cases() if c["group"] == "pass"]
        self.assertEqual(len(passes), 12)
        self.assertEqual({c["sport"] for c in passes}, set(guard.CORE))
        self.assertEqual(
            {(c["sport"], c["platform"]) for c in passes},
            {(sport, platform) for sport in guard.CORE
             for platform in ("kalshi", "dabble")},
        )
        for case in passes:
            result = guard.evaluate_case(case)
            self.assertEqual(result["status"], "PAPER_PASS",
                             (case["case_id"], result))
            self.assertEqual(result["reasons"], [])
            self.assertFalse(result["live_placement"])

    def test_status_domain_no_live_path_and_independent_source(self):
        statuses = {guard.evaluate_case(c)["status"]
                    for c in guard.build_cases()}
        self.assertEqual(statuses, {"PAPER_PASS", "PAPER_REJECT"})
        self.assertFalse(guard.LIVE_PATH)
        self.assertFalse(guard.live_path_exists())
        self.assertFalse(guard.evaluate_case(valid())["live_placement"])
        source = (HERE / "audit_lane95.py").read_text(encoding="utf-8")
        for forbidden in (
            "audit_lane87", "audit_lane92", "placement_guard",
            "outputs/lane87", "outputs/lane92", "outputs/lane95",
            "sqlite3", "urllib", "requests", "socket", "subprocess",
        ):
            self.assertNotIn(forbidden, source)

    def test_deterministic_and_non_mutating(self):
        synthetic_case = guard.build_cases()[0]
        original = copy.deepcopy(synthetic_case)
        first = guard.evaluate_case(synthetic_case)
        second = guard.evaluate_case(synthetic_case)
        self.assertEqual(first, second)
        self.assertEqual(synthetic_case, original)
        self.assertEqual(first["reasons"], sorted(first["reasons"]))


class TestSportDateStakeProtected(unittest.TestCase):
    def test_core_six_sports_only(self):
        for sport in guard.EXCLUDED:
            result = guard.evaluate_case(valid(sport=sport))
            self.assertEqual(result["status"], "PAPER_REJECT")
            self.assertIn("SPORT_NOT_CORE6", result["reasons"])
        for sport in guard.CORE:
            self.assertEqual(
                guard.evaluate_case(valid(sport=sport))["status"],
                "PAPER_PASS",
            )
        self.assertIn("SPORT_NOT_CORE6",
                      guard.evaluate_case(valid(sport=42))["reasons"])

    def test_date_cutoff_holdout_and_parsing(self):
        self.assertEqual(
            guard.evaluate_case(valid(date_value="2026-12-26"))["status"],
            "PAPER_PASS",
        )
        self.assertEqual(
            guard.evaluate_case(valid(date_value=date(2026, 12, 26)))["status"],
            "PAPER_PASS",
        )
        for bad_day in ("2026-12-27", "2026-12-28", "2027-02-25"):
            self.assertIn(
                "DATE_AFTER_2026_12_26",
                guard.evaluate_case(valid(date_value=bad_day))["reasons"],
            )
        for holdout_day in ("2026-12-28", "2027-02-25"):
            self.assertIn(
                "HOLDOUT_WINDOW_BLOCKED",
                guard.evaluate_case(valid(date_value=holdout_day))["reasons"],
            )
        self.assertNotIn(
            "HOLDOUT_WINDOW_BLOCKED",
            guard.evaluate_case(valid(date_value="2026-12-27"))["reasons"],
        )
        for bad_day in ("2026-13-01", "2026-02-30", "2026-12-26T00:00:00",
                        "not-a-date", None):
            self.assertIn(
                "DATE_INVALID",
                guard.evaluate_case(valid(date_value=bad_day))["reasons"],
            )

    def test_stake_positive_finite_plain_dollars(self):
        for good in (1, 1.0, 5.5, 0.01):
            self.assertEqual(
                guard.evaluate_case(valid(stake_dollars=good))["status"],
                "PAPER_PASS",
            )
        for bad in (0, -1, -0.01, True, False, "5", None, [5],
                    float("nan"), float("inf"), float("-inf")):
            result = guard.evaluate_case(valid(stake_dollars=bad))
            self.assertEqual(result["status"], "PAPER_REJECT", repr(bad))
            self.assertIn("STAKE_NOT_POSITIVE_FINITE_DOLLARS",
                          result["reasons"])

    def test_platform_and_kalshi_protected_picks(self):
        for bad in (False, None, 0, "true"):
            result = guard.evaluate_case(
                valid(platform="kalshi", protected_picks=bad)
            )
            self.assertIn("KALSHI_PROTECTED_PICKS_REQUIRED",
                          result["reasons"])
        self.assertEqual(
            guard.evaluate_case(
                valid(platform="kalshi", protected_picks=True)
            )["status"],
            "PAPER_PASS",
        )
        missing = valid(platform="kalshi")
        missing.pop("protected_picks")
        self.assertIn("KALSHI_PROTECTED_PICKS_REQUIRED",
                      guard.evaluate_case(missing)["reasons"])
        self.assertEqual(
            guard.evaluate_case(valid(platform="dabble", leg_count=16,
                                      protected_picks=False))["status"],
            "PAPER_PASS",
        )
        for bad_platform in ("sportsbook", None, "KALSHI"):
            result = guard.evaluate_case(valid(platform=bad_platform))
            self.assertEqual(result["status"], "PAPER_REJECT")
            self.assertIn("PLATFORM_UNSUPPORTED", result["reasons"])
        no_legs = valid()
        no_legs["legs"] = []
        self.assertIn("LEGS_INVALID", guard.evaluate_case(no_legs)["reasons"])


class TestProtDabbleAndProbability(unittest.TestCase):
    def test_exact_prot_on_every_yes_player_prop(self):
        self.assertEqual(guard.evaluate_case(valid())["status"], "PAPER_PASS")
        for ticker in ("SYN-NBA-L98-00", "SYN-NBA-L98-00*prot",
                       "SYN-NBA-L98-00*PROTX", "SYN-NBA-L98-00PROT",
                       "SYN-NBA-L98-00*PROT "):
            leg = guard.make_leg(0, sport="NBA", ticker=ticker)
            result = guard.evaluate_case(valid(legs=[leg]))
            self.assertEqual(result["status"], "PAPER_REJECT", ticker)
            self.assertIn("YES_PROP_REQUIRES_EXACT_PROT",
                          result["reasons"])
        mixed = [guard.make_leg(0), guard.make_leg(1),
                 guard.make_leg(2, ticker="SYN-NBA-L98-02")]
        result = guard.evaluate_case(valid(legs=mixed))
        self.assertEqual(result["status"], "PAPER_REJECT")
        self.assertIn("YES_PROP_REQUIRES_EXACT_PROT", result["reasons"])
        for marker in ({"leg_type": "player_yes"}, {"player": "Audit Player"}):
            leg = guard.make_leg(0, is_player_prop=False,
                                 ticker="SYN-NBA-NO-TAG", **marker)
            self.assertIn(
                "YES_PROP_REQUIRES_EXACT_PROT",
                guard.evaluate_case(valid(legs=[leg]))["reasons"],
            )

    def test_no_prot_required_for_no_prop_or_game_line(self):
        no_leg = guard.make_leg(
            0, side="NO", lean="UNDER", line=3.5, main_line=3.0,
            is_player_prop=True, ticker="SYN-NBA-NO-PROT",
        )
        self.assertEqual(
            guard.evaluate_case(valid(legs=[no_leg]))["status"],
            "PAPER_PASS",
        )
        game = guard.make_leg(
            0, side="YES", lean="OVER", line=2.5, main_line=3.0,
            is_player_prop=False, ticker="SYN-NBA-TOTAL-1",
        )
        self.assertEqual(
            guard.evaluate_case(valid(legs=[game]))["status"],
            "PAPER_PASS",
        )

    def test_dabble_exactly_sixteen_legs_and_kalshi_lengths(self):
        self.assertEqual(
            guard.evaluate_case(valid(platform="dabble", leg_count=16))["status"],
            "PAPER_PASS",
        )
        for count in (0, 1, 15, 17, 32):
            result = guard.evaluate_case(
                valid(platform="dabble", leg_count=count)
            )
            self.assertEqual(result["status"], "PAPER_REJECT", count)
            if count == 0:
                self.assertIn("LEGS_INVALID", result["reasons"])
            self.assertIn("DABBLE_LEGS_NOT_16", result["reasons"])
        for count in (1, 3, 16, 45):
            self.assertEqual(
                guard.evaluate_case(
                    valid(platform="kalshi", leg_count=count)
                )["status"],
                "PAPER_PASS",
            )

    def test_probability_boundaries_pass(self):
        for prob, ask in ((0.85, 0.85), (0.90, 0.90),
                          (0.95, 0.90), (0.90, 0.85)):
            result = guard.evaluate_case(
                valid(legs=[guard.make_leg(0, model_prob=prob, ask=ask)])
            )
            self.assertEqual(result["status"], "PAPER_PASS", (prob, ask))

    def test_probability_invalid_types_and_nonfinite(self):
        for name, value in (("missing", None), ("string", "0.95"),
                            ("bool", True), ("nan", float("nan")),
                            ("inf", float("inf")),
                            ("neg_inf", float("-inf")),
                            ("above_one", 1.2), ("negative", -0.1)):
            leg = guard.make_leg(0)
            if name == "missing":
                leg.pop("model_prob")
            else:
                leg["model_prob"] = value
            result = guard.evaluate_case(valid(legs=[leg]))
            self.assertEqual(result["status"], "PAPER_REJECT", name)
            self.assertIn("MODEL_PROB_INVALID", result["reasons"])

    def test_probability_floor_ask_and_validity(self):
        floor = guard.evaluate_case(
            valid(legs=[guard.make_leg(0, model_prob=0.849, ask=0.80)])
        )
        self.assertIn("MODEL_PROB_BELOW_0_85", floor["reasons"])
        below_ask = guard.evaluate_case(
            valid(legs=[guard.make_leg(0, model_prob=0.90, ask=0.91)])
        )
        self.assertIn("MODEL_PROB_BELOW_ASK", below_ask["reasons"])
        zero = guard.evaluate_case(
            valid(legs=[guard.make_leg(0, model_prob=0.0, ask=0.85)])
        )
        self.assertIn("MODEL_PROB_BELOW_0_85", zero["reasons"])
        for ask in (0, 1, -0.1, 1.2, float("nan"), True, "0.9"):
            result = guard.evaluate_case(
                valid(legs=[guard.make_leg(0, ask=ask)])
            )
            self.assertIn("ASK_INVALID", result["reasons"])

    def test_every_leg_probability_checked(self):
        mixed_floor = [guard.make_leg(0),
                       guard.make_leg(1, model_prob=0.84, ask=0.80),
                       guard.make_leg(2)]
        self.assertIn(
            "MODEL_PROB_BELOW_0_85",
            guard.evaluate_case(valid(legs=mixed_floor))["reasons"],
        )
        mixed_ask = [guard.make_leg(0),
                     guard.make_leg(1, model_prob=0.90, ask=0.91)]
        self.assertIn(
            "MODEL_PROB_BELOW_ASK",
            guard.evaluate_case(valid(legs=mixed_ask))["reasons"],
        )


class TestDirectionAndDeliverables(unittest.TestCase):
    def test_valid_side_first_direction_and_game_line(self):
        over_yes = guard.make_leg(
            0, lean="OVER", side="YES", line=2.5, main_line=3.0,
        )
        under_no = guard.make_leg(
            1, lean="UNDER", side="NO", line=3.5, main_line=3.0,
            ticker="SYN-NBA-L98-NO",
        )
        self.assertEqual(
            guard.evaluate_case(valid(legs=[over_yes, under_no]))["status"],
            "PAPER_PASS",
        )
        game = guard.make_leg(
            0, lean="UNDER", side="NO", line=3.5, main_line=3.0,
            is_player_prop=False, ticker="SYN-NBA-TOTAL-2",
        )
        self.assertEqual(
            guard.evaluate_case(valid(legs=[game]))["status"],
            "PAPER_PASS",
        )

    def test_side_first_inversions_reject(self):
        for lean, side, line, code in (
            ("OVER", "NO", 2.5, "OVER_REQUIRES_YES"),
            ("UNDER", "YES", 3.5, "UNDER_REQUIRES_NO"),
        ):
            leg = guard.make_leg(
                0, lean=lean, side=side, line=line, main_line=3.0,
            )
            result = guard.evaluate_case(valid(legs=[leg]))
            self.assertEqual(result["status"], "PAPER_REJECT")
            self.assertIn(code, result["reasons"])

    def test_line_relationship_strict_lower_higher_alt(self):
        for lean, side, line, main, code in (
            ("OVER", "YES", 3.0, 3.0, "OVER_ALT_NOT_BELOW_MAIN"),
            ("OVER", "YES", 3.5, 3.0, "OVER_ALT_NOT_BELOW_MAIN"),
            ("UNDER", "NO", 3.0, 3.0, "UNDER_ALT_NOT_ABOVE_MAIN"),
            ("UNDER", "NO", 2.5, 3.0, "UNDER_ALT_NOT_ABOVE_MAIN"),
        ):
            leg = guard.make_leg(
                0, lean=lean, side=side, line=line, main_line=main,
            )
            result = guard.evaluate_case(valid(legs=[leg]))
            self.assertEqual(result["status"], "PAPER_REJECT")
            self.assertIn(code, result["reasons"])

    def test_invalid_direction_fields_and_every_leg(self):
        for values, code in (
            ({"lean": "UP"}, "LEAN_INVALID"),
            ({"side": "MAYBE"}, "SIDE_INVALID"),
            ({"line": float("nan")}, "LINE_INVALID"),
            ({"main_line": float("inf")}, "LINE_INVALID"),
        ):
            leg = guard.make_leg(0, **values)
            self.assertIn(
                code,
                guard.evaluate_case(valid(legs=[leg]))["reasons"],
            )
        mixed = [guard.make_leg(0),
                 guard.make_leg(1, lean="OVER", side="NO",
                                line=2.5, main_line=3.0)]
        self.assertEqual(
            guard.evaluate_case(valid(legs=mixed))["status"],
            "PAPER_REJECT",
        )

    def test_synthetic_case_counts_and_group_coverage(self):
        cases = guard.build_cases()
        self.assertEqual(len(cases), 44)
        groups = {}
        for case in cases:
            groups.setdefault(case["group"], []).append(case)
        self.assertEqual(len(groups["pass"]), 12)
        for group_name in ("sport", "date", "stake", "protected_picks",
                           "prot_tag", "dabble_legs", "model_prob",
                           "direction"):
            self.assertIn(group_name, groups)
            self.assertGreaterEqual(len(groups[group_name]), 2)
            for case in groups[group_name]:
                result = guard.evaluate_case(case)
                self.assertEqual(result["status"], "PAPER_REJECT")
                self.assertTrue(result["reasons"])
        counts = {
            status: sum(guard.evaluate_case(case)["status"] == status
                        for case in cases)
            for status in ("PAPER_PASS", "PAPER_REJECT")
        }
        self.assertEqual(counts, {"PAPER_PASS": 12, "PAPER_REJECT": 32})
        self.assertTrue(set(guard.CORE).issubset(
            {case["sport"] for case in cases}
        ))
        self.assertTrue(set(guard.EXCLUDED).issubset(
            {case["sport"] for case in cases}
        ))

    def test_csv_ledger_matches_guard_and_report_labels(self):
        csv_path = HERE / "placement_cases.csv"
        self.assertTrue(csv_path.is_file(),
                        "run audit_lane95.py --write-cases")
        with csv_path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 44)
        self.assertEqual(set(rows[0].keys()), set(guard.CSV_FIELDS))
        cases = {case["case_id"]: case for case in guard.build_cases()}
        self.assertEqual({row["case_id"] for row in rows}, set(cases))
        for row in rows:
            result = guard.evaluate_case(cases[row["case_id"]])
            self.assertEqual(row["actual_status"], result["status"])
            self.assertEqual(row["expected_status"], result["status"])
            self.assertEqual(row["reasons"], "|".join(result["reasons"]))
            self.assertIn(row["actual_status"],
                          ("PAPER_PASS", "PAPER_REJECT"))
        report = (HERE / "REPORT.md").read_text(encoding="utf-8")
        self.assertIn("SYNTHETIC", report.upper())
        self.assertIn("REPRODUCED", report)
        self.assertIn("no live placement path", report.lower())
        self.assertIn("Blaine", report)


if __name__ == "__main__":
    unittest.main(verbosity=2)
