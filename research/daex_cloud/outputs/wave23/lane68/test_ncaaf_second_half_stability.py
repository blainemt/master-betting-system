#!/usr/bin/env python3
"""Deterministic tests for Lane 68 NCAAF second-half stability check."""

from __future__ import annotations

import datetime as dt
import math
import unittest

import ncaaf_second_half_stability as check


def make_row(
    date_text: str = "2026-10-15",
    *,
    sport: str = "NCAAF",
    p: float = 0.90,
    spread: float = 0.01,
    hit: int = 1,
    index: int = 1,
) -> check.LegRow:
    ask = round(min(1.0, p + spread / 2.0), 4)
    bid = round(max(0.0, ask - spread), 4)
    return check.LegRow(
        row_id=f"TEST-{sport}-{index:05d}",
        synthetic="SYNTHETIC",
        sport=sport,
        date=dt.date.fromisoformat(date_text),
        predicted_prob=p,
        bid=bid,
        ask=ask,
        spread_width=round(ask - bid, 4),
        outcome_hit=hit,
    )


def metric_stub(n: int, net: float) -> dict:
    return {"n": n, "net_profit": net}


class Lane68StabilityTests(unittest.TestCase):
    def test_core_sports_exact_and_non_core_rejected(self):
        self.assertEqual(
            check.CORE_SPORTS,
            ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"),
        )
        for sport in check.CORE_SPORTS:
            self.assertEqual(check.validate_sport(sport.lower()), sport)
        for sport in ("SOC", "SOCCER", "TEN", "TENNIS", "UFC", "MMA", ""):
            with self.assertRaisesRegex(ValueError, "unsupported sport"):
                check.validate_sport(sport)

    def test_generated_rows_are_deterministic_synthetic_and_valid(self):
        for sport in check.CORE_SPORTS:
            rows = check.generate_sport_rows(sport)
            self.assertEqual(len(rows), check.SPORT_CONFIG[sport]["n_rows"])
            for row in rows:
                self.assertEqual(row.synthetic, "SYNTHETIC")
                self.assertEqual(row.sport, sport)
                self.assertLessEqual(row.date, dt.date(2026, 12, 26))
                self.assertTrue(0.0 < row.predicted_prob < 1.0)
                self.assertTrue(0.0 <= row.bid <= 1.0)
                self.assertTrue(0.0 <= row.ask <= 1.0)
                self.assertAlmostEqual(row.spread_width, round(row.ask - row.bid, 4))
                self.assertIn(row.outcome_hit, (0, 1))
        first = check.generate_sport_rows("NBA", seed=999)
        second = check.generate_sport_rows("NBA", seed=999)
        third = check.generate_sport_rows("NBA", seed=1000)
        self.assertEqual(first, second)
        self.assertNotEqual(first, third)

    def test_generated_rows_split_into_expected_periods(self):
        for sport in check.CORE_SPORTS:
            rows = check.generate_sport_rows(sport)
            first, second, train, check_rows = check.split_train_halves(rows)
            expected = check.SPORT_CONFIG[sport]["n_rows"]
            self.assertEqual(len(first), int(round(expected * 0.35)))
            self.assertEqual(len(second), int(round(expected * 0.35)))
            self.assertEqual(len(train), len(first) + len(second))
            self.assertEqual(len(check_rows), expected - len(first) - len(second))
            self.assertGreater(len(first), 0)
            self.assertGreater(len(second), 0)
            self.assertGreater(len(check_rows), 0)
            self.assertTrue(all(row.date <= dt.date(2026, 10, 31) for row in first))
            self.assertTrue(
                all(dt.date(2026, 11, 1) <= row.date <= dt.date(2026, 11, 30) for row in second)
            )
            self.assertTrue(
                all(dt.date(2026, 12, 1) <= row.date <= dt.date(2026, 12, 26) for row in check_rows)
            )

    def test_date_gate_rejects_dec27_and_after(self):
        for bad in ("2026-12-27", "2026-12-28", "2027-01-01", "2027-02-25"):
            with self.assertRaisesRegex(ValueError, "on/after the prohibited"):
                check.validate_date(dt.date.fromisoformat(bad))
        for good in ("2026-10-31", "2026-11-01", "2026-11-30", "2026-12-01", "2026-12-26"):
            self.assertEqual(check.validate_date(dt.date.fromisoformat(good)).isoformat(), good)

    def test_split_boundaries_do_not_overlap(self):
        rows = [
            make_row("2026-10-31", index=1),
            make_row("2026-11-01", index=2),
            make_row("2026-11-30", index=3),
            make_row("2026-12-01", index=4),
            make_row("2026-12-26", index=5),
        ]
        first, second, train, check_rows = check.split_train_halves(rows)
        self.assertEqual([r.date.isoformat() for r in first], ["2026-10-31"])
        self.assertEqual(
            [r.date.isoformat() for r in second], ["2026-11-01", "2026-11-30"]
        )
        self.assertEqual([r.date.isoformat() for r in train], ["2026-10-31", "2026-11-01", "2026-11-30"])
        self.assertEqual(
            [r.date.isoformat() for r in check_rows], ["2026-12-01", "2026-12-26"]
        )
        with self.assertRaisesRegex(ValueError, "on/after the prohibited"):
            check.split_train_halves([make_row("2026-12-27")])

    def test_taker_fee_formula_is_dollars_not_cents(self):
        self.assertAlmostEqual(check.taker_fee(0.90), 0.07 * 0.90 * 0.10, places=12)
        self.assertAlmostEqual(check.taker_fee(0.90), 0.0063, places=12)
        self.assertAlmostEqual(check.taker_fee(0.95), 0.003325, places=12)
        self.assertAlmostEqual(check.taker_fee(0.50), 0.0175, places=12)
        self.assertLess(check.taker_fee(0.90), 0.01)
        self.assertAlmostEqual(check.taker_fee(0.0), 0.0)
        self.assertAlmostEqual(check.taker_fee(1.0), 0.0)

    def test_yes_profit_formula_hit_and_miss(self):
        fee = 0.07 * 0.90 * 0.10
        self.assertAlmostEqual(check.row_profit(make_row(p=0.90, hit=1)), 1.0 - 0.90 - fee)
        self.assertAlmostEqual(check.row_profit(make_row(p=0.90, hit=0)), -0.90 - fee)
        self.assertLess(check.row_profit(make_row(p=0.90, hit=1)), 1.0 - 0.90)

    def test_variant_catalog_has_36_unique_rules(self):
        specs = check.variant_specs()
        self.assertEqual(len(specs), 36)
        self.assertEqual(len({spec["variant_id"] for spec in specs}), 36)
        self.assertEqual(check.THRESHOLDS, (0.90, 0.93, 0.95))
        self.assertEqual(check.SPREAD_FILTERS, ("any", "narrow_le_0.02"))
        for sport in check.CORE_SPORTS:
            sport_specs = [spec for spec in specs if spec["sport"] == sport]
            self.assertEqual(len(sport_specs), 6)
            self.assertEqual(
                {(spec["threshold"], spec["spread_filter"]) for spec in sport_specs},
                {
                    (0.90, "any"),
                    (0.90, "narrow_le_0.02"),
                    (0.93, "any"),
                    (0.93, "narrow_le_0.02"),
                    (0.95, "any"),
                    (0.95, "narrow_le_0.02"),
                },
            )

    def test_variant_membership_threshold_and_spread_boundaries(self):
        at_threshold = make_row(p=0.93, spread=0.02)
        below = make_row(p=0.9299, spread=0.01)
        wider = make_row(p=0.94, spread=0.021)
        self.assertTrue(check.matches_variant(at_threshold, 0.93, "any"))
        self.assertTrue(check.matches_variant(at_threshold, 0.93, "narrow_le_0.02"))
        self.assertFalse(check.matches_variant(below, 0.93, "any"))
        self.assertTrue(check.matches_variant(wider, 0.93, "any"))
        self.assertFalse(check.matches_variant(wider, 0.93, "narrow_le_0.02"))
        with self.assertRaisesRegex(ValueError, "unknown spread filter"):
            check.matches_variant(at_threshold, 0.93, "other")

    def test_stability_decision_thresholds_exact(self):
        verdict, why = check.stability_decision(
            metric_stub(80, 1.0), metric_stub(80, 1.0), metric_stub(200, 2.0)
        )
        self.assertEqual(verdict, check.NOMINATE)
        self.assertEqual(why, [])

        verdict, why = check.stability_decision(
            metric_stub(79, 1.0), metric_stub(80, 1.0), metric_stub(200, 2.0)
        )
        self.assertEqual(verdict, check.KILL)
        self.assertIn("first_n_below_80", why)

        verdict, why = check.stability_decision(
            metric_stub(80, 1.0), metric_stub(79, 1.0), metric_stub(200, 2.0)
        )
        self.assertIn("second_n_below_80", why)

        verdict, why = check.stability_decision(
            metric_stub(80, 0.0), metric_stub(80, 1.0), metric_stub(200, 2.0)
        )
        self.assertIn("first_net_not_positive", why)

        verdict, why = check.stability_decision(
            metric_stub(80, 1.0), metric_stub(80, 0.0), metric_stub(200, 2.0)
        )
        self.assertIn("second_net_not_positive", why)

        verdict, why = check.stability_decision(
            metric_stub(80, 1.0), metric_stub(80, 1.0), metric_stub(199, 2.0)
        )
        self.assertIn("full_n_below_200", why)

        verdict, why = check.stability_decision(
            metric_stub(80, 1.0), metric_stub(80, 1.0), metric_stub(200, 0.0)
        )
        self.assertIn("full_net_not_positive", why)

    def test_subset_metrics_profit_and_roi_exact(self):
        rows = [
            make_row("2026-10-15", p=0.90, hit=1, index=1),
            make_row("2026-10-15", p=0.90, hit=0, index=2),
            make_row("2026-10-15", p=0.90, hit=1, index=3),
        ]
        metrics = check.subset_metrics(rows)
        fee = check.taker_fee(0.90)
        expected_profit = 2 * (1.0 - 0.90 - fee) + (-0.90 - fee)
        expected_cost = 3 * (0.90 + fee)
        self.assertEqual(metrics["n"], 3)
        self.assertEqual(metrics["hits"], 2)
        self.assertAlmostEqual(metrics["net_profit"], expected_profit)
        self.assertAlmostEqual(metrics["roi"], expected_profit / expected_cost)
        self.assertAlmostEqual(metrics["mean_fee"], fee)

    def test_check_period_never_affects_stability_verdict(self):
        first = [make_row("2026-10-15", p=0.9, hit=1, index=i) for i in range(100)]
        second = [make_row("2026-11-15", p=0.9, hit=1, index=100 + i) for i in range(100)]
        bad_check = [make_row("2026-12-05", p=0.9, hit=0, index=200 + i) for i in range(100)]
        variant = check.evaluate_variant(first + second + bad_check, "NCAAF", 0.90, "any")
        self.assertEqual(variant["stability_verdict"], check.NOMINATE)
        self.assertEqual(variant["check"]["net_profit"] < 0, True)

        losing_second = [make_row("2026-11-15", p=0.9, hit=0, index=300 + i) for i in range(100)]
        good_check = [make_row("2026-10-15", p=0.9, hit=1, index=400 + i) for i in range(100)]
        variant = check.evaluate_variant(first + losing_second + good_check, "NCAAF", 0.90, "any")
        self.assertEqual(variant["stability_verdict"], check.KILL)
        self.assertIn("second_net_not_positive", variant["failure_reasons"])
        self.assertGreater(variant["check"]["net_profit"], 0)

    def test_generated_sport_verdicts_match_lane61_pattern(self):
        results = check.analyze_all(check.generate_all_rows())
        for sport in check.CORE_SPORTS:
            self.assertEqual(
                results[sport]["sport_verdict"], check.LANE61_REPORTED_VERDICTS[sport]
            )
        self.assertTrue(check.build_checks(results)[0]["passed"])

    def test_ncaaf_p090_full_positive_first_positive_second_negative(self):
        results = check.analyze_all(check.generate_all_rows())
        variant = check._find_variant(results["NCAAF"], 0.90, "any")
        self.assertGreater(variant["full"]["n"], 200)
        self.assertGreater(variant["full"]["net_profit"], 0.0)
        self.assertGreater(variant["first"]["net_profit"], 0.0)
        self.assertGreaterEqual(variant["first"]["n"], 80)
        self.assertGreaterEqual(variant["second"]["n"], 80)
        self.assertLess(variant["second"]["net_profit"], 0.0)
        self.assertEqual(variant["stability_verdict"], check.KILL)
        self.assertIn("second_net_not_positive", variant["failure_reasons"])
        self.assertEqual(results["NCAAF"]["sport_verdict"], check.KILL)

    def test_ncaaf_spread_variants_do_not_change_sport_verdict(self):
        results = check.analyze_all(check.generate_all_rows())
        narrow = [
            v for v in results["NCAAF"]["variants"]
            if v["spread_filter"] == "narrow_le_0.02"
        ]
        self.assertEqual(len(narrow), 3)
        self.assertTrue(all(v["stability_verdict"] == check.KILL for v in narrow))
        self.assertEqual(results["NCAAF"]["sport_verdict"], check.KILL)
        checks = {c["check"]: c["passed"] for c in check.build_checks(results)}
        self.assertTrue(checks["ncaaf_spread_le_002_variants_do_not_change_verdict"])

    def test_all_generated_variants_have_sufficient_train_samples(self):
        results = check.analyze_all(check.generate_all_rows())
        for sport in check.CORE_SPORTS:
            for variant in results[sport]["variants"]:
                self.assertGreaterEqual(variant["first"]["n"], 80)
                self.assertGreaterEqual(variant["second"]["n"], 80)
                self.assertGreaterEqual(variant["full"]["n"], 200)

    def test_ledger_records_all_36_variants_and_fields(self):
        results = check.analyze_all(check.generate_all_rows())
        rows = check.ledger_rows(results)
        self.assertEqual(len(rows), 36)
        self.assertEqual(len({row["variant_id"] for row in rows}), 36)
        self.assertEqual(list(rows[0].keys()), check.ledger_fields())
        for row in rows:
            self.assertEqual(row["synthetic"], "SYNTHETIC")
            self.assertEqual(row["check_period_used_for_selection"], "no")
            self.assertIn(row["stability_verdict"], (check.NOMINATE, check.KILL))
            self.assertIn(row["sport_verdict"], (check.NOMINATE, check.KILL))
            self.assertEqual(
                row["sport_verdict"] == check.NOMINATE,
                row["sport"] in ("NBA", "NFL", "NCAAB", "MLB"),
            )

    def test_manual_recompute_of_ncaaf_variant_matches_ledger(self):
        rows = check.generate_sport_rows("NCAAF")
        variant = check.evaluate_variant(rows, "NCAAF", 0.90, "any")
        first, second, train, _ = check.split_train_halves(rows)
        manual_train = [
            check.row_profit(row) for row in train if row.predicted_prob >= 0.90
        ]
        manual_second = [
            check.row_profit(row) for row in second if row.predicted_prob >= 0.90
        ]
        self.assertAlmostEqual(variant["full"]["net_profit"], sum(manual_train), places=6)
        self.assertAlmostEqual(variant["second"]["net_profit"], sum(manual_second), places=6)
        self.assertAlmostEqual(
            variant["second"]["roi"],
            sum(manual_second)
            / sum(
                row.predicted_prob + check.taker_fee(row.predicted_prob)
                for row in second
                if row.predicted_prob >= 0.90
            ),
            places=9,
        )

    def test_build_checks_pass_and_verdict_levels(self):
        results = check.analyze_all(check.generate_all_rows())
        checks = check.build_checks(results)
        self.assertTrue(all(item["passed"] for item in checks), checks)
        self.assertEqual(check.verdict_from_checks(checks), "REPRODUCED")
        self.assertEqual(
            check.verdict_from_checks([{"passed": True}, {"passed": False}]),
            "PARTIAL",
        )
        self.assertEqual(check.verdict_from_checks([{"passed": False}]), "DISPUTED")

    def test_report_contains_required_explanations_and_counts(self):
        results = check.analyze_all(check.generate_all_rows())
        checks = check.build_checks(results)
        verdict = check.verdict_from_checks(checks)
        report = check.build_report(results, checks, verdict)
        self.assertIn("## Verdict against Lane 61 sport-level pattern: **REPRODUCED**", report)
        self.assertIn("**All rows and every metric in this report are SYNTHETIC.**", report)
        self.assertIn("cannot establish a real out-of-sample edge", report)
        self.assertIn("NCAAF is still killed by the negative second train half: YES", report)
        self.assertIn("Spread <= $0.02 variants change the NCAAF sport verdict:** NO", report)
        self.assertIn("2026-11-30", report)
        self.assertIn("2026-10-31", report)
        self.assertIn("2026-12-01..2026-12-26", report)
        self.assertIn("0.07 * P * (1 - P)", report)
        self.assertIn("not multiplied by 100", report)
        self.assertIn("shelved slow-price idea is skipped", report.lower())
        for sport in check.CORE_SPORTS:
            self.assertIn(f"| {sport} |", report)
            self.assertIn(check.LANE61_REPORTED_VERDICTS[sport], report)

    def test_no_earlier_lane_imports_or_network_dependency(self):
        with open(check.__file__, encoding="utf-8") as handle:
            source = handle.read()
        for earlier in (
            "placement_path_timing",
            "placement_guard_regression",
            "audit_lane63",
            "audit_lane57",
            "calibration_tail",
        ):
            self.assertNotIn(f"import {earlier}", source)
            self.assertNotIn(f"from {earlier}", source)
        for module_name in ("socket", "urllib", "requests", "sqlite3", "subprocess"):
            self.assertNotIn(f"import {module_name}", source)
            self.assertNotIn(f"from {module_name}", source)

    def test_analyze_sport_does_not_pool_other_sports(self):
        rows_by_sport = check.generate_all_rows()
        only_ncaaf = check.analyze_sport("NCAAF", rows_by_sport["NCAAF"])
        mixed_rows = list(rows_by_sport["NCAAF"]) + list(rows_by_sport["NBA"])
        mixed = check.analyze_sport("NCAAF", mixed_rows)
        self.assertEqual(only_ncaaf, mixed)
        nba_only = check.analyze_sport("NBA", rows_by_sport["NBA"])
        self.assertEqual(nba_only["sport_verdict"], check.NOMINATE)

    def test_generated_check_rows_exist_for_every_sport(self):
        for sport in check.CORE_SPORTS:
            rows = check.generate_sport_rows(sport)
            _, _, _, check_rows = check.split_train_halves(rows)
            self.assertGreater(len(check_rows), 0)
            self.assertTrue(
                all(dt.date(2026, 12, 1) <= row.date <= dt.date(2026, 12, 26) for row in check_rows)
            )


if __name__ == "__main__":
    unittest.main()
