#!/usr/bin/env python3
"""Deterministic synthetic tests for outputs/lane56/combo_fee_drag.py."""

import csv
import math
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

import combo_fee_drag as cfd  # noqa: E402


def simple_ticket(
    sport="NBA",
    prices=(0.5, 0.5),
    stake=100.0,
    rho=0.0,
    product="KALSHI_COMBO",
    date_text="2026-11-03",
):
    return {
        "sport": sport,
        "product": product,
        "synthetic_date": date_text,
        "stake": stake,
        "rho": rho,
        "legs": cfd.make_legs(sport, list(prices)),
    }


class FeeFormulaTests(unittest.TestCase):
    def test_taker_fee_is_dollars_not_cents_scaled(self):
        self.assertAlmostEqual(cfd.taker_fee(0.50), 0.0175, places=12)
        self.assertAlmostEqual(cfd.taker_fee(0.60), 0.0168, places=12)
        self.assertAlmostEqual(cfd.taker_fee(0.25), 0.013125, places=12)
        self.assertAlmostEqual(cfd.taker_fee(1.0), 0.0, places=12)
        self.assertNotAlmostEqual(cfd.taker_fee(0.50), 1.75, places=6)
        self.assertNotAlmostEqual(cfd.taker_fee(0.50), 0.000175, places=9)

    def test_stake_validation_all_types(self):
        for value in (10, 0.01, 100.0):
            ok, code, _ = cfd.validate_stake(value)
            self.assertTrue(ok)
            self.assertEqual(code, "STAKE_OK")
        for value, code in (
            (float("nan"), "REJECT_NAN_STAKE"),
            (float("inf"), "REJECT_INF_STAKE"),
            (float("-inf"), "REJECT_INF_STAKE"),
            (0, "REJECT_NONPOSITIVE_STAKE"),
            (0.0, "REJECT_NONPOSITIVE_STAKE"),
            (-5, "REJECT_NONPOSITIVE_STAKE"),
            (True, "REJECT_BOOL_STAKE"),
            (False, "REJECT_BOOL_STAKE"),
            ("25", "REJECT_NON_NUMERIC_STAKE"),
            ("$25", "REJECT_NON_NUMERIC_STAKE"),
            (None, "REJECT_NON_NUMERIC_STAKE"),
        ):
            ok, actual, _ = cfd.validate_stake(value)
            self.assertFalse(ok, value)
            self.assertEqual(actual, code, value)

    def test_leg_price_validation_all_types(self):
        for value in (0.01, 0.5, 1):
            ok, code, _ = cfd.validate_leg_price(value)
            self.assertTrue(ok, value)
            self.assertEqual(code, "PRICE_OK")
        for value, code in (
            (float("nan"), "REJECT_NAN_PRICE"),
            (float("inf"), "REJECT_INF_PRICE"),
            (float("-inf"), "REJECT_INF_PRICE"),
            (0, "REJECT_NONPOSITIVE_PRICE"),
            (-0.1, "REJECT_NONPOSITIVE_PRICE"),
            (True, "REJECT_BOOL_PRICE"),
            (False, "REJECT_BOOL_PRICE"),
            ("0.60", "REJECT_NON_NUMERIC_PRICE"),
            (None, "REJECT_NON_NUMERIC_PRICE"),
            (1.01, "REJECT_PRICE_ABOVE_ONE"),
        ):
            ok, actual, _ = cfd.validate_leg_price(value)
            self.assertFalse(ok, value)
            self.assertEqual(actual, code, value)

    def test_invalid_stake_and_price_rejected_before_multiplier_math(self):
        ticket = simple_ticket()
        ticket["stake"] = float("nan")
        ticket["legs"][0]["side"] = "yes *prot"
        result = cfd.evaluate_ticket("bad_stake_priority", ticket)
        self.assertEqual(result["status"], "REJECTED")
        self.assertEqual(result["reason_code"], "REJECT_NAN_STAKE")
        self.assertIsNone(result["gross_ind_multiplier"])
        self.assertIsNone(result["net_ind_legsum"])

        ticket = simple_ticket()
        ticket["legs"][1]["price"] = float("inf")
        ticket["legs"][0]["side"] = "yes *prot"
        result = cfd.evaluate_ticket("bad_price_priority", ticket)
        self.assertEqual(result["status"], "REJECTED")
        self.assertEqual(result["reason_code"], "REJECT_INF_PRICE")
        self.assertIsNone(result["gross_ind_multiplier"])
        self.assertIsNone(result["correlation_prob"])


