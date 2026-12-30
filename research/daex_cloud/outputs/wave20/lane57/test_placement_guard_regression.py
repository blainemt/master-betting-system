#!/usr/bin/env python3
"""Deterministic tests for Lane 57 synthetic placement-path guard regression."""

from __future__ import annotations

import datetime as dt
import math
import unittest

import placement_guard_regression as guard


def make_case(**overrides) -> guard.GuardCase:
    values = {
        "case_id": "TEST-001",
        "synthetic": "SYNTHETIC",
        "sport": "NBA",
        "date": dt.date(2026, 11, 15),
        "route": "KALSHI",
        "stake": 10.0,
        "side": "YES",
        "is_player_prop": True,
        "prot_tag": "*PROT",
        "fill_fair": 0.60,
        "legs": 1,
        "evaluated_in_dabble16_context": False,
        "protected_picks_enabled": True,
        "safer_rung_capped": False,
        "safer_rung_player": "SYN-P-1",
        "selected_player": "SYN-P-1",
        "safer_rung_tier": "TIER_1",
        "selected_rung_tier": "TIER_1",
        "scenario": "unit_test",
    }
    values.update(overrides)
    return guard.GuardCase(**values)


def classify_reasons(case: guard.GuardCase) -> list[str]:
    return list(guard.classify_case(case)["reason_codes"])


