#!/usr/bin/env python3
"""Deterministic synthetic tests for outputs/lane66/audit_lane62.py."""

import csv
import math
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

import audit_lane62 as audit  # noqa: E402


def ticket(
    sport="NBA",
    prices=(0.5, 0.5),
    stake=100.0,
    rho=0.0,
    product="KALSHI_COMBO",
    date_text="2026-09-18",
    protected=True,
):
    return {
        "sport": sport,
        "product": product,
        "synthetic_date": date_text,
        "stake": stake,
        "rho": rho,
        "protected_picks_enabled": protected,
        "legs": audit.legs(sport, list(prices)),
    }


class MathTests(unittest.TestCase):
    def test_fee_is_dollars_not_multiplied_by_100(self):
        self.assertAlmostEqual(audit.taker_fee(0.50), 0.0175, places=12)
        self.assertAlmostEqual(audit.taker_fee(0.60), 0.0168, places=12)
        self.assertAlmostEqual(audit.taker_fee(0.25), 0.013125, places=12)
        self.assertNotAlmostEqual(audit.taker_fee(0.50), 1.75, places=6)
        self.assertNotAlmostEqual(audit.taker_fee(0.50), 0.000175, places=9)

    def test_independence_and_correlation_multipliers(self):
        row = audit.evaluate_ticket("m", ticket(prices=(0.5, 0.5)))
        self.assertAlmostEqual(row["independence_prob"], 0.25, places=12)
        self.assertAlmostEqual(row["gross_ind_multiplier"], 4.0, places=12)
        row = audit.evaluate_ticket(
            "c", ticket(prices=(0.5, 0.5), rho=0.10)
        )
        self.assertAlmostEqual(row["correlation_factor"], 1.10, places=12)
        self.assertAlmostEqual(row["correlation_prob"], 0.275, places=12)
        self.assertAlmostEqual(row["gross_corr_multiplier"], 1 / 0.275, places=12)

    def test_single_and_legsum_fee_math(self):
        row = audit.evaluate_ticket("f", ticket(prices=(0.5, 0.5)))
        fee = 0.07 * 0.25 * 0.75
        self.assertAlmostEqual(row["fee_single_per_contract"], fee, places=12)
        self.assertAlmostEqual(row["net_ind_single"], 4.0 * (1 - fee), places=12)
        self.assertAlmostEqual(row["net_ind_single"], 4.0 - 0.07 + 0.07 / 4.0, places=12)
        self.assertAlmostEqual(
            row["fee_total_single_for_stake"], 100.0 * 4.0 * fee, places=10
        )
        fee_sum = 2 * 0.07 * 0.5 * 0.5
        self.assertAlmostEqual(row["fee_leg_sum_per_contract"], fee_sum, places=12)
        self.assertAlmostEqual(row["net_ind_legsum"], 4.0 * (1 - fee_sum), places=12)