class RuleGuardTests(unittest.TestCase):
    def test_exact_prot_side_rule(self):
        for side in ("YES *PROT", "NO"):
            ticket = simple_ticket()
            ticket["legs"][0]["side"] = side
            result = cfd.evaluate_ticket("side_ok", ticket)
            self.assertEqual(result["status"], "VALID", side)
        for side in (
            "yes *prot",
            None,
            "Yes *PROT",
            "YES *PROT ",
            " YES *PROT",
            "YES",
            "YES ",
            "YES *prot",
            "",
        ):
            ticket = simple_ticket()
            ticket["legs"][0]["side"] = side
            result = cfd.evaluate_ticket("side_bad", ticket)
            self.assertEqual(result["status"], "REJECTED", repr(side))
            self.assertEqual(result["reason_code"], "REJECT_INVALID_SIDE")

    def test_dabble_exactly_16_legs(self):
        good = simple_ticket(prices=[0.6] * 16, product="DABBLE_SLIP")
        self.assertEqual(cfd.evaluate_ticket("dabble16", good)["status"], "VALID")
        for n in (15, 17):
            bad = simple_ticket(prices=[0.6] * n, product="DABBLE_SLIP")
            result = cfd.evaluate_ticket("dabble_bad", bad)
            self.assertEqual(result["status"], "REJECTED")
            self.assertEqual(result["reason_code"], "REJECT_DABBLE_LEG_COUNT")
            self.assertIsNone(result["gross_ind_multiplier"])

    def test_capped_player_swaps_same_tier_not_tighter_rung(self):
        ticket = simple_ticket(prices=[0.6])
        ladder, requested, alternative = cfd.make_ladder_with_alt("NBA")
        ticket["legs"][0].update(
            {"player": requested, "tier": "T2", "side": "YES *PROT"}
        )
        ticket["ladder"] = ladder
        result = cfd.evaluate_ticket("capped_swap", ticket)
        self.assertEqual(result["status"], "VALID")
        self.assertEqual(result["reason_code"], "OK_SAME_TIER_SWAP")
        self.assertEqual(result["requested_player"], requested)
        self.assertEqual(result["placed_player"], alternative)
        self.assertNotEqual(result["placed_player"], result["requested_player"])
        self.assertAlmostEqual(result["gross_ind_multiplier"], 1 / 0.6, places=12)

    def test_capped_without_alternative_rejects_never_tighter(self):
        ticket = simple_ticket(prices=[0.6])
        ladder, requested = cfd.make_ladder_without_alt("NFL")
        ticket["legs"][0].update(
            {"player": requested, "tier": "T2", "side": "YES *PROT"}
        )
        ticket["ladder"] = ladder
        result = cfd.evaluate_ticket("capped_no_alt", ticket)
        self.assertEqual(result["status"], "REJECTED")
        self.assertEqual(result["reason_code"], "REJECT_NO_SAME_TIER_ALT")
        self.assertEqual(result["placed_player"], "")
        self.assertIsNone(result["gross_ind_multiplier"])

    def test_uncapped_player_kept(self):
        ticket = simple_ticket(prices=[0.6])
        ladder, requested, _ = cfd.make_ladder_with_alt("NHL")
        for row in ladder:
            if row["player"] == requested and row["rung"] == "safer_ceiling":
                row["exposure"] = 10
        ticket["legs"][0].update(
            {"player": requested, "tier": "T2", "side": "YES *PROT"}
        )
        ticket["ladder"] = ladder
        result = cfd.evaluate_ticket("uncapped", ticket)
        self.assertEqual(result["status"], "VALID")
        self.assertEqual(result["reason_code"], "OK")
        self.assertEqual(result["placed_player"], requested)

    def test_core_six_and_date_rules(self):
        for sport in ("soccer", "tennis", "UFC", "nba"):
            ticket = simple_ticket(sport=sport)
            result = cfd.evaluate_ticket("noncore", ticket)
            self.assertEqual(result["status"], "REJECTED", sport)
            self.assertEqual(result["reason_code"], "REJECT_UNSUPPORTED_SPORT")
        for date_text, expected in (
            ("2026-12-26", None),
            ("2026-12-27", "REJECT_DATE_AFTER_CAP"),
            ("2026-12-28", "REJECT_HOLDOUT_DATE"),
            ("2027-02-25", "REJECT_HOLDOUT_DATE"),
            ("2027-02-26", "REJECT_DATE_AFTER_CAP"),
            ("not-a-date", "REJECT_INVALID_DATE"),
        ):
            ticket = simple_ticket(date_text=date_text)
            result = cfd.evaluate_ticket("date", ticket)
            if expected is None:
                self.assertEqual(result["status"], "VALID", date_text)
            else:
                self.assertEqual(result["status"], "REJECTED", date_text)
                self.assertEqual(result["reason_code"], expected, date_text)


