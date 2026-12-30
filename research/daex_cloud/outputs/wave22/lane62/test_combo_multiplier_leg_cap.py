#!/usr/bin/env python3
"""Deterministic synthetic tests for outputs/lane62/combo_multiplier_leg_cap.py."""

import csv
import math
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

import combo_multiplier_leg_cap as study  # noqa: E402


def sample_ticket(
    sport="NBA",
    prices=(0.5, 0.5),
    stake=100.0,
    rho=0.0,
    product="KALSHI_COMBO",
    date_text="2026-10-15",
    protected=True,
):
    return {
        "sport": sport,
        "product": product,
        "synthetic_date": date_text,
        "stake": stake,
        "rho": rho,
        "protected_picks_enabled": protected,
        "legs": study.make_legs(sport, list(prices)),
    }


class FeeAndMathTests(unittest.TestCase):
    def test_taker_fee_dollars_not_multiplied_by_100(self):
        self.assertAlmostEqual(study.taker_fee(0.50), 0.0175, places=12)
        self.assertAlmostEqual(study.taker_fee(0.60), 0.0168, places=12)
        self.assertAlmostEqual(study.taker_fee(0.25), 0.013125, places=12)
        self.assertAlmostEqual(study.taker_fee(1.0), 0.0, places=12)
        self.assertNotAlmostEqual(study.taker_fee(0.50), 1.75, places=6)
        self.assertNotAlmostEqual(study.taker_fee(0.50), 0.000175, places=9)

    def test_independence_multiplier_exact(self):
        row = study.evaluate_ticket("m2", sample_ticket(prices=(0.5, 0.5)))
        self.assertAlmostEqual(row["independence_prob"], 0.25, places=12)
        self.assertAlmostEqual(row["gross_ind_multiplier"], 4.0, places=12)
        row3 = study.evaluate_ticket(
            "m3", sample_ticket(prices=(0.5, 0.4, 0.8))
        )
        self.assertAlmostEqual(row3["independence_prob"], 0.16, places=12)
        self.assertAlmostEqual(row3["gross_ind_multiplier"], 6.25, places=12)

    def test_correlation_factor_and_adjusted_multiplier(self):
        row = study.evaluate_ticket(
            "corr", sample_ticket(prices=(0.5, 0.5), rho=0.10)
        )
        self.assertAlmostEqual(row["correlation_factor"], 1.10, places=12)
        self.assertAlmostEqual(row["correlation_prob"], 0.275, places=12)
        self.assertLess(row["correlation_prob"], 1.0)
        self.assertAlmostEqual(row["gross_corr_multiplier"], 1 / 0.275, places=12)
        self.assertLess(row["gross_corr_multiplier"], row["gross_ind_multiplier"])

    def test_single_combo_fee_exact(self):
        row = study.evaluate_ticket("single", sample_ticket(prices=(0.5, 0.5)))
        fee = 0.07 * 0.25 * 0.75
        self.assertAlmostEqual(row["fee_single_ind_per_contract"], fee, places=12)
        self.assertAlmostEqual(row["net_ind_single"], 4.0 * (1 - fee), places=12)
        self.assertAlmostEqual(row["net_ind_single"], 4.0 - 0.07 + 0.07 / 4.0, places=12)
        self.assertAlmostEqual(
            row["fee_total_single_ind_for_stake"], 100.0 * 4.0 * fee, places=10
        )

    def test_summed_per_leg_fees_exact(self):
        row = study.evaluate_ticket("legsum", sample_ticket(prices=(0.5, 0.5)))
        fee_sum = 2 * 0.07 * 0.5 * 0.5
        self.assertAlmostEqual(row["fee_leg_sum_per_contract"], fee_sum, places=12)
        self.assertAlmostEqual(row["net_ind_legsum"], 4.0 * (1 - fee_sum), places=12)
        self.assertAlmostEqual(
            row["fee_total_legsum_ind_for_stake"], 100.0 * 4.0 * fee_sum, places=10
        )

    def test_corr_single_fee_uses_corr_combo_price(self):
        row = study.evaluate_ticket(
            "corr_fee", sample_ticket(prices=(0.5, 0.5), rho=0.10)
        )
        fee = 0.07 * 0.275 * 0.725
        self.assertAlmostEqual(row["fee_single_corr_per_contract"], fee, places=12)
        self.assertAlmostEqual(
            row["net_corr_single"], (1 / 0.275) * (1 - fee), places=12
        )