class GuardTests(unittest.TestCase):
    def test_stake_rejection_all_types(self):
        for good in (1, 0.01, 100):
            self.assertIsNone(audit.stake_error(good))
        for bad, code in (
            (float("nan"), "REJECT_NAN_STAKE"),
            (float("inf"), "REJECT_INF_STAKE"),
            (float("-inf"), "REJECT_INF_STAKE"),
            (0, "REJECT_NONPOSITIVE_STAKE"),
            (-2, "REJECT_NONPOSITIVE_STAKE"),
            (True, "REJECT_BOOL_STAKE"),
            (False, "REJECT_BOOL_STAKE"),
            ("25", "REJECT_NON_NUMERIC_STAKE"),
            (None, "REJECT_NON_NUMERIC_STAKE"),
        ):
            self.assertEqual(audit.stake_error(bad), code, bad)

    def test_price_rejection_all_types(self):
        for good in (0.01, 0.5, 1):
            self.assertIsNone(audit.price_error(good))
        for bad, code in (
            (float("nan"), "REJECT_NAN_PRICE"),
            (float("inf"), "REJECT_INF_PRICE"),
            (0, "REJECT_NONPOSITIVE_PRICE"),
            (-0.1, "REJECT_NONPOSITIVE_PRICE"),
            (True, "REJECT_BOOL_PRICE"),
            ("0.6", "REJECT_NON_NUMERIC_PRICE"),
            (None, "REJECT_NON_NUMERIC_PRICE"),
            (1.01, "REJECT_PRICE_ABOVE_ONE"),
        ):
            self.assertEqual(audit.price_error(bad), code, bad)

    def test_invalid_stake_or_price_rejected_before_math(self):
        t = ticket()
        t["stake"] = float("nan")
        t["legs"][0]["side"] = "yes *prot"
        row = audit.evaluate_ticket("bad_stake", t)
        self.assertEqual(row["reason_code"], "REJECT_NAN_STAKE")
        self.assertIsNone(row["gross_ind_multiplier"])
        self.assertIsNone(row["net_ind_legsum"])

        t = ticket()
        t["legs"][1]["price"] = float("inf")
        t["legs"][0]["side"] = "yes *prot"
        row = audit.evaluate_ticket("bad_price", t)
        self.assertEqual(row["reason_code"], "REJECT_INF_PRICE")
        self.assertIsNone(row["gross_ind_multiplier"])
        self.assertIsNone(row["correlation_prob"])

    def test_non_core_rejected_and_dates(self):
        for sport in ("soccer", "tennis", "UFC", "nba"):
            row = audit.evaluate_ticket("noncore", ticket(sport=sport))
            self.assertEqual(row["reason_code"], "REJECT_UNSUPPORTED_SPORT", sport)
        for text, expected in (
            ("2026-12-26", None),
            ("2026-12-27", "REJECT_DATE_ON_OR_AFTER_2026_12_27"),
            ("2026-12-28", "REJECT_DATE_ON_OR_AFTER_2026_12_27"),
            ("2027-02-25", "REJECT_DATE_ON_OR_AFTER_2026_12_27"),
            ("bad-date", "REJECT_INVALID_DATE"),
        ):
            row = audit.evaluate_ticket("date", ticket(date_text=text))
            if expected is None:
                self.assertEqual(row["status"], "VALID", text)
            else:
                self.assertEqual(row["reason_code"], expected, text)

    def test_exact_prot_and_no_side(self):
        for side in ("YES *PROT", "NO"):
            t = ticket()
            t["legs"][0]["side"] = side
            self.assertEqual(audit.evaluate_ticket("ok", t)["status"], "VALID")
        for side in (
            "yes *prot",
            None,
            "Yes *PROT",
            "YES *PROT ",
            "YES ",
            "YES",
            "YES *prot",
            "",
        ):
            t = ticket()
            t["legs"][0]["side"] = side
            row = audit.evaluate_ticket("bad", t)
            self.assertEqual(row["reason_code"], "REJECT_INVALID_SIDE", repr(side))

    def test_kalshi_requires_protected_picks(self):
        bad = audit.evaluate_ticket("no_prot", ticket(protected=False))
        self.assertEqual(bad["status"], "REJECTED")
        self.assertEqual(
            bad["reason_code"], "REJECT_KALSHI_PROTECTED_PICKS_REQUIRED"
        )
        good = audit.evaluate_ticket("prot", ticket(protected=True))
        self.assertEqual(good["status"], "VALID")

    def test_dabble_exactly_16_and_overcap(self):
        good = ticket(prices=[0.6] * 16, product="DABBLE_SLIP")
        self.assertEqual(audit.evaluate_ticket("d16", good)["status"], "VALID")
        short = ticket(prices=[0.6] * 15, product="DABBLE_SLIP")
        row = audit.evaluate_ticket("d15", short)
        self.assertEqual(row["reason_code"], "REJECT_DABBLE_LEG_COUNT")
        for count in (17, 20, 21):
            long_t = ticket(prices=[0.6] * count, product="DABBLE_SLIP")
            row = audit.evaluate_ticket("dlong", long_t)
            self.assertEqual(row["reason_code"], "REJECT_OVER_16_LEG_CAP")
            self.assertTrue(row["over_16_rejected"])
            self.assertGreater(row["hypothetical_uncapped_gross_ind"], 0)

    def test_capped_player_swap_same_tier_never_tighter(self):
        ladder, asked, alt = audit.ladder_alt("NBA")
        t = ticket(prices=[0.6])
        t["legs"][0].update({"player": asked, "tier": "T5", "side": "YES *PROT"})
        t["ladder"] = ladder
        row = audit.evaluate_ticket("swap", t)
        self.assertEqual(row["status"], "VALID")
        self.assertEqual(row["reason_code"], "OK_SAME_TIER_SWAP")
        self.assertEqual(row["requested_player"], asked)
        self.assertEqual(row["placed_player"], alt)
        self.assertNotEqual(row["placed_player"], row["requested_player"])

    def test_capped_no_alt_rejects_and_uncapped_kept(self):
        ladder, asked = audit.ladder_no_alt("NFL")
        t = ticket(prices=[0.6])
        t["legs"][0].update({"player": asked, "tier": "T5", "side": "YES *PROT"})
        t["ladder"] = ladder
        row = audit.evaluate_ticket("noalt", t)
        self.assertEqual(row["reason_code"], "REJECT_NO_SAME_TIER_ALT")
        self.assertEqual(row["placed_player"], "")

        ladder2, asked2, _ = audit.ladder_alt("NHL")
        ladder2[0]["exposure_used"] = 10
        t = ticket(prices=[0.6])
        t["legs"][0].update({"player": asked2, "tier": "T5", "side": "YES *PROT"})
        t["ladder"] = ladder2
        row = audit.evaluate_ticket("keep", t)
        self.assertEqual(row["status"], "VALID")
        self.assertEqual(row["placed_player"], asked2)