class MultiplierAndFeeMathTests(unittest.TestCase):
    def test_independence_decimal_product_multiplier(self):
        result = cfd.evaluate_ticket("m2", simple_ticket(prices=(0.5, 0.5)))
        self.assertAlmostEqual(result["independence_prob"], 0.25, places=12)
        self.assertAlmostEqual(result["gross_ind_multiplier"], 4.0, places=12)
        result3 = cfd.evaluate_ticket(
            "m3", simple_ticket(prices=(0.5, 0.4, 0.8), rho=0.0)
        )
        self.assertAlmostEqual(result3["independence_prob"], 0.16, places=12)
        self.assertAlmostEqual(result3["gross_ind_multiplier"], 6.25, places=12)

    def test_correlation_adjusted_multiplier(self):
        result = cfd.evaluate_ticket(
            "corr", simple_ticket(prices=(0.5, 0.5), rho=0.10)
        )
        self.assertAlmostEqual(result["correlation_factor"], 1.10, places=12)
        self.assertAlmostEqual(result["correlation_prob"], 0.275, places=12)
        self.assertAlmostEqual(result["gross_corr_multiplier"], 1 / 0.275, places=12)
        self.assertLess(result["gross_corr_multiplier"], result["gross_ind_multiplier"])

    def test_single_combo_fee_exact_math(self):
        result = cfd.evaluate_ticket("fee_single", simple_ticket(prices=(0.5, 0.5)))
        expected_fee = 0.07 * 0.25 * 0.75
        self.assertAlmostEqual(
            result["fee_single_ind_per_contract"], expected_fee, places=12
        )
        self.assertAlmostEqual(
            result["net_ind_single"], 4.0 * (1.0 - expected_fee), places=12
        )
        self.assertAlmostEqual(
            result["fee_drag_single_ind_multiplier"],
            4.0 * expected_fee,
            places=12,
        )
        self.assertAlmostEqual(
            result["fee_total_single_ind_for_stake"],
            100.0 * 4.0 * expected_fee,
            places=10,
        )

    def test_summed_per_leg_fee_exact_math(self):
        result = cfd.evaluate_ticket("fee_legs", simple_ticket(prices=(0.5, 0.5)))
        expected_sum = 2 * 0.07 * 0.5 * 0.5
        self.assertAlmostEqual(
            result["fee_leg_sum_per_contract"], expected_sum, places=12
        )
        self.assertAlmostEqual(
            result["net_ind_legsum"], 4.0 * (1.0 - expected_sum), places=12
        )
        self.assertAlmostEqual(
            result["fee_total_legsum_ind_for_stake"],
            100.0 * 4.0 * expected_sum,
            places=10,
        )
        self.assertAlmostEqual(
            result["fee_drag_legsum_ind_multiplier"],
            4.0 * expected_sum,
            places=12,
        )

    def test_fee_single_uses_combo_contract_price(self):
        result = cfd.evaluate_ticket(
            "fee_corr", simple_ticket(prices=(0.5, 0.5), rho=0.10)
        )
        expected = 0.07 * 0.275 * 0.725
        self.assertAlmostEqual(
            result["fee_single_corr_per_contract"], expected, places=12
        )
        self.assertAlmostEqual(
            result["net_corr_single"],
            (1 / 0.275) * (1.0 - expected),
            places=12,
        )