class Lane57GuardTests(unittest.TestCase):
    def test_core_sports_exact_and_non_core_rejected(self):
        self.assertEqual(
            guard.CORE_SPORTS,
            ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"),
        )
        for sport in guard.CORE_SPORTS:
            self.assertEqual(guard.validate_sport(sport.lower()), sport)
        for sport in ("SOC", "SOCCER", "TEN", "TENNIS", "UFC", "MMA", ""):
            with self.assertRaisesRegex(ValueError, "unsupported sport"):
                guard.validate_sport(sport)
        for sport in ("SOC", "TENNIS", "UFC"):
            result = guard.classify_case(make_case(sport=sport))
            self.assertEqual(result["row_status"], guard.PAPER_REJECT)
            self.assertIn("unsupported_sport", result["reason_codes"])

    def test_generated_cases_labeled_synthetic_core_sport_and_date_gated(self):
        cases_by_sport = guard.generate_all_cases()
        for sport in guard.CORE_SPORTS:
            cases = cases_by_sport[sport]
            self.assertEqual(len(cases), 8)
            for case in cases:
                self.assertEqual(case.synthetic, "SYNTHETIC")
                self.assertEqual(case.sport, sport)
                self.assertLessEqual(case.date, dt.date(2026, 12, 26))
                self.assertLess(case.date, guard.HOLDOUT_START)
                self.assertIn(case.route, guard.ROUTES)

    def test_holdout_and_post_ceiling_dates_rejected(self):
        for bad in ("2026-12-28", "2027-01-15", "2027-02-25"):
            result = guard.classify_case(make_case(date=dt.date.fromisoformat(bad)))
            self.assertEqual(result["row_status"], guard.PAPER_REJECT)
            self.assertIn("prohibited_holdout_date", result["reason_codes"])
        for bad in ("2026-12-27", "2027-02-26"):
            result = guard.classify_case(make_case(date=dt.date.fromisoformat(bad)))
            self.assertEqual(result["row_status"], guard.PAPER_REJECT)
            self.assertIn("post_synthetic_ceiling_date", result["reason_codes"])
        result = guard.classify_case(make_case(date="2026-11-15"))
        self.assertIn("invalid_date", result["reason_codes"])

    def test_generated_counts_overall_and_by_sport_with_valid_controls(self):
        cases_by_sport = guard.generate_all_cases()
        all_cases = [case for sport in guard.CORE_SPORTS for case in cases_by_sport[sport]]
        analysis = guard.analyze_cases(all_cases)
        self.assertEqual(analysis["overall"]["total"], 48)
        self.assertEqual(analysis["overall"][guard.PAPER_PASS], 24)
        self.assertEqual(analysis["overall"][guard.PAPER_REJECT], 24)
        for sport in guard.CORE_SPORTS:
            row = analysis["by_sport"][sport]
            self.assertEqual(row["total"], 8)
            self.assertEqual(row[guard.PAPER_PASS], 4)
            self.assertEqual(row[guard.PAPER_REJECT], 4)
            passes = [
                case for case in cases_by_sport[sport]
                if guard.classify_case(case)["row_status"] == guard.PAPER_PASS
            ]
            self.assertEqual(len(passes), 4)
            self.assertTrue(all(case.sport == sport for case in passes))

    def test_stake_rejects_nan_inf_zero_negative_bool_and_non_numeric(self):
        cases = [
            (math.nan, "stake_nan_inf"),
            ("NaN", "stake_nan_inf"),
            (math.inf, "stake_nan_inf"),
            ("inf", "stake_nan_inf"),
            ("-inf", "stake_nan_inf"),
            (0, "stake_non_positive"),
            (0.0, "stake_non_positive"),
            (-5, "stake_non_positive"),
            (-0.01, "stake_non_positive"),
            (True, "stake_bool"),
            (False, "stake_bool"),
            (None, "stake_non_numeric"),
            ("", "stake_non_numeric"),
            ("abc", "stake_non_numeric"),
            ("$5", "stake_non_numeric"),
            ([], "stake_non_numeric"),
        ]
        for stake, reason in cases:
            with self.subTest(stake=stake):
                result = guard.classify_case(make_case(stake=stake))
                self.assertEqual(result["row_status"], guard.PAPER_REJECT)
                self.assertIn(reason, result["reason_codes"])

    def test_positive_numeric_dollar_stakes_pass(self):
        for stake in (0.01, 1, 5.5, "5", "5.00", " 25 "):
            with self.subTest(stake=stake):
                result = guard.classify_case(make_case(stake=stake))
                self.assertEqual(result["row_status"], guard.PAPER_PASS)
                self.assertEqual(result["rejection_reasons"], "")

    def test_side_lowercase_rejected(self):
        for side in ("yes", "no"):
            with self.subTest(side=side):
                result = guard.classify_case(make_case(side=side, is_player_prop=False))
                self.assertEqual(result["row_status"], guard.PAPER_REJECT)
                self.assertIn("side_lowercase", result["reason_codes"])

    def test_side_missing_rejected(self):
        for side in ("", None):
            with self.subTest(side=side):
                result = guard.classify_case(make_case(side=side, is_player_prop=False))
                self.assertEqual(result["row_status"], guard.PAPER_REJECT)
                self.assertIn("side_missing", result["reason_codes"])
        result = guard.classify_case(make_case(side=123, is_player_prop=False))
        self.assertIn("side_invalid", result["reason_codes"])

    def test_side_mixed_case_rejected(self):
        for side in ("Yes", "yEs", "No", "nO"):
            with self.subTest(side=side):
                result = guard.classify_case(make_case(side=side, is_player_prop=False))
                self.assertEqual(result["row_status"], guard.PAPER_REJECT)
                self.assertIn("side_mixed", result["reason_codes"])

    def test_side_whitespace_rejected(self):
        for side in (" YES", "YES ", " YES ", "\tYES", "   "):
            with self.subTest(side=side):
                result = guard.classify_case(make_case(side=side, is_player_prop=False))
                self.assertEqual(result["row_status"], guard.PAPER_REJECT)
                self.assertIn("side_whitespace", result["reason_codes"])

    def test_exact_yes_no_pass_and_unknown_side_rejected(self):
        self.assertEqual(guard.classify_case(make_case(side="YES"))["row_status"], guard.PAPER_PASS)
        self.assertEqual(
            guard.classify_case(make_case(side="NO", is_player_prop=False, prot_tag=None))["row_status"],
            guard.PAPER_PASS,
        )
        result = guard.classify_case(make_case(side="MAYBE"))
        self.assertEqual(result["row_status"], guard.PAPER_REJECT)
        self.assertIn("side_invalid", result["reason_codes"])

    def test_exact_prot_required_on_every_yes_player_prop(self):
        for tag in (None, ""):
            with self.subTest(tag=tag):
                result = guard.classify_case(
                    make_case(side="YES", is_player_prop=True, prot_tag=tag)
                )
                self.assertIn("prot_missing", result["reason_codes"])
        for tag in ("*prot", "PROT", "*PROT ", " *PROT", "prot", 123):
            with self.subTest(tag=tag):
                result = guard.classify_case(
                    make_case(side="YES", is_player_prop=True, prot_tag=tag)
                )
                self.assertIn("prot_not_exact", result["reason_codes"])
        self.assertEqual(
            guard.classify_case(make_case(side="YES", is_player_prop=True, prot_tag="*PROT"))[
                "row_status"
            ],
            guard.PAPER_PASS,
        )
        self.assertEqual(
            guard.classify_case(make_case(side="NO", is_player_prop=True, prot_tag=None))[
                "row_status"
            ],
            guard.PAPER_PASS,
        )
        self.assertEqual(
            guard.classify_case(make_case(side="YES", is_player_prop=False, prot_tag=None))[
                "row_status"
            ],
            guard.PAPER_PASS,
        )

    def test_fill_fair_missing_and_invalid_rejected(self):
        for fill in (None, "", "   "):
            with self.subTest(fill=fill):
                result = guard.classify_case(make_case(fill_fair=fill))
                self.assertEqual(result["row_status"], guard.PAPER_REJECT)
                self.assertIn("fill_fair_missing", result["reason_codes"])
        for fill in ("bad", "NaN", math.nan, math.inf, True, 1.2, 1.01):
            with self.subTest(fill=fill):
                result = guard.classify_case(make_case(fill_fair=fill))
                self.assertEqual(result["row_status"], guard.PAPER_REJECT)
                self.assertIn("fill_fair_invalid", result["reason_codes"])

    def test_fill_fair_060_inclusive_and_below_rejected(self):
        for fill in (0.0, 0.59, 0.599999, "0.59", -0.1):
            with self.subTest(fill=fill):
                result = guard.classify_case(make_case(fill_fair=fill))
                self.assertEqual(result["row_status"], guard.PAPER_REJECT)
                self.assertIn("fill_fair_below_0.60", result["reason_codes"])
        for fill in (0.60, "0.60", 0.6000001, 0.75, 1.0, "1.0"):
            with self.subTest(fill=fill):
                result = guard.classify_case(make_case(fill_fair=fill))
                self.assertEqual(result["row_status"], guard.PAPER_PASS)

    def test_dabble_slips_must_be_exactly_16_legs(self):
        for legs in (15, 17, 1, 32):
            with self.subTest(legs=legs):
                result = guard.classify_case(
                    make_case(
                        route="DABBLE",
                        legs=legs,
                        evaluated_in_dabble16_context=True,
                    )
                )
                self.assertEqual(result["row_status"], guard.PAPER_REJECT)
                self.assertIn("dabble_legs_not_16", result["reason_codes"])
        result = guard.classify_case(
            make_case(route="DABBLE", legs=16, evaluated_in_dabble16_context=True)
        )
        self.assertEqual(result["row_status"], guard.PAPER_PASS)

    def test_kalshi_over16_rejected_only_in_dabble16_context(self):
        over_reject = guard.classify_case(
            make_case(
                route="KALSHI",
                legs=17,
                evaluated_in_dabble16_context=True,
            )
        )
        self.assertEqual(over_reject["row_status"], guard.PAPER_REJECT)
        self.assertIn(
            "kalshi_over_16_legs_in_dabble16_context", over_reject["reason_codes"]
        )
        at_16 = guard.classify_case(
            make_case(route="KALSHI", legs=16, evaluated_in_dabble16_context=True)
        )
        self.assertEqual(at_16["row_status"], guard.PAPER_PASS)
        outside_context = guard.classify_case(
            make_case(route="KALSHI", legs=17, evaluated_in_dabble16_context=False)
        )
        self.assertEqual(outside_context["row_status"], guard.PAPER_PASS)

    def test_kalshi_requires_protected_picks_enabled(self):
        disabled = guard.classify_case(
            make_case(route="KALSHI", protected_picks_enabled=False)
        )
        self.assertEqual(disabled["row_status"], guard.PAPER_REJECT)
        self.assertIn("protected_picks_disabled", disabled["reason_codes"])
        enabled = guard.classify_case(
            make_case(route="KALSHI", protected_picks_enabled=True)
        )
        self.assertEqual(enabled["row_status"], guard.PAPER_PASS)

    def test_capped_safer_rung_requires_same_tier_different_player(self):
        switched = guard.classify_case(
            make_case(
                safer_rung_capped=True,
                safer_rung_tier="TIER_1",
                selected_rung_tier="TIER_1",
                safer_rung_player="P-A",
                selected_player="P-B",
            )
        )
        self.assertEqual(switched["row_status"], guard.PAPER_PASS)
        same_player = guard.classify_case(
            make_case(
                safer_rung_capped=True,
                safer_rung_tier="TIER_1",
                selected_rung_tier="TIER_1",
                safer_rung_player="P-A",
                selected_player="P-A",
            )
        )
        self.assertEqual(same_player["row_status"], guard.PAPER_REJECT)
        self.assertIn("capped_safer_rung_same_player", same_player["reason_codes"])
        tighter = guard.classify_case(
            make_case(
                safer_rung_capped=True,
                safer_rung_tier="TIER_1",
                selected_rung_tier="TIER_2",
                safer_rung_player="P-A",
                selected_player="P-B",
            )
        )
        self.assertEqual(tighter["row_status"], guard.PAPER_REJECT)
        self.assertIn("dropped_to_tighter_rung", tighter["reason_codes"])
        tier_changed = guard.classify_case(
            make_case(
                safer_rung_capped=True,
                safer_rung_tier="TIER_2",
                selected_rung_tier="TIER_1",
                safer_rung_player="P-A",
                selected_player="P-B",
            )
        )
        self.assertEqual(tier_changed["row_status"], guard.PAPER_REJECT)
        self.assertIn("capped_safer_rung_tier_changed", tier_changed["reason_codes"])
        not_capped = guard.classify_case(
            make_case(
                safer_rung_capped=False,
                safer_rung_player="P-A",
                selected_player="P-A",
            )
        )
        self.assertEqual(not_capped["row_status"], guard.PAPER_PASS)

    def test_invalid_route_legs_and_synthetic_label_rejected(self):
        self.assertIn(
            "invalid_route",
            classify_reasons(make_case(route="OTHER")),
        )
        for legs in ("16", True, 0, None):
            with self.subTest(legs=legs):
                self.assertIn("legs_invalid", classify_reasons(make_case(legs=legs)))
        self.assertIn(
            "missing_synthetic_label",
            classify_reasons(make_case(synthetic="REAL")),
        )

    def test_generated_grid_covers_all_required_rejection_reasons(self):
        cases = guard.generate_all_cases()
        all_cases = [case for sport in guard.CORE_SPORTS for case in cases[sport]]
        analysis = guard.analyze_cases(all_cases)
        reasons = set(analysis["reason_counts"])
        required = {
            "stake_nan_inf",
            "stake_non_positive",
            "stake_bool",
            "stake_non_numeric",
            "side_lowercase",
            "side_missing",
            "side_mixed",
            "side_whitespace",
            "prot_missing",
            "prot_not_exact",
            "fill_fair_missing",
            "fill_fair_invalid",
            "fill_fair_below_0.60",
            "dabble_legs_not_16",
            "kalshi_over_16_legs_in_dabble16_context",
            "capped_safer_rung_same_player",
            "dropped_to_tighter_rung",
            "capped_safer_rung_tier_changed",
            "protected_picks_disabled",
        }
        self.assertTrue(required.issubset(reasons))
        self.assertEqual(sum(analysis["reason_counts"].values()), 24)

    def test_case_rows_cover_all_cases_and_fields(self):
        cases = guard.generate_all_cases()
        all_cases = [case for sport in guard.CORE_SPORTS for case in cases[sport]]
        rows = guard.case_rows(all_cases)
        self.assertEqual(len(rows), 48)
        self.assertEqual(list(rows[0].keys()), guard.csv_fields())
        for row in rows:
            self.assertEqual(row["synthetic"], "SYNTHETIC")
            self.assertIn(row["row_status"], guard.ROW_STATUSES)
            self.assertEqual(
                row["row_status"] == guard.PAPER_PASS,
                row["rejection_reasons"] == "",
            )
        passes = sum(1 for row in rows if row["row_status"] == guard.PAPER_PASS)
        rejects = sum(1 for row in rows if row["row_status"] == guard.PAPER_REJECT)
        self.assertEqual((passes, rejects), (24, 24))

    def test_report_contains_required_caveats_counts_and_no_live_path(self):
        cases = guard.generate_all_cases()
        all_cases = [case for sport in guard.CORE_SPORTS for case in cases[sport]]
        analysis = guard.analyze_cases(all_cases)
        report = guard.build_report(analysis)
        self.assertIn("SYNTHETIC", report)
        self.assertIn("cannot establish a real out-of-sample edge", report)
        self.assertIn("No live placement path exists", report)
        self.assertIn("PAPER_PASS", report)
        self.assertIn("PAPER_REJECT", report)
        self.assertIn("2026-12-28..2027-02-25", report)
        self.assertIn("*PROT", report)
        self.assertIn("0.60", report)
        self.assertIn("16 legs", report)
        self.assertIn("Protected Picks", report)
        self.assertIn("ceiling", report.lower())
        self.assertIn("dollars only", report)
        self.assertIn("shelved slow-price idea is skipped", report.lower())
        for sport in guard.CORE_SPORTS:
            self.assertIn(f"| {sport} |", report)
            row = analysis["by_sport"][sport]
            self.assertIn(
                f"| {sport} | {row['total']} | {row[guard.PAPER_PASS]} | "
                f"{row[guard.PAPER_REJECT]} |",
                report,
            )

    def test_no_live_placement_path_constants_and_no_order_function(self):
        self.assertEqual(guard.PLACEMENT_MODE, "PAPER_ONLY")
        self.assertIs(guard.LIVE_PLACEMENT_PATH, False)
        self.assertIs(guard.live_placement_path_exists(), False)
        for forbidden in ("place_bet", "place_order", "submit_order", "execute_order"):
            self.assertFalse(hasattr(guard, forbidden))

    def test_deterministic_generation_same_sport_same_seed(self):
        first = guard.generate_sport_cases("NBA", seed=777)
        second = guard.generate_sport_cases("NBA", seed=777)
        third = guard.generate_sport_cases("NBA", seed=778)
        self.assertEqual(first, second)
        self.assertNotEqual(first, third)

    def test_generator_rejects_window_touching_holdout(self):
        with self.assertRaisesRegex(ValueError, "prohibited holdout window"):
            guard.generate_sport_cases("NBA", seed=1, window=("2026-12-20", "2026-12-28"))

    def test_analysis_does_not_pool_atomic_sport_counts(self):
        cases = guard.generate_all_cases()
        nba_only = guard.analyze_cases(cases["NBA"])
        self.assertEqual(nba_only["overall"]["total"], 8)
        self.assertEqual(nba_only["by_sport"]["NBA"][guard.PAPER_PASS], 4)
        self.assertEqual(nba_only["by_sport"]["NFL"]["total"], 0)
        mixed = guard.analyze_cases(list(cases["NBA"]) + list(cases["NFL"]))
        self.assertEqual(mixed["by_sport"]["NBA"], nba_only["by_sport"]["NBA"])
        self.assertEqual(mixed["by_sport"]["NFL"]["total"], 8)


if __name__ == "__main__":
    unittest.main()
