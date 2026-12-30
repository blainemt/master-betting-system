#!/usr/bin/env python3
"""Deterministic synthetic tests for outputs/lane59/audit_lane56.py."""

import csv
import math
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

import audit_lane56 as audit  # noqa: E402


def sample_ticket(
    sport="NBA",
    prices=(0.5, 0.5),
    stake=100.0,
    rho=0.0,
    product="KALSHI_COMBO",
    date_text="2026-10-29",
):
    return {
        "sport": sport,
        "product": product,
        "synthetic_date": date_text,
        "stake": stake,
        "rho": rho,
        "legs": audit.legs_for(sport, list(prices)),
    }


class FeeMathTests(unittest.TestCase):
    def test_taker_fee_dollars_not_scaled_by_100(self):
        self.assertAlmostEqual(audit.fee_dollars(0.50), 0.0175, places=12)
        self.assertAlmostEqual(audit.fee_dollars(0.60), 0.0168, places=12)
        self.assertAlmostEqual(audit.fee_dollars(0.25), 0.013125, places=12)
        self.assertAlmostEqual(audit.fee_dollars(1.0), 0.0, places=12)
        self.assertNotAlmostEqual(audit.fee_dollars(0.50), 1.75, places=6)
        self.assertNotAlmostEqual(audit.fee_dollars(0.50), 0.000175, places=9)

    def test_independence_multiplier_exact(self):
        result = audit.audit_ticket("m2", sample_ticket(prices=(0.5, 0.5)))
        self.assertAlmostEqual(result["independence_prob"], 0.25, places=12)
        self.assertAlmostEqual(result["gross_ind_multiplier"], 4.0, places=12)
        result3 = audit.audit_ticket(
            "m3", sample_ticket(prices=(0.5, 0.4, 0.8), rho=0.0)
        )
        self.assertAlmostEqual(result3["independence_prob"], 0.16, places=12)
        self.assertAlmostEqual(result3["gross_ind_multiplier"], 6.25, places=12)

    def test_correlation_factor_and_adjusted_multiplier(self):
        result = audit.audit_ticket(
            "corr", sample_ticket(prices=(0.5, 0.5), rho=0.12)
        )
        self.assertAlmostEqual(result["correlation_factor"], 1.12, places=12)
        self.assertAlmostEqual(result["correlation_prob"], 0.28, places=12)
        self.assertLess(result["correlation_prob"], 1.0)
        self.assertAlmostEqual(result["gross_corr_multiplier"], 1 / 0.28, places=12)
        self.assertLess(result["gross_corr_multiplier"], result["gross_ind_multiplier"])

    def test_single_combo_fee_exact(self):
        result = audit.audit_ticket("single", sample_ticket(prices=(0.5, 0.5)))
        fee = 0.07 * 0.25 * 0.75
        self.assertAlmostEqual(result["fee_single_ind_per_contract"], fee, places=12)
        self.assertAlmostEqual(
            result["net_ind_single"], 4.0 * (1.0 - fee), places=12
        )
        self.assertAlmostEqual(
            result["net_ind_single"], 4.0 - 0.07 + 0.07 / 4.0, places=12
        )
        self.assertAlmostEqual(
            result["fee_total_single_ind_for_stake"],
            100.0 * 4.0 * fee,
            places=10,
        )

    def test_summed_per_leg_fees_exact(self):
        result = audit.audit_ticket("legsum", sample_ticket(prices=(0.5, 0.5)))
        fee_sum = 2 * 0.07 * 0.5 * 0.5
        self.assertAlmostEqual(result["fee_leg_sum_per_contract"], fee_sum, places=12)
        self.assertAlmostEqual(
            result["net_ind_legsum"], 4.0 * (1.0 - fee_sum), places=12
        )
        self.assertAlmostEqual(
            result["fee_total_legsum_ind_for_stake"],
            100.0 * 4.0 * fee_sum,
            places=10,
        )

    def test_corr_single_fee_uses_adjusted_combo_price(self):
        result = audit.audit_ticket(
            "corr_fee", sample_ticket(prices=(0.5, 0.5), rho=0.12)
        )
        fee = 0.07 * 0.28 * 0.72
        self.assertAlmostEqual(result["fee_single_corr_per_contract"], fee, places=12)
        self.assertAlmostEqual(
            result["net_corr_single"],
            (1 / 0.28) * (1.0 - fee),
            places=12,
        )