class ValidationGuardTests(unittest.TestCase):
    def test_stake_validation_all_types(self):
        for value in (1, 0.01, 100):
            ok, code = study.validate_stake(value)
            self.assertTrue(ok)
            self.assertEqual(code, "STAKE_OK")
        for value, code in (
            (float("nan"), "REJECT_NAN_STAKE"),
            (float("inf"), "REJECT_INF_STAKE"),
            (float("-inf"), "REJECT_INF_STAKE"),
            (0, "REJECT_NONPOSITIVE_STAKE"),
            (-2.0, "REJECT_NONPOSITIVE_STAKE"),
            (True, "REJECT_BOOL_STAKE"),
            (False, "REJECT_BOOL_STAKE"),
            ("25", "REJECT_NON_NUMERIC_STAKE"),
            ("$25", "REJECT_NON_NUMERIC_STAKE"),
            (None, "REJECT_NON_NUMERIC_STAKE"),
        ):
            ok, actual = study.validate_stake(value)
            self.assertFalse(ok, value)
            self.assertEqual(actual, code, value)

    def test_price_validation_all_types(self):
        for value in (0.01, 0.5, 1):
            ok, code = study.validate_price(value)
            self.assertTrue(ok, value)
            self.assertEqual(code, "PRICE_OK")
        for value, code in (
            (float("nan"), "REJECT_NAN_PRICE"),
            (float("inf"), "REJECT_INF_PRICE"),
            (float("-inf"), "REJECT_INF_PRICE"),
            (0, "REJECT_NONPOSITIVE_PRICE"),
            (-0.15, "REJECT_NONPOSITIVE_PRICE"),
            (True, "REJECT_BOOL_PRICE"),
            (False, "REJECT_BOOL_PRICE"),
            ("0.60", "REJECT_NON_NUMERIC_PRICE"),
            (None, "REJECT_NON_NUMERIC_PRICE"),
            (1.01, "REJECT_PRICE_ABOVE_ONE"),
        ):
            ok, actual = study.validate_price(value)
            self.assertFalse(ok, value)
            self.assertEqual(actual, code, value)

    def test_invalid_stake_and_price_rejected_before_math(self):
        ticket = sample_ticket()
        ticket["stake"] = float("nan")
        ticket["legs"][0]["side"] = "yes *prot"
        row = study.evaluate_ticket("bad_stake", ticket)
        self.assertEqual(row["status"], "REJECTED")
        self.assertEqual(row["reason_code"], "REJECT_NAN_STAKE")
        self.assertIsNone(row["gross_ind_multiplier"])
        self.assertIsNone(row["net_ind_legsum"])

        ticket = sample_ticket()
        ticket["legs"][1]["price"] = float("inf")
        ticket["legs"][0]["side"] = "yes *prot"
        row = study.evaluate_ticket("bad_price", ticket)
        self.assertEqual(row["status"], "REJECTED")
        self.assertEqual(row["reason_code"], "REJECT_INF_PRICE")
        self.assertIsNone(row["gross_ind_multiplier"])
        self.assertIsNone(row["correlation_prob"])

    def test_non_core_sports_rejected(self):
        for sport in ("soccer", "tennis", "UFC", "nba"):
            row = study.evaluate_ticket("noncore", sample_ticket(sport=sport))
            self.assertEqual(row["status"], "REJECTED", sport)
            self.assertEqual(row["reason_code"], "REJECT_UNSUPPORTED_SPORT")

    def test_dates_on_or_after_2026_12_27_rejected(self):
        for text, expected in (
            ("2026-12-26", None),
            ("2026-12-27", "REJECT_DATE_ON_OR_AFTER_2026_12_27"),
            ("2026-12-28", "REJECT_DATE_ON_OR_AFTER_2026_12_27"),
            ("2027-02-25", "REJECT_DATE_ON_OR_AFTER_2026_12_27"),
            ("2027-02-26", "REJECT_DATE_ON_OR_AFTER_2026_12_27"),
            ("bad-date", "REJECT_INVALID_DATE"),
        ):
            row = study.evaluate_ticket("date", sample_ticket(date_text=text))
            if expected is None:
                self.assertEqual(row["status"], "VALID", text)
            else:
                self.assertEqual(row["status"], "REJECTED", text)
                self.assertEqual(row["reason_code"], expected, text)

    def test_exact_prot_tag_for_yes_player_props(self):
        for side in ("YES *PROT", "NO"):
            ticket = sample_ticket()
            ticket["legs"][0]["side"] = side
            self.assertEqual(study.evaluate_ticket("side_ok", ticket)["status"], "VALID")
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
            ticket = sample_ticket()
            ticket["legs"][0]["side"] = side
            row = study.evaluate_ticket("side_bad", ticket)
            self.assertEqual(row["status"], "REJECTED", repr(side))
            self.assertEqual(row["reason_code"], "REJECT_INVALID_SIDE")

    def test_kalshi_requires_protected_picks_enabled(self):
        disabled = study.evaluate_ticket(
            "no_prot", sample_ticket(protected=False)
        )
        self.assertEqual(disabled["status"], "REJECTED")
        self.assertEqual(
            disabled["reason_code"], "REJECT_KALSHI_PROTECTED_PICKS_REQUIRED"
        )
        enabled = study.evaluate_ticket("prot", sample_ticket(protected=True))
        self.assertEqual(enabled["status"], "VALID")

    def test_dabble_must_be_exactly_16_legs(self):
        good = sample_ticket(prices=[0.6] * 16, product="DABBLE_SLIP")
        self.assertEqual(study.evaluate_ticket("d16", good)["status"], "VALID")
        short = sample_ticket(prices=[0.6] * 15, product="DABBLE_SLIP")
        row = study.evaluate_ticket("d15", short)
        self.assertEqual(row["status"], "REJECTED")
        self.assertEqual(row["reason_code"], "REJECT_DABBLE_LEG_COUNT")
        for count in (17, 20, 21):
            long_ticket = sample_ticket(prices=[0.6] * count, product="DABBLE_SLIP")
            row = study.evaluate_ticket("dlong", long_ticket)
            self.assertEqual(row["status"], "REJECTED")
            self.assertEqual(row["reason_code"], "REJECT_OVER_16_LEG_CAP")
            self.assertTrue(row["over_16_cap_rejected"])
            self.assertGreater(row["hypothetical_uncapped_gross_ind"], 0)


