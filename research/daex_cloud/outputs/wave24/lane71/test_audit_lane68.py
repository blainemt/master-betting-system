#!/usr/bin/env python3
"""Deterministic tests for Lane 71 independent Lane 68 stability audit."""

from __future__ import annotations

import datetime as dt
import math
import unittest

import audit_lane68 as audit


def make_row(
    date_text: str = "2026-10-15",
    *,
    sport: str = "NCAAF",
    p: float = 0.90,
    spread: float = 0.01,
    hit: int = 1,
    index: int = 1,
) -> audit.AuditRow:
    ask = round(min(1.0, p + spread / 2.0), 4)
    bid = round(max(0.0, ask - spread), 4)
    return audit.AuditRow(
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


class Lane71AuditTests(unittest.TestCase):
    def test_core_sports_exact_and_non_core_rejected(self):
        self.assertEqual(
            audit.CORE_SPORTS,
            ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"),
        )
        for sport in audit.CORE_SPORTS:
            self.assertEqual(audit.validate_sport(sport.lower()), sport)
        for sport in ("SOC", "SOCCER", "TEN", "TENNIS", "UFC", "MMA", ""):
            with self.assertRaisesRegex(ValueError, "unsupported sport"):
                audit.validate_sport(sport)

    def test_generated_rows_are_deterministic_synthetic_and_valid(self):
        for sport in audit.CORE_SPORTS:
            rows = audit.generate_sport_rows(sport)
            self.assertEqual(len(rows), audit.SPORT_CONFIG[sport]["n_rows"])
            for row in rows:
                self.assertEqual(row.synthetic, "SYNTHETIC")
                self.assertEqual(row.sport, sport)
                self.assertLessEqual(row.date, dt.date(2026, 12, 26))
                self.assertTrue(0.0 < row.predicted_prob < 1.0)
                self.assertTrue(0.0 <= row.bid <= 1.0)
                self.assertTrue(0.0 <= row.ask <= 1.0)
                self.assertAlmostEqual(row.spread_width, round(row.ask - row.bid, 4))
                self.assertIn(row.outcome_hit, (0, 1))
        first = audit.generate_sport_rows("NBA", seed=999)
        second = audit.generate_sport_rows("NBA", seed=999)
        third = audit.generate_sport_rows("NBA", seed=1000)
        self.assertEqual(first, second)
        self.assertNotEqual(first, third)

    def test_generated_rows_split_into_expected_periods(self):
        for sport in audit.CORE_SPORTS:
            rows = audit.generate_sport_rows(sport)
            first, second, train, check_rows = audit.split_periods(rows)
            expected = audit.SPORT_CONFIG[sport]["n_rows"]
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
                audit.validate_date(dt.date.fromisoformat(bad))
        for good in ("2026-10-31", "2026-11-01", "2026-11-30", "2026-12-01", "2026-12-26"):
            self.assertEqual(audit.validate_date(dt.date.fromisoformat(good)).isoformat(), good)

    def test_split_boundaries_do_not_overlap(self):
        rows = [
            make_row("2026-10-31", index=1),
            make_row("2026-11-01", index=2),
            make_row("2026-11-30", index=3),
            make_row("2026-12-01", index=4),
            make_row("2026-12-26", index=5),
        ]
        first, second, train, check_rows = audit.split_periods(rows)
        self.assertEqual([r.date.isoformat() for r in first], ["2026-10-31"])
        self.assertEqual([r.date.isoformat() for r in second], ["2026-11-01", "2026-11-30"])
        self.assertEqual(len(train), 3)
        self.assertEqual([r.date.isoformat() for r in check_rows], ["2026-12-01", "2026-12-26"])
        with self.assertRaisesRegex(ValueError, "on/after the prohibited"):
            audit.split_periods([make_row("2026-12-27")])

    def test_taker_fee_formula_is_dollars_not_cents(self):
        self.assertAlmostEqual(audit.taker_fee(0.90), 0.0063, places=12)
        self.assertAlmostEqual(audit.taker_fee(0.95), 0.003325, places=12)
        self.assertAlmostEqual(audit.taker_fee(0.50), 0.0175, places=12)
        self.assertLess(audit.taker_fee(0.90), 0.01)
        self.assertAlmostEqual(audit.taker_fee(0.0), 0.0)
        self.assertAlmostEqual(audit.taker_fee(1.0), 0.0)

    def test_yes_profit_formula_hit_and_miss(self):
        fee = 0.07 * 0.90 * 0.10
        self.assertAlmostEqual(audit.row_profit(make_row(p=0.90, hit=1)), 1.0 - 0.90 - fee)
        self.assertAlmostEqual(audit.row_profit(make_row(p=0.90, hit=0)), -0.90 - fee)
        self.assertLess(audit.row_profit(make_row(p=0.90, hit=1)), 1.0 - 0.90)

    def test_variant_set_is_preregistered_36_unique(self):
        results = audit.analyze_all(audit.generate_all_rows())
        all_variants = [v for sport in audit.CORE_SPORTS for v in results[sport]["variants"]]
        self.assertEqual(len(all_variants), 36)
        self.assertEqual(len({v["variant_id"] for v in all_variants}), 36)
        self.assertEqual(audit.THRESHOLDS, (0.90, 0.93, 0.95))
        self.assertEqual(audit.SPREAD_FILTERS, ("any", "narrow_le_0.02"))
        for sport in audit.CORE_SPORTS:
            self.assertEqual(len(results[sport]["variants"]), 6)
            pairs = {(v["threshold"], v["spread_filter"]) for v in results[sport]["variants"]}
            self.assertEqual(len(pairs), 6)

    def test_variant_membership_threshold_and_spread_boundaries(self):
        at_threshold = make_row(p=0.93, spread=0.02)
        below = make_row(p=0.9299, spread=0.01)
        wider = make_row(p=0.94, spread=0.021)
        self.assertTrue(audit.matches_variant(at_threshold, 0.93, "any"))
        self.assertTrue(audit.matches_variant(at_threshold, 0.93, "narrow_le_0.02"))
        self.assertFalse(audit.matches_variant(below, 0.93, "any"))
        self.assertTrue(audit.matches_variant(wider, 0.93, "any"))
        self.assertFalse(audit.matches_variant(wider, 0.93, "narrow_le_0.02"))
        with self.assertRaisesRegex(ValueError, "unknown spread filter"):
            audit.matches_variant(at_threshold, 0.93, "other")

    def test_stability_rule_thresholds_exact(self):
        verdict, why = audit.stability_verdict(
            metric_stub(80, 1.0), metric_stub(80, 1.0), metric_stub(200, 2.0)
        )
        self.assertEqual(verdict, audit.NOMINATE)
        self.assertEqual(why, [])
        for first, second, full, code in (
            (metric_stub(79, 1.0), metric_stub(80, 1.0), metric_stub(200, 2.0), "first_n_below_80"),
            (metric_stub(80, 0.0), metric_stub(80, 1.0), metric_stub(200, 2.0), "first_net_not_positive"),
            (metric_stub(80, 1.0), metric_stub(79, 1.0), metric_stub(200, 2.0), "second_n_below_80"),
            (metric_stub(80, 1.0), metric_stub(80, 0.0), metric_stub(200, 2.0), "second_net_not_positive"),
            (metric_stub(80, 1.0), metric_stub(80, 1.0), metric_stub(199, 2.0), "full_n_below_200"),
            (metric_stub(80, 1.0), metric_stub(80, 1.0), metric_stub(200, 0.0), "full_net_not_positive"),
        ):
            with self.subTest(code=code):
                verdict, why = audit.stability_verdict(first, second, full)
                self.assertEqual(verdict, audit.KILL)
                self.assertIn(code, why)

    def test_metrics_profit_and_roi_exact(self):
        rows = [
            make_row("2026-10-15", p=0.90, hit=1, index=1),
            make_row("2026-10-15", p=0.90, hit=0, index=2),
            make_row("2026-10-15", p=0.90, hit=1, index=3),
        ]
        m = audit.metrics(rows)
        fee = audit.taker_fee(0.90)
        profit = 2 * (1.0 - 0.90 - fee) + (-0.90 - fee)
        cost = 3 * (0.90 + fee)
        self.assertEqual(m["n"], 3)
        self.assertEqual(m["hits"], 2)
        self.assertAlmostEqual(m["net_profit"], profit)
        self.assertAlmostEqual(m["roi"], profit / cost)
        self.assertAlmostEqual(m["mean_fee"], fee)

    def test_lane68_check_period_defect_reproduces(self):
        defect = audit.reproduce_lane68_check_period_defect()
        self.assertTrue(defect["defect_reproduces"])
        self.assertEqual(defect["initial_stability_verdict"], audit.NOMINATE)
        self.assertLess(defect["initial_check_net_profit"], 0)
        self.assertEqual(defect["defective_stability_verdict"], audit.KILL)
        self.assertLess(defect["defective_second_net_profit"], 0)
        self.assertEqual(defect["defective_check_n"], 0)
        self.assertAlmostEqual(defect["defective_check_net_profit"], 0.0)
        self.assertFalse(defect["defective_assertion_check_net_positive"])
        self.assertEqual(defect["corrected_check_n"], 100)
        self.assertGreater(defect["corrected_check_net_profit"], 0.0)
        self.assertTrue(defect["corrected_assertion_check_net_positive"])

    def test_oct15_rows_are_first_half_not_check_period(self):
        rows = [make_row("2026-10-15", hit=1, index=i) for i in range(10)]
        first, second, train, check_rows = audit.split_periods(rows)
        self.assertEqual(len(first), 10)
        self.assertEqual(len(second), 0)
        self.assertEqual(len(train), 10)
        self.assertEqual(len(check_rows), 0)

    def test_correct_check_period_does_not_affect_verdict(self):
        first = [make_row("2026-10-15", hit=1, index=i) for i in range(100)]
        second = [make_row("2026-11-15", hit=1, index=100 + i) for i in range(100)]
        bad_check = [make_row("2026-12-05", hit=0, index=200 + i) for i in range(100)]
        variant = audit.evaluate_variant(first + second + bad_check, "NCAAF", 0.90, "any")
        self.assertEqual(variant["stability_verdict"], audit.NOMINATE)
        self.assertLess(variant["check"]["net_profit"], 0)
        losing_second = [make_row("2026-11-15", hit=0, index=300 + i) for i in range(100)]
        good_check = [make_row("2026-12-05", hit=1, index=400 + i) for i in range(100)]
        variant = audit.evaluate_variant(first + losing_second + good_check, "NCAAF", 0.90, "any")
        self.assertEqual(variant["stability_verdict"], audit.KILL)
        self.assertIn("second_net_not_positive", variant["failure_reasons"])
        self.assertGreater(variant["check"]["net_profit"], 0)

    def test_generated_sport_verdicts_match_lane61_pattern(self):
        results = audit.analyze_all(audit.generate_all_rows())
        for sport in audit.CORE_SPORTS:
            self.assertEqual(
                results[sport]["sport_verdict"], audit.LANE61_REPORTED_VERDICTS[sport]
            )

    def test_ncaaf_second_half_result(self):
        results = audit.analyze_all(audit.generate_all_rows())
        variant = audit._find_variant(results["NCAAF"], 0.90, "any")
        self.assertGreater(variant["full"]["n"], 200)
        self.assertGreater(variant["full"]["net_profit"], 0.0)
        self.assertGreater(variant["first"]["net_profit"], 0.0)
        self.assertLess(variant["second"]["net_profit"], 0.0)
        self.assertGreaterEqual(variant["first"]["n"], 80)
        self.assertGreaterEqual(variant["second"]["n"], 80)
        self.assertEqual(variant["stability_verdict"], audit.KILL)
        self.assertIn("second_net_not_positive", variant["failure_reasons"])
        self.assertEqual(results["NCAAF"]["sport_verdict"], audit.KILL)

    def test_ncaaf_spread_variants_do_not_change_verdict(self):
        results = audit.analyze_all(audit.generate_all_rows())
        narrow = [
            v for v in results["NCAAF"]["variants"]
            if v["spread_filter"] == "narrow_le_0.02"
        ]
        self.assertEqual(len(narrow), 3)
        self.assertTrue(all(v["stability_verdict"] == audit.KILL for v in narrow))
        self.assertEqual(results["NCAAF"]["sport_verdict"], audit.KILL)
        defect = audit.reproduce_lane68_check_period_defect()
        checks = {c["check"]: c["passed"] for c in audit.build_checks(results, defect)}
        self.assertTrue(checks["ncaaf_spread_le_002_variants_do_not_change_verdict"])

    def test_all_generated_variants_have_minimum_samples(self):
        results = audit.analyze_all(audit.generate_all_rows())
        for sport in audit.CORE_SPORTS:
            for variant in results[sport]["variants"]:
                self.assertGreaterEqual(variant["first"]["n"], 80)
                self.assertGreaterEqual(variant["second"]["n"], 80)
                self.assertGreaterEqual(variant["full"]["n"], 200)

    def test_ledger_records_all_36_variants(self):
        results = audit.analyze_all(audit.generate_all_rows())
        rows = audit.ledger_rows(results)
        self.assertEqual(len(rows), 36)
        self.assertEqual(len({row["variant_id"] for row in rows}), 36)
        self.assertEqual(list(rows[0].keys()), audit.ledger_fields())
        for row in rows:
            self.assertEqual(row["synthetic"], "SYNTHETIC")
            self.assertEqual(row["check_period_used_for_selection"], "no")
            self.assertIn(row["stability_verdict"], (audit.NOMINATE, audit.KILL))
            self.assertIn(row["sport_verdict"], (audit.NOMINATE, audit.KILL))

    def test_manual_recompute_ncaaf_variant(self):
        rows = audit.generate_sport_rows("NCAAF")
        variant = audit.evaluate_variant(rows, "NCAAF", 0.90, "any")
        first, second, train, _ = audit.split_periods(rows)
        manual_full = [audit.row_profit(r) for r in train if r.predicted_prob >= 0.90]
        manual_second = [audit.row_profit(r) for r in second if r.predicted_prob >= 0.90]
        self.assertAlmostEqual(variant["full"]["net_profit"], sum(manual_full), places=6)
        self.assertAlmostEqual(variant["second"]["net_profit"], sum(manual_second), places=6)

    def test_build_checks_pass_and_verdict_levels(self):
        results = audit.analyze_all(audit.generate_all_rows())
        defect = audit.reproduce_lane68_check_period_defect()
        checks = audit.build_checks(results, defect)
        self.assertTrue(all(check["passed"] for check in checks), checks)
        self.assertEqual(audit.verdict_from_checks(checks), "REPRODUCED")
        self.assertEqual(
            audit.verdict_from_checks([{"passed": True}, {"passed": False}]),
            "PARTIAL",
        )
        self.assertEqual(audit.verdict_from_checks([{"passed": False}]), "DISPUTED")

    def test_report_contains_verdict_defect_and_second_half_statement(self):
        results = audit.analyze_all(audit.generate_all_rows())
        defect = audit.reproduce_lane68_check_period_defect()
        checks = audit.build_checks(results, defect)
        verdict = audit.verdict_from_checks(checks)
        report = audit.build_report(results, checks, verdict, defect)
        self.assertIn("## Verdict against sport-level pattern: **REPRODUCED**", report)
        self.assertIn("**All rows and every metric in this report are SYNTHETIC.**", report)
        self.assertIn("cannot establish a real out-of-sample edge", report)
        self.assertIn("The Lane 68 check-period test defect reproduces: YES", report)
        self.assertIn("check n=0", report)
        self.assertIn("NCAAF is still killed by the negative second train half: YES", report)
        self.assertIn("Spread <= $0.02 variants change the NCAAF sport verdict:** NO", report)
        self.assertIn("0.07 * P * (1 - P)", report)
        self.assertIn("not multiplied by 100", report)
        self.assertIn("2026-10-31", report)
        self.assertIn("2026-12-01..2026-12-26", report)
        for sport in audit.CORE_SPORTS:
            self.assertIn(f"| {sport} |", report)

    def test_no_lane68_dependency_or_network_imports(self):
        with open(audit.__file__, encoding="utf-8") as handle:
            source = handle.read()
        for earlier in (
            "ncaaf_second_half_stability",
            "audit_lane63",
            "placement_path_timing",
            "placement_guard_regression",
            "calibration_tail",
        ):
            self.assertNotIn(f"import {earlier}", source)
            self.assertNotIn(f"from {earlier}", source)
        for module_name in ("socket", "urllib", "requests", "sqlite3", "subprocess"):
            self.assertNotIn(f"import {module_name}", source)
            self.assertNotIn(f"from {module_name}", source)

    def test_analyze_sport_does_not_pool_other_sports(self):
        rows_by_sport = audit.generate_all_rows()
        only_ncaaf = audit.analyze_sport("NCAAF", rows_by_sport["NCAAF"])
        mixed = audit.analyze_sport(
            "NCAAF", list(rows_by_sport["NCAAF"]) + list(rows_by_sport["NBA"])
        )
        self.assertEqual(only_ncaaf, mixed)
        self.assertEqual(audit.analyze_sport("NBA", rows_by_sport["NBA"])["sport_verdict"], audit.NOMINATE)

    def test_generated_check_rows_exist_for_every_sport(self):
        for sport in audit.CORE_SPORTS:
            rows = audit.generate_sport_rows(sport)
            _, _, _, check_rows = audit.split_periods(rows)
            self.assertGreater(len(check_rows), 0)
            self.assertTrue(
                all(dt.date(2026, 12, 1) <= row.date <= dt.date(2026, 12, 26) for row in check_rows)
            )

    def test_fee_and_profit_guards_use_p_dollars_not_cents(self):
        row = make_row(p=0.90, hit=1)
        self.assertAlmostEqual(audit.row_profit(row), 1.0 - 0.90 - 0.0063, places=9)
        self.assertLess(audit.taker_fee(0.90), 0.01)
        self.assertGreater(audit.taker_fee(0.90), 0.0)
        self.assertTrue(math.isfinite(audit.taker_fee(0.90)))


if __name__ == "__main__":
    unittest.main()