class ValidationTests(unittest.TestCase):
    def test_stake_validation_all_invalid_types(self):
        for value in (1, 0.01, 100):
            ok, code = audit.check_stake(value)
            self.assertTrue(ok)
            self.assertEqual(code, "STAKE_OK")
        for value, code in (
            (float("nan"), "REJECT_NAN_STAKE"),
            (float("inf"), "REJECT_INF_STAKE"),
            (float("-inf"), "REJECT_INF_STAKE"),
            (0, "REJECT_NONPOSITIVE_STAKE"),
            (-1.5, "REJECT_NONPOSITIVE_STAKE"),
            (True, "REJECT_BOOL_STAKE"),
            (False, "REJECT_BOOL_STAKE"),
            ("25", "REJECT_NON_NUMERIC_STAKE"),
            ("$25", "REJECT_NON_NUMERIC_STAKE"),
            (None, "REJECT_NON_NUMERIC_STAKE"),
        ):
            ok, actual = audit.check_stake(value)
            self.assertFalse(ok, value)
            self.assertEqual(actual, code, value)

    def test_price_validation_all_invalid_types(self):
        for value in (0.01, 0.5, 1):
            ok, code = audit.check_price(value)
            self.assertTrue(ok, value)
            self.assertEqual(code, "PRICE_OK")
        for value, code in (
            (float("nan"), "REJECT_NAN_PRICE"),
            (float("inf"), "REJECT_INF_PRICE"),
            (float("-inf"), "REJECT_INF_PRICE"),
            (0, "REJECT_NONPOSITIVE_PRICE"),
            (-0.2, "REJECT_NONPOSITIVE_PRICE"),
            (True, "REJECT_BOOL_PRICE"),
            (False, "REJECT_BOOL_PRICE"),
            ("0.60", "REJECT_NON_NUMERIC_PRICE"),
            (None, "REJECT_NON_NUMERIC_PRICE"),
            (1.01, "REJECT_PRICE_ABOVE_ONE"),
        ):
            ok, actual = audit.check_price(value)
            self.assertFalse(ok, value)
            self.assertEqual(actual, code, value)

    def test_invalid_stake_and_price_rejected_before_math(self):
        t = sample_ticket()
        t["stake"] = float("nan")
        t["legs"][0]["side"] = "yes *prot"
        result = audit.audit_ticket("bad_stake", t)
        self.assertEqual(result["status"], "REJECTED")
        self.assertEqual(result["reason_code"], "REJECT_NAN_STAKE")
        self.assertIsNone(result["gross_ind_multiplier"])
        self.assertIsNone(result["net_ind_legsum"])

        t = sample_ticket()
        t["legs"][1]["price"] = float("inf")
        t["legs"][0]["side"] = "yes *prot"
        result = audit.audit_ticket("bad_price", t)
        self.assertEqual(result["status"], "REJECTED")
        self.assertEqual(result["reason_code"], "REJECT_INF_PRICE")
        self.assertIsNone(result["gross_ind_multiplier"])
        self.assertIsNone(result["correlation_prob"])

    def test_exact_prot_side_rule(self):
        for side in ("YES *PROT", "NO"):
            t = sample_ticket()
            t["legs"][0]["side"] = side
            self.assertEqual(audit.audit_ticket("side_ok", t)["status"], "VALID")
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
            t = sample_ticket()
            t["legs"][0]["side"] = side
            result = audit.audit_ticket("side_bad", t)
            self.assertEqual(result["status"], "REJECTED", repr(side))
            self.assertEqual(result["reason_code"], "REJECT_INVALID_SIDE")

    def test_dabble_must_be_exactly_16_legs(self):
        good = sample_ticket(prices=[0.6] * 16, product="DABBLE_SLIP")
        self.assertEqual(audit.audit_ticket("d16", good)["status"], "VALID")
        for count in (15, 17):
            bad = sample_ticket(prices=[0.6] * count, product="DABBLE_SLIP")
            result = audit.audit_ticket("dbad", bad)
            self.assertEqual(result["status"], "REJECTED")
            self.assertEqual(result["reason_code"], "REJECT_DABBLE_LEG_COUNT")
            self.assertIsNone(result["gross_ind_multiplier"])

    def test_core_six_only_and_dates(self):
        for sport in ("soccer", "tennis", "UFC", "nba"):
            result = audit.audit_ticket("noncore", sample_ticket(sport=sport))
            self.assertEqual(result["status"], "REJECTED", sport)
            self.assertEqual(result["reason_code"], "REJECT_UNSUPPORTED_SPORT")
        for date_text, expected in (
            ("2026-12-26", None),
            ("2026-12-27", "REJECT_DATE_AFTER_CAP"),
            ("2026-12-28", "REJECT_HOLDOUT_DATE"),
            ("2027-02-25", "REJECT_HOLDOUT_DATE"),
            ("2027-02-26", "REJECT_DATE_AFTER_CAP"),
            ("bad-date", "REJECT_INVALID_DATE"),
        ):
            result = audit.audit_ticket("date", sample_ticket(date_text=date_text))
            if expected is None:
                self.assertEqual(result["status"], "VALID", date_text)
            else:
                self.assertEqual(result["status"], "REJECTED", date_text)
                self.assertEqual(result["reason_code"], expected, date_text)