class CappedPlayerTests(unittest.TestCase):
    def test_capped_swaps_different_player_same_tier_never_tighter(self):
        ticket = sample_ticket(prices=[0.6])
        ladder, asked, alt = study.ladder_with_alt("NBA")
        ticket["legs"][0].update({"player": asked, "tier": "L4", "side": "YES *PROT"})
        ticket["ladder"] = ladder
        row = study.evaluate_ticket("swap", ticket)
        self.assertEqual(row["status"], "VALID")
        self.assertEqual(row["reason_code"], "OK_SAME_TIER_SWAP")
        self.assertEqual(row["requested_player"], asked)
        self.assertEqual(row["placed_player"], alt)
        self.assertNotEqual(row["placed_player"], row["requested_player"])
        self.assertAlmostEqual(row["gross_ind_multiplier"], 1 / 0.6, places=12)

    def test_capped_no_same_tier_alt_rejects_not_tighter(self):
        ticket = sample_ticket(prices=[0.6])
        ladder, asked = study.ladder_without_alt("NFL")
        ticket["legs"][0].update({"player": asked, "tier": "L4", "side": "YES *PROT"})
        ticket["ladder"] = ladder
        row = study.evaluate_ticket("noalt", ticket)
        self.assertEqual(row["status"], "REJECTED")
        self.assertEqual(row["reason_code"], "REJECT_NO_SAME_TIER_ALTERNATIVE")
        self.assertEqual(row["placed_player"], "")
        self.assertIsNone(row["gross_ind_multiplier"])

    def test_uncapped_player_kept(self):
        ticket = sample_ticket(prices=[0.6])
        ladder, asked, _ = study.ladder_with_alt("NHL")
        for entry in ladder:
            if entry["player"] == asked and entry["kind"] == "safer_ceiling":
                entry["exposure"] = 10
        ticket["legs"][0].update({"player": asked, "tier": "L4", "side": "YES *PROT"})
        ticket["ladder"] = ladder
        row = study.evaluate_ticket("keep", ticket)
        self.assertEqual(row["status"], "VALID")
        self.assertEqual(row["reason_code"], "OK")
        self.assertEqual(row["placed_player"], asked)


