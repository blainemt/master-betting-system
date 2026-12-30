#!/usr/bin/env python3
"""Deterministic tests for Lane 63 synthetic placement-path timing suite."""

from __future__ import annotations

import datetime as dt
import math
import unittest

import placement_path_timing as guards


def make_case(**overrides) -> guards.TimingGuardCase:
    quote = dt.datetime(2026, 11, 15, 15, 0, 0, 0)
    values = {
        "case_id": "TEST-001",
        "synthetic": "SYNTHETIC",
        "sport": "NBA",
        "date": dt.date(2026, 11, 15),
        "quote_timestamp": quote,
        "feature_timestamp": quote - dt.timedelta(minutes=30),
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
        "safer_rung_player": "P-1",
        "selected_player": "P-1",
        "safer_rung_tier": "TIER_1",
        "selected_rung_tier": "TIER_1",
        "scenario": "unit_test",
    }
    values.update(overrides)
    return guards.TimingGuardCase(**values)


def reasons(case: guards.TimingGuardCase) -> list[str]:
    return list(guards.audit_case(case)["reason_codes"])


class Lane63TimingGuardTests(unittest.TestCase):
    def test_core_sports_exact_and_non_core_rejected(self):
        self.assertEqual(
            guards.CORE_SPORTS,
            ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"),
        )
        for sport in guards.CORE_SPORTS:
            self.assertEqual(guards.validate_sport(sport.lower()), sport)
            self.assertEqual(
                guards.audit_case(make_case(sport=sport))["row_status"],
                guards.PAPER_PASS,
            )
        for sport in ("SOC", "SOCCER", "TEN", "TENNIS", "UFC", "MMA", ""):
            with self.assertRaisesRegex(ValueError, "unsupported sport"):
                guards.validate_sport(sport)
        for sport in ("SOC", "TENNIS", "UFC"):
            result = guards.audit_case(make_case(sport=sport))
            self.assertEqual(result["row_status"], guards.PAPER_REJECT)
            self.assertIn("unsupported_sport", result["reason_codes"])

    def test_generated_grid_counts_per_sport_and_labels(self):
        cases_by_sport = guards.generate_all_cases()
        for sport in guards.CORE_SPORTS:
            cases = cases_by_sport[sport]
            self.assertEqual(len(cases), 11)
            self.assertTrue(all(case.synthetic == "SYNTHETIC" for case in cases))
            self.assertTrue(all(case.sport == sport for case in cases))
        all_cases = [case for sport in guards.CORE_SPORTS for case in cases_by_sport[sport]]
        analysis = guards.analyze_cases(all_cases)
        self.assertEqual(analysis["overall"]["total"], 66)
        self.assertEqual(analysis["overall"][guards.PAPER_PASS], 24)
        self.assertEqual(analysis["overall"][guards.PAPER_REJECT], 42)
        for sport in guards.CORE_SPORTS:
            row = analysis["by_sport"][sport]
            self.assertEqual(row["total"], 11)
            self.assertEqual(row[guards.PAPER_PASS], 4)
            self.assertEqual(row[guards.PAPER_REJECT], 7)

    def test_generated_dates_and_deliberate_date_rejects(self):
        cases = guards.generate_all_cases()
        for sport in guards.CORE_SPORTS:
            for case in cases[sport]:
                if case.scenario == "guard_holdout_date_timing_pass":
                    self.assertEqual(case.date, dt.date(2026, 12, 29))
                elif case.scenario == "guard_post_ceiling_date_timing_pass":
                    self.assertEqual(case.date, dt.date(2026, 12, 27))
                else:
                    self.assertLessEqual(case.date, dt.date(2026, 12, 26))
                    self.assertLess(case.date, guards.HOLDOUT_START)

    def test_holdout_and_post_ceiling_dates_rejected(self):
        for day in ("2026-12-28", "2027-01-15", "2027-02-25"):
            quote = dt.datetime.fromisoformat(f"{day}T15:00:00")
            result = guards.audit_case(make_case(
                date=quote.date(),
                quote_timestamp=quote,
                feature_timestamp=quote - dt.timedelta(seconds=1),
            ))
            self.assertEqual(result["row_status"], guards.PAPER_REJECT)
            self.assertIn("prohibited_holdout_date", result["reason_codes"])
        for day in ("2026-12-27", "2027-02-26"):
            quote = dt.datetime.fromisoformat(f"{day}T15:00:00")
            result = guards.audit_case(make_case(
                date=quote.date(),
                quote_timestamp=quote,
                feature_timestamp=quote - dt.timedelta(seconds=1),
            ))
            self.assertEqual(result["row_status"], guards.PAPER_REJECT)
            self.assertIn("post_synthetic_ceiling_date", result["reason_codes"])
        dec26 = dt.datetime(2026, 12, 26, 15, 0, 0)
        self.assertEqual(
            guards.audit_case(make_case(
                date=dt.date(2026, 12, 26),
                quote_timestamp=dec26,
                feature_timestamp=dec26 - dt.timedelta(seconds=1),
            ))["row_status"],
            guards.PAPER_PASS,
        )
        self.assertIn("invalid_date", reasons(make_case(date="2026-12-26")))

    def test_holdout_or_post_ceiling_quote_or_feature_date_rejected(self):
        late_quote = dt.datetime(2026, 12, 29, 15, 0, 0)
        result = guards.audit_case(make_case(
            date=dt.date(2026, 12, 26),
            quote_timestamp=late_quote,
            feature_timestamp=late_quote - dt.timedelta(minutes=1),
        ))
        self.assertEqual(result["row_status"], guards.PAPER_REJECT)
        self.assertIn("prohibited_holdout_date", result["reason_codes"])
        late_feature = dt.datetime(2026, 12, 27, 0, 0, 1)
        result = guards.audit_case(make_case(
            quote_timestamp=dt.datetime(2026, 12, 26, 23, 59, 59),
            feature_timestamp=late_feature,
        ))
        self.assertEqual(result["row_status"], guards.PAPER_REJECT)
        self.assertIn("post_synthetic_ceiling_date", result["reason_codes"])
        self.assertIn("feature_after_quote", result["reason_codes"])

    def test_feature_strictly_before_quote_only(self):
        quote = dt.datetime(2026, 11, 15, 15, 0, 0, 0)
        before = guards.audit_case(make_case(
            quote_timestamp=quote,
            feature_timestamp=quote - dt.timedelta(microseconds=1),
        ))
        self.assertEqual(before["row_status"], guards.PAPER_PASS)
        equal = guards.audit_case(make_case(quote_timestamp=quote, feature_timestamp=quote))
        self.assertEqual(equal["row_status"], guards.PAPER_REJECT)
        self.assertIn("feature_equal_to_quote", equal["reason_codes"])
        after = guards.audit_case(make_case(
            quote_timestamp=quote,
            feature_timestamp=quote + dt.timedelta(microseconds=1),
        ))
        self.assertEqual(after["row_status"], guards.PAPER_REJECT)
        self.assertIn("feature_after_quote", after["reason_codes"])

    def test_feature_missing_invalid_and_quote_invalid_rejected(self):
        missing = guards.audit_case(make_case(feature_timestamp=None))
        self.assertEqual(missing["row_status"], guards.PAPER_REJECT)
        self.assertIn("feature_timestamp_missing", missing["reason_codes"])
        invalid_feature = guards.audit_case(make_case(feature_timestamp="2026-11-15T14:00:00"))
        self.assertEqual(invalid_feature["row_status"], guards.PAPER_REJECT)
        self.assertIn("feature_timestamp_invalid", invalid_feature["reason_codes"])
        invalid_quote = guards.audit_case(make_case(quote_timestamp="2026-11-15T15:00:00"))
        self.assertEqual(invalid_quote["row_status"], guards.PAPER_REJECT)
        self.assertIn("quote_timestamp_invalid", invalid_quote["reason_codes"])
        aware = dt.datetime(2026, 11, 15, 15, 0, 0, tzinfo=dt.timezone.utc)
        aware_result = guards.audit_case(make_case(
            quote_timestamp=aware,
            feature_timestamp=dt.datetime(2026, 11, 15, 14, 0, 0),
        ))
        self.assertIn("quote_timestamp_invalid", aware_result["reason_codes"])

    def test_cross_cases_timing_only_and_guard_only(self):
        quote = dt.datetime(2026, 11, 15, 15, 0, 0)
        timing_only = guards.audit_case(make_case(
            quote_timestamp=quote,
            feature_timestamp=quote,
        ))
        self.assertEqual(timing_only["row_status"], guards.PAPER_REJECT)
        self.assertEqual(timing_only["reason_codes"], ("feature_equal_to_quote",))
        guard_only = guards.audit_case(make_case(
            quote_timestamp=quote,
            feature_timestamp=quote - dt.timedelta(minutes=1),
            stake="NaN",
        ))
        self.assertEqual(guard_only["row_status"], guards.PAPER_REJECT)
        self.assertEqual(guard_only["reason_codes"], ("stake_nan_inf",))
        combined = guards.audit_case(make_case(
            quote_timestamp=quote,
            feature_timestamp=quote + dt.timedelta(seconds=1),
            side="yes",
        ))
        self.assertIn("feature_after_quote", combined["reason_codes"])
        self.assertIn("side_lowercase", combined["reason_codes"])

    def test_stake_rejects_nan_inf_zero_negative_bool_missing_non_numeric(self):
        cases = [
            (math.nan, "stake_nan_inf"),
            ("NaN", "stake_nan_inf"),
            (math.inf, "stake_nan_inf"),
            ("inf", "stake_nan_inf"),
            ("-inf", "stake_nan_inf"),
            (0, "stake_non_positive"),
            (0.0, "stake_non_positive"),
            (-4, "stake_non_positive"),
            (-0.01, "stake_non_positive"),
            (True, "stake_bool"),
            (False, "stake_bool"),
            (None, "stake_missing"),
            ("", "stake_missing"),
            ("   ", "stake_missing"),
            ("ten", "stake_non_numeric"),
            ("$5", "stake_non_numeric"),
            ([], "stake_non_numeric"),
        ]
        for stake, reason in cases:
            with self.subTest(stake=stake):
                result = guards.audit_case(make_case(stake=stake))
                self.assertEqual(result["row_status"], guards.PAPER_REJECT)
                self.assertIn(reason, result["reason_codes"])
                self.assertFalse(any(code.startswith("feature_") for code in result["reason_codes"]))

    def test_positive_finite_numeric_dollar_stakes_pass(self):
        for stake in (0.01, 1, 5.5, 25, "5", "25.50", " 10 "):
            with self.subTest(stake=stake):
                result = guards.audit_case(make_case(stake=stake))
                self.assertEqual(result["row_status"], guards.PAPER_PASS)
                self.assertEqual(result["rejection_reasons"], "")

    def test_side_lowercase_missing_mixed_whitespace_and_invalid_rejected(self):
        for side, reason in (
            ("yes", "side_lowercase"),
            ("no", "side_lowercase"),
            ("", "side_missing"),
            (None, "side_missing"),
            ("Yes", "side_mixed"),
            ("yEs", "side_mixed"),
            (" YES", "side_whitespace"),
            ("YES ", "side_whitespace"),
            ("   ", "side_whitespace"),
            ("MAYBE", "side_invalid"),
            (123, "side_invalid"),
        ):
            with self.subTest(side=side):
                result = guards.audit_case(make_case(side=side, is_player_prop=False))
                self.assertEqual(result["row_status"], guards.PAPER_REJECT)
                self.assertIn(reason, result["reason_codes"])

    def test_exact_uppercase_yes_no_pass(self):
        self.assertEqual(guards.audit_case(make_case(side="YES"))["row_status"], guards.PAPER_PASS)
        self.assertEqual(
            guards.audit_case(make_case(side="NO", is_player_prop=False, prot_tag=None))["row_status"],
            guards.PAPER_PASS,
        )

    def test_exact_prot_required_on_yes_player_prop_only(self):
        for tag in (None, ""):
            with self.subTest(tag=tag):
                result = guards.audit_case(make_case(side="YES", is_player_prop=True, prot_tag=tag))
                self.assertIn("prot_missing", result["reason_codes"])
        for tag in ("*prot", "PROT", "*PROT ", " *PROT", "prot", 123):
            with self.subTest(tag=tag):
                result = guards.audit_case(make_case(side="YES", is_player_prop=True, prot_tag=tag))
                self.assertIn("prot_not_exact", result["reason_codes"])
        self.assertEqual(
            guards.audit_case(make_case(side="YES", is_player_prop=True, prot_tag="*PROT"))["row_status"],
            guards.PAPER_PASS,
        )
        self.assertEqual(
            guards.audit_case(make_case(side="NO", is_player_prop=True, prot_tag=None))["row_status"],
            guards.PAPER_PASS,
        )
        self.assertEqual(
            guards.audit_case(make_case(side="YES", is_player_prop=False, prot_tag=None))["row_status"],
            guards.PAPER_PASS,
        )

    def test_fill_fair_missing_invalid_and_below_boundary(self):
        for fill in (None, "", "   "):
            with self.subTest(fill=fill):
                result = guards.audit_case(make_case(fill_fair=fill))
                self.assertEqual(result["row_status"], guards.PAPER_REJECT)
                self.assertIn("fill_fair_missing", result["reason_codes"])
        for fill in ("bad", "NaN", math.nan, math.inf, True, 1.01, 1.2):
            with self.subTest(fill=fill):
                result = guards.audit_case(make_case(fill_fair=fill))
                self.assertEqual(result["row_status"], guards.PAPER_REJECT)
                self.assertIn("fill_fair_invalid", result["reason_codes"])
        for fill in (0.0, 0.59, 0.599999, "0.599", -0.1):
            with self.subTest(fill=fill):
                result = guards.audit_case(make_case(fill_fair=fill))
                self.assertEqual(result["row_status"], guards.PAPER_REJECT)
                self.assertIn("fill_fair_below_0.60", result["reason_codes"])
        for fill in (0.60, "0.60", 0.6000001, 0.75, 1.0, "1.0"):
            with self.subTest(fill=fill):
                result = guards.audit_case(make_case(fill_fair=fill))
                self.assertEqual(result["row_status"], guards.PAPER_PASS)

    def test_dabble_slips_must_be_exactly_16_legs(self):
        for legs in (15, 17, 1, 32):
            with self.subTest(legs=legs):
                result = guards.audit_case(make_case(
                    route="DABBLE", legs=legs, evaluated_in_dabble16_context=True
                ))
                self.assertEqual(result["row_status"], guards.PAPER_REJECT)
                self.assertIn("dabble_legs_not_16", result["reason_codes"])
        self.assertEqual(
            guards.audit_case(make_case(
                route="DABBLE", legs=16, evaluated_in_dabble16_context=True
            ))["row_status"],
            guards.PAPER_PASS,
        )

    def test_kalshi_over16_context_and_protected_picks(self):
        over_reject = guards.audit_case(make_case(
            route="KALSHI", legs=17, evaluated_in_dabble16_context=True
        ))
        self.assertEqual(over_reject["row_status"], guards.PAPER_REJECT)
        self.assertIn("kalshi_over_16_legs_in_dabble16_context", over_reject["reason_codes"])
        self.assertEqual(
            guards.audit_case(make_case(
                route="KALSHI", legs=16, evaluated_in_dabble16_context=True
            ))["row_status"],
            guards.PAPER_PASS,
        )
        self.assertEqual(
            guards.audit_case(make_case(
                route="KALSHI", legs=17, evaluated_in_dabble16_context=False
            ))["row_status"],
            guards.PAPER_PASS,
        )
        disabled = guards.audit_case(make_case(route="KALSHI", protected_picks_enabled=False))
        self.assertEqual(disabled["row_status"], guards.PAPER_REJECT)
        self.assertIn("protected_picks_disabled", disabled["reason_codes"])
        self.assertEqual(
            guards.audit_case(make_case(route="KALSHI", protected_picks_enabled=True))["row_status"],
            guards.PAPER_PASS,
        )

    def test_capped_safer_rung_same_tier_different_player(self):
        switched = guards.audit_case(make_case(
            safer_rung_capped=True,
            safer_rung_tier="TIER_1",
            selected_rung_tier="TIER_1",
            safer_rung_player="P-A",
            selected_player="P-B",
        ))
        self.assertEqual(switched["row_status"], guards.PAPER_PASS)
        same_player = guards.audit_case(make_case(
            safer_rung_capped=True,
            safer_rung_tier="TIER_1",
            selected_rung_tier="TIER_1",
            safer_rung_player="P-A",
            selected_player="P-A",
        ))
        self.assertEqual(same_player["row_status"], guards.PAPER_REJECT)
        self.assertIn("capped_safer_rung_same_player", same_player["reason_codes"])
        tighter = guards.audit_case(make_case(
            safer_rung_capped=True,
            safer_rung_tier="TIER_1",
            selected_rung_tier="TIER_2",
            safer_rung_player="P-A",
            selected_player="P-B",
        ))
        self.assertEqual(tighter["row_status"], guards.PAPER_REJECT)
        self.assertIn("dropped_to_tighter_rung", tighter["reason_codes"])
        changed = guards.audit_case(make_case(
            safer_rung_capped=True,
            safer_rung_tier="TIER_2",
            selected_rung_tier="TIER_1",
            safer_rung_player="P-A",
            selected_player="P-B",
        ))
        self.assertEqual(changed["row_status"], guards.PAPER_REJECT)
        self.assertIn("capped_safer_rung_tier_changed", changed["reason_codes"])
        not_capped = guards.audit_case(make_case(
            safer_rung_capped=False,
            safer_rung_player="P-A",
            selected_player="P-A",
        ))
        self.assertEqual(not_capped["row_status"], guards.PAPER_PASS)

    def test_invalid_route_legs_and_non_synthetic_rejected(self):
        self.assertIn("invalid_route", reasons(make_case(route="OTHER")))
        for legs in ("16", True, 0, None):
            with self.subTest(legs=legs):
                self.assertIn("legs_invalid", reasons(make_case(legs=legs)))
        self.assertIn("missing_synthetic_label", reasons(make_case(synthetic="REAL")))

    def test_generated_grid_covers_reason_codes_and_cross_cases(self):
        cases = guards.generate_all_cases()
        all_cases = [case for sport in guards.CORE_SPORTS for case in cases[sport]]
        analysis = guards.analyze_cases(all_cases)
        present = set(analysis["reason_counts"])
        required = {
            "feature_equal_to_quote",
            "feature_after_quote",
            "feature_timestamp_missing",
            "stake_nan_inf",
            "stake_non_positive",
            "stake_bool",
            "stake_missing",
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
            "protected_picks_disabled",
            "capped_safer_rung_same_player",
            "dropped_to_tighter_rung",
            "capped_safer_rung_tier_changed",
            "prohibited_holdout_date",
            "post_synthetic_ceiling_date",
        }
        self.assertTrue(required.issubset(present))
        self.assertEqual(sum(analysis["reason_counts"].values()), 42)
        timing_only = [
            case for case in all_cases
            if case.scenario in guards.TIMING_REJECT_SCENARIOS
            and guards.audit_case(case)["reason_codes"]
            in (("feature_equal_to_quote",), ("feature_after_quote",), ("feature_timestamp_missing",))
        ]
        guard_only = [
            case for case in all_cases
            if case.scenario in guards.GUARD_REJECT_SCENARIOS
            and case.feature_timestamp is not None
            and case.feature_timestamp < case.quote_timestamp
            and len(guards.audit_case(case)["reason_codes"]) == 1
        ]
        self.assertEqual(len(timing_only), 18)
        self.assertEqual(len(guard_only), 24)

    def test_rule_checks_all_pass_and_verdict_levels(self):
        cases_by_sport = guards.generate_all_cases()
        checks = guards.run_rule_checks(cases_by_sport)
        self.assertTrue(all(check["passed"] for check in checks), checks)
        self.assertEqual(guards.verdict_from_checks(checks), "PASS")
        self.assertEqual(
            guards.verdict_from_checks([{"passed": True}, {"passed": False}]),
            "PARTIAL",
        )
        self.assertEqual(guards.verdict_from_checks([{"passed": False}]), "FAIL")

    def test_case_rows_cover_grid_and_fields(self):
        cases = guards.generate_all_cases()
        all_cases = [case for sport in guards.CORE_SPORTS for case in cases[sport]]
        rows = guards.case_rows(all_cases)
        self.assertEqual(len(rows), 66)
        self.assertEqual(list(rows[0].keys()), guards.csv_fields())
        for row in rows:
            self.assertEqual(row["synthetic"], "SYNTHETIC")
            self.assertIn(row["row_status"], guards.ROW_STATUSES)
            self.assertEqual(
                row["row_status"] == guards.PAPER_PASS,
                row["rejection_reasons"] == "",
            )
        passes = sum(1 for row in rows if row["row_status"] == guards.PAPER_PASS)
        rejects = sum(1 for row in rows if row["row_status"] == guards.PAPER_REJECT)
        self.assertEqual((passes, rejects), (24, 42))

    def test_report_contains_required_caveats_and_counts(self):
        cases = guards.generate_all_cases()
        all_cases = [case for sport in guards.CORE_SPORTS for case in cases[sport]]
        analysis = guards.analyze_cases(all_cases)
        checks = guards.run_rule_checks(cases)
        verdict = guards.verdict_from_checks(checks)
        report = guards.build_report(analysis, checks, verdict)
        self.assertIn("## Suite checks: **PASS**", report)
        self.assertIn("SYNTHETIC", report)
        self.assertIn("No real market data is used", report)
        self.assertIn("cannot establish a real out-of-sample edge", report)
        self.assertIn("No live placement path exists", report)
        self.assertIn("2026-12-28..2027-02-25", report)
        self.assertIn("2026-12-26", report)
        self.assertIn("*PROT", report)
        self.assertIn("0.60", report)
        self.assertIn("exactly 16 legs", report)
        self.assertIn("Protected Picks", report)
        self.assertIn("ceiling", report.lower())
        self.assertIn("Soccer, tennis, and UFC are rejected", report)
        self.assertIn("shelved slow-price idea is skipped", report.lower())
        for sport in guards.CORE_SPORTS:
            self.assertIn(f"| {sport} |", report)
            row = analysis["by_sport"][sport]
            self.assertIn(
                f"| {sport} | {row['total']} | {row[guards.PAPER_PASS]} | "
                f"{row[guards.PAPER_REJECT]} |",
                report,
            )

    def test_no_live_placement_path_and_no_earlier_lane_imports(self):
        self.assertEqual(guards.PLACEMENT_MODE, "PAPER_ONLY")
        self.assertIs(guards.LIVE_PLACEMENT_PATH, False)
        self.assertIs(guards.live_placement_path_exists(), False)
        for forbidden in ("place_bet", "place_order", "submit_order", "execute_order"):
            self.assertFalse(hasattr(guards, forbidden))
        with open(guards.__file__, encoding="utf-8") as handle:
            source = handle.read()
        for earlier in (
            "placement_guard_regression",
            "audit_lane57",
            "feature_timing_audit",
            "audit_lane51",
            "calibration_tail",
        ):
            self.assertNotIn(f"import {earlier}", source)
            self.assertNotIn(f"from {earlier}", source)

    def test_deterministic_generation_same_sport_same_seed(self):
        first = guards.generate_sport_cases("NBA", seed=777)
        second = guards.generate_sport_cases("NBA", seed=777)
        third = guards.generate_sport_cases("NBA", seed=778)
        self.assertEqual(first, second)
        self.assertNotEqual(first, third)

    def test_generator_rejects_window_touching_holdout(self):
        with self.assertRaisesRegex(ValueError, "prohibited holdout window"):
            guards.generate_sport_cases("NBA", seed=1, window=("2026-12-20", "2026-12-28"))

    def test_analysis_does_not_pool_sports(self):
        cases = guards.generate_all_cases()
        nba_only = guards.analyze_cases(cases["NBA"])
        self.assertEqual(nba_only["overall"]["total"], 11)
        self.assertEqual(nba_only["by_sport"]["NBA"][guards.PAPER_PASS], 4)
        self.assertEqual(nba_only["by_sport"]["NFL"]["total"], 0)
        mixed = guards.analyze_cases(list(cases["NBA"]) + list(cases["NFL"]))
        self.assertEqual(mixed["by_sport"]["NBA"], nba_only["by_sport"]["NBA"])
        self.assertEqual(mixed["by_sport"]["NFL"]["total"], 11)


if __name__ == "__main__":
    unittest.main()