class CappedPlayerTests(unittest.TestCase):
    def test_capped_safer_ceiling_swaps_same_tier_different_player(self):
        t = sample_ticket(prices=[0.6])
        ladder, asked, alt = audit.ladder_with_alt("NBA")
        t["legs"][0].update({"player": asked, "tier": "T3", "side": "YES *PROT"})
        t["ladder"] = ladder
        result = audit.audit_ticket("swap", t)
        self.assertEqual(result["status"], "VALID")
        self.assertEqual(result["reason_code"], "OK_SAME_TIER_SWAP")
        self.assertEqual(result["requested_player"], asked)
        self.assertEqual(result["placed_player"], alt)
        self.assertNotEqual(result["placed_player"], result["requested_player"])
        self.assertAlmostEqual(result["gross_ind_multiplier"], 1 / 0.6, places=12)

    def test_capped_with_no_same_tier_alternative_rejects_never_tighter(self):
        t = sample_ticket(prices=[0.6])
        ladder, asked = audit.ladder_without_alt("NFL")
        t["legs"][0].update({"player": asked, "tier": "T3", "side": "YES *PROT"})
        t["ladder"] = ladder
        result = audit.audit_ticket("noalt", t)
        self.assertEqual(result["status"], "REJECTED")
        self.assertEqual(result["reason_code"], "REJECT_NO_SAME_TIER_ALT")
        self.assertEqual(result["placed_player"], "")
        self.assertIsNone(result["gross_ind_multiplier"])

    def test_uncapped_safer_ceiling_player_kept(self):
        t = sample_ticket(prices=[0.6])
        ladder, asked, _ = audit.ladder_with_alt("NHL")
        for row in ladder:
            if row["player"] == asked and row["kind"] == "safer_ceiling":
                row["used"] = 5
        t["legs"][0].update({"player": asked, "tier": "T3", "side": "YES *PROT"})
        t["ladder"] = ladder
        result = audit.audit_ticket("keep", t)
        self.assertEqual(result["status"], "VALID")
        self.assertEqual(result["reason_code"], "OK")
        self.assertEqual(result["placed_player"], asked)