class RankingAndCapTests(unittest.TestCase):
    def test_study_shape_and_legal_dates(self):
        rows = study.run_study()
        self.assertEqual(len(rows), 153)
        self.assertEqual(len({r["case_id"] for r in rows}), 153)
        for sport in study.CORE:
            valid_ranking = [
                r
                for r in rows
                if r["sport"] == sport and r["in_ranking"] and r["status"] == "VALID"
            ]
            self.assertEqual(len(valid_ranking), 16, sport)
            self.assertEqual(
                sorted({r["leg_count"] for r in valid_ranking}),
                [2, 5, 8, 16],
            )
            self.assertTrue(
                all(r["synthetic_date"] <= "2026-12-26" for r in valid_ranking)
            )
            dabble = [r for r in valid_ranking if r["product"] == "DABBLE_SLIP"]
            self.assertEqual(len(dabble), 4)
            self.assertTrue(all(r["leg_count"] == 16 for r in dabble))
            kalshi = [r for r in valid_ranking if r["product"] == "KALSHI_COMBO"]
            self.assertEqual(len(kalshi), 12)
            self.assertTrue(all(r["protected_picks_enabled"] for r in kalshi))

    def test_all_correlation_adjusted_probs_below_one(self):
        for sport in study.CORE:
            for n in study.LEG_COUNTS:
                for profile in (
                    "calm_balanced",
                    "corr_loaded",
                    "skew_fee_light",
                    "balanced_fee_heavy",
                ):
                    prices, rho = study.profile_prices(sport, n, profile)
                    metrics = study.raw_metrics(prices, rho, 100.0)
                    self.assertGreater(metrics["correlation_prob"], 0)
                    self.assertLess(metrics["correlation_prob"], 1)
            for n in study.OVERCAP_COUNTS:
                prices, rho = study.profile_prices(sport, n, "calm_balanced")
                metrics = study.raw_metrics(prices, rho, 100.0)
                self.assertLess(metrics["correlation_prob"], 1)

    def test_reorder_pattern_all_six_sports(self):
        summary = study.summarize(study.run_study())
        self.assertTrue(summary["all_correlation_reorder"])
        self.assertTrue(summary["no_single_fee_reorders"])
        self.assertTrue(summary["all_legsum_reorder"])
        for sport in study.CORE:
            item = summary["by_sport"][sport]
            self.assertTrue(item["correlation_reorders"], sport)
            self.assertFalse(item["single_fee_reorders"], sport)
            self.assertTrue(item["legsum_reorders"], sport)
            self.assertGreater(item["correlation_inversions"], 0, sport)
            self.assertEqual(item["single_fee_inversions"], 0, sport)
            self.assertGreater(item["legsum_inversions"], 0, sport)

    def test_over_16_routes_counted_rejected_and_hypothetical_metrics(self):
        rows = study.run_study()
        over = [r for r in rows if r["reason_code"] == "REJECT_OVER_16_LEG_CAP"]
        self.assertEqual(len(over), 12)
        for sport in study.CORE:
            sport_over = [r for r in over if r["sport"] == sport]
            self.assertEqual(len(sport_over), 2)
            self.assertEqual(sorted(r["leg_count"] for r in sport_over), [17, 20])
            for row in sport_over:
                self.assertEqual(row["status"], "REJECTED")
                self.assertTrue(row["over_16_cap_rejected"])
                self.assertGreater(row["hypothetical_uncapped_gross_ind"], 0)
                self.assertGreater(row["hypothetical_uncapped_net_ind_single"], 0)
        summary = study.summarize(rows)
        self.assertEqual(summary["over_16_cap_rejected_total"], 12)

    def test_cap_changes_selected_ticket_all_sports_and_metrics(self):
        summary = study.summarize(study.run_study())
        self.assertTrue(summary["all_sports_cap_changes_gross_selection"])
        self.assertTrue(summary["all_sports_cap_changes_all_metric_selections"])
        for sport in study.CORE:
            item = summary["by_sport"][sport]
            self.assertEqual(
                item["selected_uncapped"]["gross_ind_multiplier"],
                f"overcap_{sport}_n20_calm_balanced",
            )
            self.assertEqual(
                item["selected_capped"]["gross_ind_multiplier"],
                f"rank_{sport}_n16_corr_loaded",
            )
            self.assertEqual(
                item["selected_capped"]["gross_corr_multiplier"],
                f"rank_{sport}_n16_balanced_fee_heavy",
            )
            self.assertTrue(item["cap_changes_selected_all_metrics"], sport)

    def test_specific_nba_rank_reversals(self):
        rows = {r["case_id"]: r for r in study.run_study()}
        base = rows["rank_NBA_n2_calm_balanced"]
        corr = rows["rank_NBA_n2_corr_loaded"]
        self.assertGreater(corr["gross_ind_multiplier"], base["gross_ind_multiplier"])
        self.assertLess(corr["gross_corr_multiplier"], base["gross_corr_multiplier"])
        self.assertLess(corr["rank_gross_ind"], base["rank_gross_ind"])
        self.assertGreater(corr["rank_gross_corr"], base["rank_gross_corr"])

        balanced = rows["rank_NBA_n2_balanced_fee_heavy"]
        skew = rows["rank_NBA_n2_skew_fee_light"]
        self.assertGreater(
            balanced["gross_ind_multiplier"], skew["gross_ind_multiplier"]
        )
        self.assertLess(balanced["net_ind_legsum"], skew["net_ind_legsum"])
        self.assertLess(
            balanced["rank_gross_ind"], skew["rank_gross_ind"]
        )
        self.assertGreater(
            balanced["rank_net_ind_legsum"], skew["rank_net_ind_legsum"]
        )
        self.assertEqual(balanced["rank_gross_ind"], balanced["rank_net_ind_single"])

    def test_ranks_complete_and_metrics_finite(self):
        rows = study.run_study()
        valid_ranking = [r for r in rows if r["in_ranking"] and r["status"] == "VALID"]
        for row in valid_ranking:
            for rank_field in (
                "rank_gross_ind",
                "rank_gross_corr",
                "rank_net_ind_single",
                "rank_net_ind_legsum",
            ):
                self.assertIsInstance(row[rank_field], int)
                self.assertGreaterEqual(row[rank_field], 1)
                self.assertLessEqual(row[rank_field], 16)
            for metric in (
                "independence_prob",
                "correlation_factor",
                "correlation_prob",
                "gross_ind_multiplier",
                "gross_corr_multiplier",
                "fee_single_ind_per_contract",
                "fee_single_corr_per_contract",
                "fee_leg_sum_per_contract",
                "net_ind_single",
                "net_ind_legsum",
            ):
                self.assertTrue(math.isfinite(row[metric]), (row["case_id"], metric))


