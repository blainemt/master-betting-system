#!/usr/bin/env python3
"""Deterministic tests for Lane 49 synthetic calibration diagnostic."""

from __future__ import annotations

import datetime as dt
import unittest

import calibration_tail as ct


def make_leg(
    date_text: str,
    *,
    sport: str = "NBA",
    p: float = 0.90,
    spread: float = 0.01,
    hit: int = 1,
    index: int = 1,
) -> ct.Leg:
    return ct.Leg(
        row_id=f"SYN-TEST-{sport}-{index:04d}",
        synthetic=ct.SYNTHETIC_LABEL,
        sport=sport,
        date=dt.date.fromisoformat(date_text),
        game_id=f"SYN-G-{index:04d}",
        player_id=f"SYN-P-{index:04d}",
        market_family="player_yes",
        predicted_prob=p,
        spread_width=spread,
        outcome_hit=hit,
    )


def default_results() -> dict[str, dict]:
    return ct.analyze_all(ct.generate_all_legs())


class Lane49DeterministicTests(unittest.TestCase):
    def test_core_sports_exact_and_non_core_rejected(self):
        self.assertEqual(
            ct.CORE_SPORTS,
            ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"),
        )
        for sport in ct.CORE_SPORTS:
            self.assertEqual(ct.validate_sport(sport.lower()), sport)
        for sport in ("SOC", "SOCCER", "TEN", "TENNIS", "UFC", "MMA", ""):
            with self.assertRaisesRegex(ValueError, "unsupported sport"):
                ct.validate_sport(sport)

    def test_generated_legs_labeled_synthetic_core_sport_and_date_gated(self):
        for sport in ct.CORE_SPORTS:
            legs = ct.generate_sport_legs(sport)
            self.assertGreater(len(legs), 0)
            for leg in legs:
                self.assertEqual(leg.synthetic, "SYNTHETIC")
                self.assertEqual(leg.sport, sport)
                self.assertLessEqual(leg.date, dt.date(2026, 12, 26))
                self.assertGreaterEqual(leg.date, dt.date(2025, 1, 1))
                self.assertTrue(0.0 < leg.predicted_prob < 1.0)
                self.assertGreaterEqual(leg.spread_width, 0.0)
                self.assertIn(leg.outcome_hit, (0, 1))

    def test_post_ceiling_and_holdout_dates_rejected(self):
        for bad in ("2026-12-27", "2026-12-28", "2027-01-01"):
            with self.assertRaisesRegex(ValueError, "after the synthetic ceiling"):
                ct.validate_date(dt.date.fromisoformat(bad))
        bad_leg = make_leg("2026-12-28")
        with self.assertRaisesRegex(ValueError, "after the synthetic ceiling"):
            ct.validate_leg(bad_leg)

    def test_generated_same_sport_same_seed_is_deterministic(self):
        first = ct.generate_sport_legs("NBA", seed=12345, n_rows=300)
        second = ct.generate_sport_legs("NBA", seed=12345, n_rows=300)
        third = ct.generate_sport_legs("NBA", seed=54321, n_rows=300)
        self.assertEqual(first, second)
        self.assertNotEqual(first, third)

    def test_generated_legs_are_labeled_and_sports_are_not_pooled(self):
        for sport in ct.CORE_SPORTS:
            legs = ct.generate_sport_legs(sport)
            self.assertTrue(all(leg.sport == sport for leg in legs))
            row_ids = {leg.row_id for leg in legs}
            self.assertEqual(len(row_ids), len(legs))

    def test_analyze_sport_ignores_other_sports(self):
        nba = ct.generate_sport_legs("NBA", n_rows=400)
        nfl = ct.generate_sport_legs("NFL", n_rows=400)
        only_nba = ct.analyze_sport("NBA", nba)
        mixed = ct.analyze_sport("NBA", list(nba) + list(nfl))
        self.assertEqual(only_nba["n_total"], mixed["n_total"])
        self.assertEqual(only_nba["summary_train"], mixed["summary_train"])
        self.assertEqual(
            [v["variant_id"] for v in only_nba["variants"]],
            [v["variant_id"] for v in mixed["variants"]],
        )

    def test_taker_fee_formula_exact(self):
        self.assertAlmostEqual(ct.taker_fee(0.50), 0.07 * 0.50 * 0.50)
        self.assertAlmostEqual(ct.taker_fee(0.90), 0.0063)
        self.assertAlmostEqual(ct.taker_fee(0.95), 0.07 * 0.95 * 0.05)
        self.assertAlmostEqual(ct.taker_fee(0.0), 0.0)
        self.assertAlmostEqual(ct.taker_fee(1.0), 0.0)
        self.assertAlmostEqual(ct.taker_fee(0.90), 0.0063, places=12)

    def test_fee_adjusted_profit_hit_and_miss(self):
        hit = make_leg("2026-11-01", p=0.90, hit=1)
        miss = make_leg("2026-11-01", p=0.90, hit=0)
        fee = 0.07 * 0.90 * 0.10
        self.assertAlmostEqual(ct.leg_profit(hit), 1.0 - 0.90 - fee)
        self.assertAlmostEqual(ct.leg_profit(miss), -0.90 - fee)
        self.assertLess(ct.leg_profit(hit), 1.0 - 0.90)

    def test_calibration_bin_boundaries_and_emphasis(self):
        self.assertEqual(ct.calibration_bin_for_prob(0.0), "<0.80")
        self.assertEqual(ct.calibration_bin_for_prob(0.80), "0.80-0.85")
        self.assertEqual(ct.calibration_bin_for_prob(0.85), "0.85-0.87")
        self.assertEqual(ct.calibration_bin_for_prob(0.8699), "0.85-0.87")
        self.assertEqual(ct.calibration_bin_for_prob(0.87), "0.87-0.89")
        self.assertEqual(ct.calibration_bin_for_prob(0.93), "0.93-0.95")
        self.assertEqual(ct.calibration_bin_for_prob(0.95), "0.95-0.97")
        self.assertEqual(ct.calibration_bin_for_prob(1.0), "0.97-1.00")
        emphasized = [
            (low, high)
            for _, low, high in ct.CALIBRATION_BINS
            if 0.85 <= low and high <= 0.9500001
        ]
        self.assertEqual(
            emphasized,
            [(0.85, 0.87), (0.87, 0.89), (0.89, 0.91), (0.91, 0.93), (0.93, 0.95)],
        )

    def test_calibration_table_and_summary_exact(self):
        legs = [
            make_leg("2026-11-01", p=0.86, hit=1, index=1),
            make_leg("2026-11-01", p=0.86, hit=0, index=2),
        ]
        table = ct.calibration_table(legs)
        row = next(item for item in table if item["bin"] == "0.85-0.87")
        fee = ct.taker_fee(0.86)
        self.assertEqual(row["n"], 2)
        self.assertAlmostEqual(row["mean_pred"], 0.86)
        self.assertAlmostEqual(row["hit_rate"], 0.5)
        self.assertAlmostEqual(row["gap"], -0.36)
        self.assertAlmostEqual(row["mean_fee"], fee)
        expected_profit = (1.0 - 0.86 - fee) + (-0.86 - fee)
        self.assertAlmostEqual(row["profit_per_contract"], expected_profit / 2)
        self.assertAlmostEqual(row["roi"], expected_profit / (2.0 * (0.86 + fee)))
        summary = ct.calibration_summary(legs)
        self.assertEqual(summary["n"], 2)
        self.assertAlmostEqual(summary["ece"], 0.36)
        self.assertAlmostEqual(
            summary["brier"], ((0.86 - 1.0) ** 2 + (0.86 - 0.0) ** 2) / 2.0
        )
        self.assertAlmostEqual(summary["max_abs_gap_85_95"], 0.36)
        self.assertAlmostEqual(summary["net_profit"], expected_profit)

    def test_train_and_check_split_boundaries(self):
        legs = [
            make_leg("2026-11-30", index=1),
            make_leg("2026-12-01", index=2),
            make_leg("2026-12-26", index=3),
        ]
        train, check = ct.split_legs(legs)
        self.assertEqual([leg.date.isoformat() for leg in train], ["2026-11-30"])
        self.assertEqual(
            [leg.date.isoformat() for leg in check], ["2026-12-01", "2026-12-26"]
        )
        with self.assertRaisesRegex(ValueError, "after the synthetic ceiling"):
            ct.split_legs([make_leg("2027-01-02")])

    def test_variant_membership_threshold_inclusive_and_spread_filter(self):
        at_threshold = make_leg("2026-11-01", p=0.93, spread=0.02)
        above = make_leg("2026-11-01", p=0.9301, spread=0.03)
        below = make_leg("2026-11-01", p=0.9299, spread=0.01)
        self.assertTrue(ct.matches_variant(at_threshold, 0.93, "none"))
        self.assertTrue(ct.matches_variant(at_threshold, 0.93, "narrow"))
        self.assertTrue(ct.matches_variant(above, 0.93, "none"))
        self.assertFalse(ct.matches_variant(above, 0.93, "narrow"))
        self.assertFalse(ct.matches_variant(below, 0.93, "none"))
        with self.assertRaisesRegex(ValueError, "unknown spread filter"):
            ct.matches_variant(at_threshold, 0.93, "wide")

    def test_variant_catalog_has_36_unique_preregistered_rules(self):
        specs = ct.variant_specs()
        self.assertEqual(len(specs), 36)
        self.assertEqual(len({spec["variant_id"] for spec in specs}), 36)
        self.assertEqual(
            ct.THRESHOLDS,
            (0.90, 0.93, 0.95),
        )
        self.assertEqual(ct.FILTERS, ("none", "narrow"))
        for sport in ct.CORE_SPORTS:
            sport_specs = [spec for spec in specs if spec["sport"] == sport]
            self.assertEqual(len(sport_specs), 6)
            pairs = {(spec["threshold"], spec["spread_filter"]) for spec in sport_specs}
            self.assertEqual(
                pairs,
                {
                    (0.90, "none"),
                    (0.90, "narrow"),
                    (0.93, "none"),
                    (0.93, "narrow"),
                    (0.95, "none"),
                    (0.95, "narrow"),
                },
            )

    def test_train_verdict_requires_minimum_sample_and_positive_profit(self):
        positive = [make_leg("2026-11-01", p=0.90, hit=1, index=i) for i in range(250)]
        low_sample = positive[:199]
        losing = [make_leg("2026-11-01", p=0.90, hit=0, index=i) for i in range(250)]
        self.assertEqual(
            ct.train_verdict(ct.subset_metrics(positive)),
            ("NOMINATE_FOR_FORWARD_PAPER_TEST", "POSITIVE_AFTER_FEE"),
        )
        self.assertEqual(
            ct.train_verdict(ct.subset_metrics(low_sample)),
            ("KILL", "LOW_SAMPLE"),
        )
        self.assertEqual(
            ct.train_verdict(ct.subset_metrics(losing)),
            ("KILL", "NON_POSITIVE_AFTER_FEE"),
        )

    def test_check_status_categories(self):
        self.assertEqual(ct.check_status(ct.subset_metrics([])), "NO_CHECK_ROWS")
        small = [make_leg("2026-12-05", hit=1, index=i) for i in range(10)]
        self.assertEqual(
            ct.check_status(ct.subset_metrics(small)), "CHECK_INSUFFICIENT_SAMPLE"
        )
        positive = [make_leg("2026-12-05", p=0.90, hit=1, index=i) for i in range(250)]
        self.assertEqual(ct.check_status(ct.subset_metrics(positive)), "CHECK_POSITIVE")
        negative = [make_leg("2026-12-05", p=0.90, hit=0, index=i) for i in range(250)]
        self.assertEqual(ct.check_status(ct.subset_metrics(negative)), "CHECK_NEGATIVE")

    def test_check_rows_cannot_turn_train_kill_into_nomination(self):
        train = [make_leg("2026-11-30", p=0.90, hit=0, index=i) for i in range(300)]
        check = [make_leg("2026-12-05", p=0.90, hit=1, index=1000 + i) for i in range(300)]
        variant = ct.evaluate_variant(train + check, "NBA", 0.90, "none")
        self.assertEqual(variant["train_verdict"], "KILL")
        self.assertEqual(variant["check_status"], "CHECK_POSITIVE")
        self.assertGreater(variant["check"]["net_profit"], 0.0)
        self.assertLess(variant["train"]["net_profit"], 0.0)

    def test_positive_train_selection_is_unaffected_by_negative_check(self):
        train = [make_leg("2026-11-30", p=0.90, hit=1, index=i) for i in range(300)]
        check = [make_leg("2026-12-05", p=0.90, hit=0, index=1000 + i) for i in range(300)]
        variant = ct.evaluate_variant(train + check, "NBA", 0.90, "none")
        self.assertEqual(variant["train_verdict"], "NOMINATE_FOR_FORWARD_PAPER_TEST")
        self.assertEqual(variant["check_status"], "CHECK_NEGATIVE")
        self.assertGreater(variant["train"]["net_profit"], 0.0)

    def test_spread_filter_only_excludes_wider_rows(self):
        narrow = make_leg("2026-11-01", p=0.94, spread=0.02, index=1)
        wide = make_leg("2026-11-01", p=0.94, spread=0.03, index=2)
        legs = [narrow, wide]
        unfiltered = ct.subset_metrics([leg for leg in legs if ct.matches_variant(leg, 0.93, "none")])
        filtered = ct.subset_metrics([leg for leg in legs if ct.matches_variant(leg, 0.93, "narrow")])
        self.assertEqual(unfiltered["n"], 2)
        self.assertEqual(filtered["n"], 1)
        self.assertAlmostEqual(filtered["mean_spread"], 0.02)

    def test_variant_evaluation_isolates_sport(self):
        nba = [make_leg("2026-11-30", p=0.94, hit=1, sport="NBA", index=i) for i in range(250)]
        nfl = [make_leg("2026-11-30", p=0.94, hit=0, sport="NFL", index=i) for i in range(250)]
        variant = ct.evaluate_variant(nba + nfl, "NBA", 0.93, "none")
        self.assertEqual(variant["sport"], "NBA")
        self.assertEqual(variant["train"]["n"], 250)
        self.assertEqual(variant["train"]["hits"], 250)

    def test_ledger_records_every_variant_with_synthetic_and_no_lookahead_flag(self):
        results = default_results()
        rows = ct.ledger_rows(results)
        self.assertEqual(len(rows), 36)
        self.assertEqual(len({row["variant_id"] for row in rows}), 36)
        self.assertEqual({row["sport"] for row in rows}, set(ct.CORE_SPORTS))
        for row in rows:
            self.assertEqual(row["synthetic"], "SYNTHETIC")
            self.assertEqual(row["selection_uses_dates_after_2026_11_30"], "no")
            self.assertEqual(row["historical_use"], "kill_or_nominate_forward_paper_test_only")
            self.assertIn(row["train_verdict"], ("KILL", "NOMINATE_FOR_FORWARD_PAPER_TEST"))
            self.assertTrue(row["train_window"].startswith("through 2026-11-30"))
            self.assertEqual(row["check_window"], "2026-12-01..2026-12-26")

    def test_report_contains_required_caveats_and_each_sport(self):
        results = default_results()
        report = ct.build_report(results)
        self.assertIn("SYNTHETIC", report)
        self.assertIn("0.07 * P * (1 - P)", report)
        self.assertIn("2026-11-30", report)
        self.assertIn("2026-12-01 through 2026-12-26", report)
        self.assertIn("holdout", report.lower())
        self.assertIn(
            "Historical results can only KILL an idea or NOMINATE it for a forward paper test",
            report,
        )
        self.assertIn("no pooling", report.lower())
        for sport in ct.CORE_SPORTS:
            self.assertIn(f"### {sport}", report)
            self.assertIn(f"- **{sport} —", report)

    def test_offseason_sports_have_no_check_rows_status(self):
        results = default_results()
        for sport in ("NCAAF", "MLB"):
            self.assertEqual(results[sport]["n_check"], 0)
            statuses = {variant["check_status"] for variant in results[sport]["variants"]}
            self.assertEqual(statuses, {"NO_CHECK_ROWS"})

    def test_all_sports_analyzed_separately_and_all_variants_recorded(self):
        results = default_results()
        self.assertEqual(list(results.keys()), list(ct.CORE_SPORTS))
        total_variants = 0
        for sport in ct.CORE_SPORTS:
            result = results[sport]
            self.assertEqual(result["sport"], sport)
            self.assertEqual(result["synthetic"], "SYNTHETIC")
            self.assertEqual(len(result["variants"]), 6)
            total_variants += len(result["variants"])
            self.assertEqual(
                result["sport_verdict"],
                "NOMINATE_FOR_FORWARD_PAPER_TEST"
                if result["nominated_variants"]
                else "KILL",
            )
        self.assertEqual(total_variants, 36)

    def test_roi_and_profit_include_fees(self):
        legs = [make_leg("2026-11-01", p=0.92, hit=1, index=i) for i in range(300)]
        metrics = ct.subset_metrics(legs)
        gross_edge = metrics["hit_rate"] - metrics["mean_pred"]
        self.assertAlmostEqual(metrics["edge_after_fee"], gross_edge - metrics["mean_fee"])
        self.assertAlmostEqual(metrics["net_profit"], metrics["n"] * metrics["edge_after_fee"])
        self.assertLess(metrics["net_profit"], metrics["n"] * gross_edge)
        self.assertAlmostEqual(
            metrics["roi"], metrics["net_profit"] / metrics["total_cost"]
        )


if __name__ == "__main__":
    unittest.main()