class RankingAuditTests(unittest.TestCase):
    def test_ranking_grid_shape_and_synthetic_dates(self):
        rows = audit.run_audit()
        self.assertEqual(len(rows), 141)
        self.assertEqual(len({r["case_id"] for r in rows}), 141)
        for sport in audit.CORE:
            ranking = [
                r for r in rows if r["sport"] == sport and r["in_ranking"]
            ]
            self.assertEqual(len(ranking), 16, sport)
            self.assertEqual(
                sorted({r["leg_count"] for r in ranking}),
                sorted(audit.LEG_COUNTS),
            )
            self.assertTrue(all(r["status"] == "VALID" for r in ranking))
            self.assertTrue(all(r["synthetic_date"] <= "2026-12-26" for r in ranking))
            for r in ranking:
                self.assertGreater(r["correlation_prob"], 0)
                self.assertLess(r["correlation_prob"], 1)
                self.assertGreater(r["gross_ind_multiplier"], 0)
                self.assertGreater(r["gross_corr_multiplier"], 0)

    def test_correlation_adjustment_reorders_all_six_sports(self):
        summary = audit.summarize(audit.run_audit())
        self.assertTrue(summary["all_corr_reorder"])
        for sport in audit.CORE:
            item = summary["by_sport"][sport]
            self.assertTrue(item["corr_reorders"], sport)
            self.assertGreater(item["corr_inversions"], 0, sport)

    def test_single_combo_fee_reorders_no_sport(self):
        summary = audit.summarize(audit.run_audit())
        self.assertFalse(summary["any_single_fee_reorder"])
        for sport in audit.CORE:
            item = summary["by_sport"][sport]
            self.assertFalse(item["single_fee_reorders_ind"], sport)
            self.assertFalse(item["single_fee_reorders_corr"], sport)
            self.assertEqual(item["single_fee_inversions"], 0, sport)

    def test_summed_per_leg_fees_reorder_all_six_sports(self):
        summary = audit.summarize(audit.run_audit())
        self.assertTrue(summary["all_legsum_reorder"])
        for sport in audit.CORE:
            item = summary["by_sport"][sport]
            self.assertTrue(item["legsum_reorders_ind"], sport)
            self.assertTrue(item["legsum_reorders_corr"], sport)
            self.assertGreater(item["legsum_inversions"], 0, sport)

    def test_specific_nba_two_leg_rank_flips(self):
        rows = {r["case_id"]: r for r in audit.run_audit()}
        base = rows["rank_NBA_n2_anchor_balanced"]
        corr = rows["rank_NBA_n2_corr_loaded"]
        self.assertLess(corr["rank_gross_ind"], base["rank_gross_ind"])
        self.assertGreater(corr["rank_gross_corr"], base["rank_gross_corr"])

        bal = rows["rank_NBA_n2_balanced_fee_loaded"]
        skew = rows["rank_NBA_n2_skew_low_fee"]
        self.assertLess(bal["rank_gross_ind"], skew["rank_gross_ind"])
        self.assertGreater(bal["rank_net_ind_legsum"], skew["rank_net_ind_legsum"])
        self.assertEqual(bal["rank_gross_ind"], bal["rank_net_ind_single"])

    def test_ranking_metrics_finite_and_ranks_complete(self):
        rows = audit.run_audit()
        ranking = [r for r in rows if r["in_ranking"]]
        for r in ranking:
            for variant in audit.RANK_KEYS:
                rank = r[f"rank_{variant}"]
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
                self.assertTrue(math.isfinite(r[key]), (r["case_id"], key))


class GuardAndCsvTests(unittest.TestCase):
    def test_guard_cases_expected_statuses(self):
        by_id = {r["case_id"]: r for r in audit.run_audit()}
        for sport in audit.CORE:
            self.assertEqual(by_id[f"guard_dabble16_{sport}"]["status"], "VALID")
            bad_suffix = "15" if sport in ("NBA", "NFL", "NHL") else "17"
            for case_id, expected in (
                (f"guard_dabble{bad_suffix}_{sport}", "REJECT_DABBLE_LEG_COUNT"),
                (f"guard_bad_side_{sport}", "REJECT_INVALID_SIDE"),
                (f"guard_capped_no_alt_{sport}", "REJECT_NO_SAME_TIER_ALT"),
            ):
                row = by_id[case_id]
                self.assertEqual(row["status"], "REJECTED", case_id)
                self.assertEqual(row["reason_code"], expected, case_id)
                self.assertIsNone(row["gross_ind_multiplier"], case_id)
            stake_row = by_id[f"guard_bad_stake_{sport}"]
            self.assertEqual(stake_row["status"], "REJECTED")
            self.assertTrue(stake_row["reason_code"].endswith("_STAKE"))
            price_row = by_id[f"guard_bad_price_{sport}"]
            self.assertEqual(price_row["status"], "REJECTED")
            self.assertTrue(price_row["reason_code"].endswith("_PRICE"))
            swap_row = by_id[f"guard_capped_swap_{sport}"]
            self.assertEqual(swap_row["status"], "VALID")
            self.assertEqual(swap_row["reason_code"], "OK_SAME_TIER_SWAP")
            self.assertNotEqual(
                swap_row["placed_player"], swap_row["requested_player"]
            )
        for non_core in ("soccer", "tennis", "UFC"):
            row = by_id[f"guard_non_core_{non_core}"]
            self.assertEqual(row["status"], "REJECTED")
            self.assertEqual(row["reason_code"], "REJECT_UNSUPPORTED_SPORT")

    def test_all_rows_synthetic_and_never_live(self):
        for row in audit.run_audit():
            self.assertIs(row["synthetic"], True)
            self.assertIs(row["live_placement"], False)
            self.assertIn(row["status"], ("VALID", "REJECTED"))

    def test_audit_is_deterministic(self):
        self.assertEqual(audit.run_audit(), audit.run_audit())

    def test_ticket_cases_csv_matches_generated_rows(self):
        path = Path(__file__).resolve().with_name("ticket_cases.csv")
        self.assertTrue(path.exists(), "ticket_cases.csv should be generated by audit_lane56.py")
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            self.assertEqual(reader.fieldnames, audit.CSV_FIELDS)
            rows = list(reader)
        expected = audit.run_audit()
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