class RankingAndCapTests(unittest.TestCase):
    def test_study_shape_dates_and_products(self):
        rows = audit.run_audit()
        self.assertEqual(len(rows), 70)
        self.assertEqual(len({r["case_id"] for r in rows}), 70)
        for sport in audit.CORE:
            valid = [
                r for r in rows if r["sport"] == sport and r["in_ranking"] and r["status"] == "VALID"
            ]
            self.assertEqual(len(valid), 8)
            self.assertEqual(sorted({r["leg_count"] for r in valid}), [2, 16])
            self.assertTrue(all(r["synthetic_date"] <= "2026-12-26" for r in valid))
            dabble = [r for r in valid if r["product"] == "DABBLE_SLIP"]
            self.assertEqual(len(dabble), 4)
            self.assertTrue(all(r["leg_count"] == 16 for r in dabble))
            kalshi = [r for r in valid if r["product"] == "KALSHI_COMBO"]
            self.assertEqual(len(kalshi), 4)
            self.assertTrue(all(r["protected_picks_enabled"] for r in kalshi))

    def test_all_corr_probs_below_one(self):
        for sport in audit.CORE:
            for n in audit.LEG_COUNTS + audit.OVERCAP_COUNTS:
                for profile in (
                    "calm_anchor",
                    "corr_jump",
                    "fee_light_skew",
                    "fee_heavy_balanced",
                ):
                    if n in audit.OVERCAP_COUNTS and profile != "calm_anchor":
                        continue
                    prices, rho = audit.prices_for(sport, n, profile)
                    metrics = audit.math_metrics(prices, rho, 100.0)
                    self.assertGreater(metrics["correlation_prob"], 0)
                    self.assertLess(metrics["correlation_prob"], 1)

    def test_reorder_pattern_all_six_sports(self):
        s = audit.summarize(audit.run_audit())
        self.assertTrue(s["all_correlation_reorder"])
        self.assertTrue(s["no_single_fee_reorder"])
        self.assertTrue(s["all_legsum_reorder"])
        for sport in audit.CORE:
            item = s["by_sport"][sport]
            self.assertTrue(item["correlation_reorders"], sport)
            self.assertFalse(item["single_fee_reorders"], sport)
            self.assertTrue(item["legsum_reorders"], sport)
            self.assertGreater(item["correlation_inversions"], 0, sport)
            self.assertEqual(item["single_fee_inversions"], 0, sport)
            self.assertGreater(item["legsum_inversions"], 0, sport)

    def test_overcap_count_and_status(self):
        rows = audit.run_audit()
        over = [r for r in rows if r["reason_code"] == "REJECT_OVER_16_LEG_CAP"]
        self.assertEqual(len(over), 12)
        for sport in audit.CORE:
            sport_rows = [r for r in over if r["sport"] == sport]
            self.assertEqual(len(sport_rows), 2)
            self.assertEqual(sorted(r["leg_count"] for r in sport_rows), [17, 20])
            for r in sport_rows:
                self.assertEqual(r["status"], "REJECTED")
                self.assertTrue(r["over_16_rejected"])
                self.assertGreater(r["hypothetical_uncapped_gross_ind"], 0)
        self.assertEqual(
            audit.summarize(rows)["over_16_rejected_total"], 12
        )

    def test_cap_changes_selected_all_sports_all_metrics(self):
        s = audit.summarize(audit.run_audit())
        self.assertTrue(s["all_cap_changes_gross"])
        self.assertTrue(s["all_cap_changes_all_metrics"])
        for sport in audit.CORE:
            item = s["by_sport"][sport]
            self.assertEqual(
                item["selected_uncapped"]["gross_ind"],
                f"overcap_{sport}_n20_calm_anchor",
            )
            self.assertEqual(
                item["selected_capped"]["gross_ind"],
                f"rank_{sport}_n16_corr_jump",
            )
            self.assertEqual(
                item["selected_capped"]["gross_corr"],
                f"rank_{sport}_n16_fee_heavy_balanced",
            )
            self.assertTrue(item["cap_changes_selected_all_metrics"], sport)

    def test_specific_rank_reversals(self):
        by_id = {r["case_id"]: r for r in audit.run_audit()}
        base = by_id["rank_NBA_n2_calm_anchor"]
        corr = by_id["rank_NBA_n2_corr_jump"]
        self.assertGreater(corr["gross_ind_multiplier"], base["gross_ind_multiplier"])
        self.assertLess(corr["gross_corr_multiplier"], base["gross_corr_multiplier"])
        self.assertLess(corr["rank_gross_ind"], base["rank_gross_ind"])
        self.assertGreater(corr["rank_gross_corr"], base["rank_gross_corr"])

        balanced = by_id["rank_NBA_n2_fee_heavy_balanced"]
        skew = by_id["rank_NBA_n2_fee_light_skew"]
        self.assertGreater(
            balanced["gross_ind_multiplier"], skew["gross_ind_multiplier"]
        )
        self.assertLess(balanced["net_ind_legsum"], skew["net_ind_legsum"])
        self.assertEqual(balanced["rank_gross_ind"], balanced["rank_net_single"])
        self.assertGreater(balanced["rank_net_legsum"], skew["rank_net_legsum"])

    def test_ranks_complete_and_metrics_finite(self):
        rows = audit.run_audit()
        for row in rows:
            if not (row["in_ranking"] and row["status"] == "VALID"):
                continue
            for key in (
                "rank_gross_ind",
                "rank_gross_corr",
                "rank_net_single",
                "rank_net_legsum",
            ):
                self.assertIsInstance(row[key], int)
                self.assertGreaterEqual(row[key], 1)
                self.assertLessEqual(row[key], 8)
            for metric in (
                "independence_prob",
                "correlation_factor",
                "correlation_prob",
                "gross_ind_multiplier",
                "gross_corr_multiplier",
                "fee_single_per_contract",
                "fee_leg_sum_per_contract",
                "net_ind_single",
                "net_ind_legsum",
            ):
                self.assertTrue(math.isfinite(row[metric]))