class RankingTests(unittest.TestCase):
    def test_ranking_grid_shape_and_dates(self):
        results = cfd.evaluate_all()
        self.assertEqual(len(results), 147)
        self.assertEqual(len({row["case_id"] for row in results}), 147)
        for sport in cfd.CORE_SPORTS:
            ranking = [
                row
                for row in results
                if row["sport"] == sport and row["in_ranking"]
            ]
            self.assertEqual(len(ranking), 16, sport)
            self.assertEqual(
                sorted({row["leg_count"] for row in ranking}),
                sorted(cfd.LEG_COUNTS),
            )
            self.assertTrue(all(row["status"] == "VALID" for row in ranking))
            self.assertTrue(
                all(row["synthetic_date"] <= "2026-12-26" for row in ranking)
            )
            for row in ranking:
                self.assertGreater(row["gross_ind_multiplier"], 0)
                self.assertGreater(row["gross_corr_multiplier"], 0)
                self.assertLess(row["correlation_prob"], 1)

    def test_correlation_reorders_all_six_sports(self):
        results = cfd.evaluate_all()
        summary = cfd.summarize_rankings(results)
        self.assertTrue(summary["all_sports_correlation_reorders"])
        for sport in cfd.CORE_SPORTS:
            item = summary["by_sport"][sport]
            self.assertTrue(item["correlation_reorders_gross"], sport)
            self.assertGreater(item["correlation_inversions"], 0, sport)

    def test_single_combo_fee_does_not_reorder_any_sport(self):
        results = cfd.evaluate_all()
        summary = cfd.summarize_rankings(results)
        self.assertFalse(summary["all_sports_single_fee_reorders"])
        for sport in cfd.CORE_SPORTS:
            item = summary["by_sport"][sport]
            self.assertFalse(item["single_fee_reorders_ind"], sport)
            self.assertFalse(item["single_fee_reorders_corr"], sport)
            self.assertEqual(item["single_fee_inversions"], 0, sport)

    def test_summed_leg_fees_reorder_all_six_sports(self):
        results = cfd.evaluate_all()
        summary = cfd.summarize_rankings(results)
        self.assertTrue(summary["all_sports_legsum_reorders"])
        for sport in cfd.CORE_SPORTS:
            item = summary["by_sport"][sport]
            self.assertTrue(item["legsum_reorders_ind"], sport)
            self.assertTrue(item["legsum_reorders_corr"], sport)
            self.assertGreater(item["legsum_inversions"], 0, sport)

    def test_specific_same_tier_swaps_in_ranking(self):
        results = cfd.evaluate_all()
        by_id = {row["case_id"]: row for row in results}
        # NBA 2-leg: fee-heavy balanced ticket outranks skew gross,
        # but summed per-leg fees flip that order.
        balanced = by_id["rank_NBA_n2_balanced_fee_heavy"]
        skew = by_id["rank_NBA_n2_skew_fee_light"]
        self.assertLess(
            balanced["rank_gross_ind"], skew["rank_gross_ind"]
        )
        self.assertEqual(
            balanced["rank_gross_ind"], balanced["rank_net_ind_single"]
        )
        self.assertGreater(
            balanced["rank_net_ind_legsum"], skew["rank_net_ind_legsum"]
        )
        # Higher-correlation ticket can be gross-first but correlation-last.
        high_corr = by_id["rank_NBA_n2_lower_price_high_corr"]
        base = by_id["rank_NBA_n2_base_zero_corr"]
        self.assertLess(high_corr["rank_gross_ind"], base["rank_gross_ind"])
        self.assertGreater(high_corr["rank_gross_corr"], base["rank_gross_corr"])

    def test_ranking_metrics_and_ranks_are_finite(self):
        results = cfd.evaluate_all()
        ranking = [row for row in results if row["in_ranking"]]
        for row in ranking:
            for variant in cfd.RANK_VARIANTS:
                rank = row[f"rank_{variant}"]
                self.assertIsInstance(rank, int)
                self.assertGreaterEqual(rank, 1)
                self.assertLessEqual(rank, 16)
            for key in (
                "gross_ind_multiplier",
                "gross_corr_multiplier",
                "fee_single_ind_per_contract",
                "fee_single_corr_per_contract",
                "fee_leg_sum_per_contract",
                "net_ind_single",
                "net_corr_single",
                "net_ind_legsum",
                "net_corr_legsum",
            ):
                self.assertTrue(math.isfinite(row[key]), (row["case_id"], key))