class GuardAndCsvTests(unittest.TestCase):
    def test_guard_rows_have_expected_statuses(self):
        by_id = {r["case_id"]: r for r in study.run_study()}
        for sport in study.CORE:
            for case_id, code in (
                (f"guard_bad_side_{sport}", "REJECT_INVALID_SIDE"),
                (
                    f"guard_kalshi_protected_disabled_{sport}",
                    "REJECT_KALSHI_PROTECTED_PICKS_REQUIRED",
                ),
                (f"guard_dabble_15_{sport}", "REJECT_DABBLE_LEG_COUNT"),
                (f"guard_capped_no_alt_{sport}", "REJECT_NO_SAME_TIER_ALTERNATIVE"),
            ):
                row = by_id[case_id]
                self.assertEqual(row["status"], "REJECTED", case_id)
                self.assertEqual(row["reason_code"], code, case_id)
                self.assertIsNone(row["gross_ind_multiplier"], case_id)
            self.assertTrue(
                by_id[f"guard_bad_stake_{sport}"]["reason_code"].endswith("_STAKE")
            )
            self.assertTrue(
                by_id[f"guard_bad_price_{sport}"]["reason_code"].endswith("_PRICE")
            )
            swap = by_id[f"guard_capped_swap_{sport}"]
            self.assertEqual(swap["status"], "VALID")
            self.assertEqual(swap["reason_code"], "OK_SAME_TIER_SWAP")
            self.assertNotEqual(swap["placed_player"], swap["requested_player"])
        for sport in ("soccer", "tennis", "UFC"):
            row = by_id[f"guard_non_core_{sport}"]
            self.assertEqual(row["status"], "REJECTED")
            self.assertEqual(row["reason_code"], "REJECT_UNSUPPORTED_SPORT")

    def test_all_rows_synthetic_never_live(self):
        for row in study.run_study():
            self.assertIs(row["synthetic"], True)
            self.assertIs(row["live_placement"], False)
            self.assertIn(row["status"], ("VALID", "REJECTED"))

    def test_study_deterministic(self):
        self.assertEqual(study.run_study(), study.run_study())

    def test_ticket_cases_csv_matches_generated_rows(self):
        path = Path(__file__).resolve().with_name("ticket_cases.csv")
        self.assertTrue(path.exists(), "ticket_cases.csv should be generated by combo_multiplier_leg_cap.py")
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            self.assertEqual(reader.fieldnames, study.CSV_COLUMNS)
            rows = list(reader)
        expected = study.run_study()
        self.assertEqual(len(rows), len(expected))
        self.assertEqual([r["case_id"] for r in rows], [r["case_id"] for r in expected])
        for csv_row, generated in zip(rows, expected):
            self.assertEqual(csv_row["sport"], generated["sport"])
            self.assertEqual(csv_row["status"], generated["status"])
            self.assertEqual(csv_row["reason_code"], generated["reason_code"])
            self.assertEqual(csv_row["live_placement"], str(generated["live_placement"]))
            self.assertEqual(csv_row["synthetic"], str(generated["synthetic"]))
            self.assertEqual(
                csv_row["over_16_cap_rejected"],
                str(generated["over_16_cap_rejected"]),
            )
            for rank_field in (
                "rank_gross_ind",
                "rank_gross_corr",
                "rank_net_ind_single",
                "rank_net_ind_legsum",
            ):
                expected_rank = generated[rank_field]
                self.assertEqual(
                    csv_row[rank_field],
                    "" if expected_rank is None else str(expected_rank),
                )


if __name__ == "__main__":
    unittest.main()