class GuardCsvTests(unittest.TestCase):
    def test_guard_rows_expected_statuses(self):
        by_id = {r["case_id"]: r for r in audit.run_audit()}
        expected = {
            "guard_bad_stake_NBA": "REJECT_NAN_STAKE",
            "guard_bad_price_NFL": "REJECT_INF_PRICE",
            "guard_bad_side_NHL": "REJECT_INVALID_SIDE",
            "guard_kalshi_protected_disabled_NCAAB": "REJECT_KALSHI_PROTECTED_PICKS_REQUIRED",
            "guard_dabble_15_NCAAF": "REJECT_DABBLE_LEG_COUNT",
            "guard_capped_no_alt_NBA": "REJECT_NO_SAME_TIER_ALT",
            "guard_non_core_soccer": "REJECT_UNSUPPORTED_SPORT",
            "guard_non_core_tennis": "REJECT_UNSUPPORTED_SPORT",
            "guard_non_core_UFC": "REJECT_UNSUPPORTED_SPORT",
        }
        for case_id, code in expected.items():
            row = by_id[case_id]
            self.assertEqual(row["status"], "REJECTED", case_id)
            self.assertEqual(row["reason_code"], code, case_id)
            self.assertIsNone(row["gross_ind_multiplier"], case_id)
        swap = by_id["guard_capped_swap_MLB"]
        self.assertEqual(swap["status"], "VALID")
        self.assertEqual(swap["reason_code"], "OK_SAME_TIER_SWAP")
        self.assertNotEqual(swap["placed_player"], swap["requested_player"])

    def test_all_rows_synthetic_and_no_live(self):
        for row in audit.run_audit():
            self.assertIs(row["synthetic"], True)
            self.assertIs(row["live_placement"], False)
            self.assertIn(row["status"], ("VALID", "REJECTED"))

    def test_deterministic(self):
        self.assertEqual(audit.run_audit(), audit.run_audit())

    def test_csv_matches_generated(self):
        path = Path(__file__).resolve().with_name("ticket_cases.csv")
        self.assertTrue(path.exists(), "ticket_cases.csv should be generated by audit_lane62.py")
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
            for rank_field in (
                "rank_gross_ind",
                "rank_gross_corr",
                "rank_net_single",
                "rank_net_legsum",
            ):
                val = generated[rank_field]
                self.assertEqual(
                    csv_row[rank_field], "" if val is None else str(val)
                )


if __name__ == "__main__":
    unittest.main()