class GuardSuiteAndCsvTests(unittest.TestCase):
    def test_all_guard_cases_have_expected_status(self):
        results = cfd.evaluate_all()
        by_id = {row["case_id"]: row for row in results}
        for sport in cfd.CORE_SPORTS:
            self.assertEqual(
                by_id[f"guard_valid_dabble_16_{sport}"]["status"], "VALID"
            )
            for prefix, expected_code in (
                ("guard_dabble_15", "REJECT_DABBLE_LEG_COUNT"),
                ("guard_dabble_17", "REJECT_DABBLE_LEG_COUNT"),
                ("guard_invalid_side", "REJECT_INVALID_SIDE"),
                ("guard_capped_no_alt", "REJECT_NO_SAME_TIER_ALT"),
            ):
                row = by_id[f"{prefix}_{sport}"]
                self.assertEqual(row["status"], "REJECTED", row["case_id"])
                self.assertEqual(row["reason_code"], expected_code)
                self.assertIsNone(row["gross_ind_multiplier"])
            stake_row = by_id[f"guard_invalid_stake_{sport}"]
            self.assertEqual(stake_row["status"], "REJECTED")
            self.assertTrue(stake_row["reason_code"].endswith("_STAKE"), stake_row["reason_code"])
            price_row = by_id[f"guard_invalid_price_{sport}"]
            self.assertEqual(price_row["status"], "REJECTED")
            self.assertTrue(price_row["reason_code"].endswith("_PRICE"), price_row["reason_code"])
            swap_row = by_id[f"guard_capped_swap_{sport}"]
            self.assertEqual(swap_row["status"], "VALID")
            self.assertEqual(swap_row["reason_code"], "OK_SAME_TIER_SWAP")
            self.assertNotEqual(swap_row["placed_player"], swap_row["requested_player"])
        for non_core in ("soccer", "tennis", "UFC"):
            row = by_id[f"guard_non_core_{non_core}"]
            self.assertEqual(row["status"], "REJECTED")
            self.assertEqual(row["reason_code"], "REJECT_UNSUPPORTED_SPORT")

    def test_all_rows_are_synthetic_and_never_live(self):
        results = cfd.evaluate_all()
        for row in results:
            self.assertIs(row["live_placement"], False)
            self.assertIs(row["synthetic"], True)
            self.assertIn(row["status"], ("VALID", "REJECTED"))

    def test_evaluation_is_deterministic(self):
        self.assertEqual(cfd.evaluate_all(), cfd.evaluate_all())

    def test_ticket_cases_csv_matches_generated_results(self):
        path = Path(__file__).resolve().with_name("ticket_cases.csv")
        self.assertTrue(path.exists(), "ticket_cases.csv should be generated by combo_fee_drag.py")
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            self.assertEqual(reader.fieldnames, cfd.CSV_COLUMNS)
            rows = list(reader)
        expected = cfd.evaluate_all()
        self.assertEqual(len(rows), len(expected))
        self.assertEqual([r["case_id"] for r in rows], [r["case_id"] for r in expected])
        for csv_row, generated in zip(rows, expected):
            self.assertEqual(csv_row["sport"], generated["sport"])
            self.assertEqual(csv_row["status"], generated["status"])
            self.assertEqual(csv_row["reason_code"], generated["reason_code"])
            self.assertEqual(csv_row["live_placement"], str(generated["live_placement"]))
            self.assertEqual(csv_row["synthetic"], str(generated["synthetic"]))
            for rank_key in (
                "rank_gross_ind",
                "rank_gross_corr",
                "rank_net_ind_single",
                "rank_net_corr_single",
                "rank_net_ind_legsum",
                "rank_net_corr_legsum",
            ):
                expected_rank = generated[rank_key]
                self.assertEqual(
                    csv_row[rank_key],
                    "" if expected_rank is None else str(expected_rank),
                )


if __name__ == "__main__":
    unittest.main()
