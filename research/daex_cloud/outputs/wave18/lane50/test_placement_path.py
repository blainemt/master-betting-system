#!/usr/bin/env python3
"""Deterministic synthetic tests for outputs/lane50/placement_path.py."""

import csv
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

import placement_path as pp  # noqa: E402


class StakeGuardTests(unittest.TestCase):
    def test_stake_accepts_positive_dollar_numbers(self):
        for stake in (10, 0.01, 25.5, 1000):
            ok, code, _ = pp.validate_stake(stake)
            self.assertTrue(ok, stake)
            self.assertEqual(code, "STAKE_OK")

    def test_stake_rejects_nan_and_inf(self):
        for stake, code in (
            (float("nan"), "REJECT_NAN_STAKE"),
            (float("inf"), "REJECT_INF_STAKE"),
            (float("-inf"), "REJECT_INF_STAKE"),
        ):
            ok, actual, _ = pp.validate_stake(stake)
            self.assertFalse(ok)
            self.assertEqual(actual, code)

    def test_stake_rejects_zero_and_negative(self):
        for stake in (0, 0.0, -1, -0.01):
            ok, code, _ = pp.validate_stake(stake)
            self.assertFalse(ok, stake)
            self.assertEqual(code, "REJECT_NONPOSITIVE_STAKE")

    def test_stake_rejects_bool(self):
        for stake in (True, False):
            ok, code, _ = pp.validate_stake(stake)
            self.assertFalse(ok)
            self.assertEqual(code, "REJECT_BOOL_STAKE")

    def test_stake_rejects_nonnumeric_dollar_strings_and_other_types(self):
        for stake in ("25", "25.0", "$25", "25 USD", None, [25], {"usd": 25}):
            ok, code, _ = pp.validate_stake(stake)
            self.assertFalse(ok, stake)
            self.assertEqual(code, "REJECT_NON_NUMERIC_STAKE")

    def test_stake_rejected_before_any_later_check(self):
        # Cross-leg: bad side on leg 0, NaN stake on leg 1 -> stake wins.
        candidate = pp.synthetic_candidate("NBA", "KALSHI_COMBO", 2)
        candidate["legs"][0]["side"] = "yes *prot"
        candidate["legs"][0]["fill"] = None
        candidate["legs"][1]["stake"] = float("nan")
        decision = pp.simulate_placement("priority_cross_leg", candidate)
        self.assertEqual(decision.paper_decision, "PAPER_REJECT")
        self.assertEqual(decision.reason_code, "REJECT_NAN_STAKE")

        # Bad stake on a 15-leg Dabble slip -> stake wins over leg count.
        candidate = pp.synthetic_candidate("NFL", "DABBLE_SLIP", 15)
        candidate["legs"][0]["stake"] = 0
        decision = pp.simulate_placement("priority_dabble", candidate)
        self.assertEqual(decision.reason_code, "REJECT_NONPOSITIVE_STAKE")

        # Bad stake on a 17-leg Kalshi route in Dabble-16 context.
        candidate = pp.synthetic_candidate("MLB", "KALSHI_COMBO", 17)
        candidate["dabble_slip_legs"] = 16
        candidate["legs"][0]["stake"] = True
        decision = pp.simulate_placement("priority_route", candidate)
        self.assertEqual(decision.reason_code, "REJECT_BOOL_STAKE")


class SideGuardTests(unittest.TestCase):
    def _one_leg(self, side):
        candidate = pp.synthetic_candidate("NBA", "KALSHI_COMBO", 1)
        candidate["legs"][0]["side"] = side
        return pp.simulate_placement("side_case", candidate)

    def test_exact_protected_yes_and_no_pass(self):
        for side in ("YES *PROT", "NO"):
            decision = self._one_leg(side)
            self.assertEqual(decision.paper_decision, "PAPER_PASS", side)

    def test_lowercase_missing_mixed_whitespace_side_rejected_invalid(self):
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
            decision = self._one_leg(side)
            self.assertEqual(decision.paper_decision, "PAPER_REJECT", repr(side))
            self.assertEqual(decision.reason_code, "REJECT_INVALID_SIDE", repr(side))


class FillFairGuardTests(unittest.TestCase):
    def _one_leg(self, **overrides):
        candidate = pp.synthetic_candidate("NHL", "KALSHI_COMBO", 1)
        candidate["legs"][0].update(overrides)
        return pp.simulate_placement("ff_case", candidate)

    def test_060_inclusive_passes(self):
        for fill, fair in ((0.60, 0.60), (0.60, 0.75), (0.75, 0.60), (1.0, 1)):
            decision = self._one_leg(fill=fill, fair=fair)
            self.assertEqual(decision.paper_decision, "PAPER_PASS", (fill, fair))

    def test_below_060_rejected(self):
        for fill, fair in ((0.599, 0.75), (0.75, 0.599), (0.599, 0.599), (0.0, 0.60)):
            decision = self._one_leg(fill=fill, fair=fair)
            self.assertEqual(decision.paper_decision, "PAPER_REJECT", (fill, fair))
            self.assertEqual(decision.reason_code, "REJECT_FILL_FAIR_BELOW_FLOOR")

    def test_missing_fill_or_fair_rejected(self):
        for overrides in ({"fill": None}, {"fair": None}):
            decision = self._one_leg(**overrides)
            self.assertEqual(decision.paper_decision, "PAPER_REJECT")
            self.assertEqual(decision.reason_code, "REJECT_MISSING_FILL_FAIR")


class ProductAndLegCountTests(unittest.TestCase):
    def test_dabble_requires_exactly_16_legs(self):
        for count in (15, 17):
            candidate = pp.synthetic_candidate("NBA", "DABBLE_SLIP", count)
            decision = pp.simulate_placement("dabble_bad", candidate)
            self.assertEqual(decision.paper_decision, "PAPER_REJECT")
            self.assertEqual(decision.reason_code, "REJECT_DABBLE_LEG_COUNT")
        good = pp.synthetic_candidate("NBA", "DABBLE_SLIP", 16)
        decision = pp.simulate_placement("dabble_good", good)
        self.assertEqual(decision.paper_decision, "PAPER_PASS")

    def test_kalshi_over_16_rejected_in_dabble16_context(self):
        candidate = pp.synthetic_candidate("MLB", "KALSHI_COMBO", 17)
        candidate["dabble_slip_legs"] = 16
        decision = pp.simulate_placement("route17", candidate)
        self.assertEqual(decision.paper_decision, "PAPER_REJECT")
        self.assertEqual(
            decision.reason_code, "REJECT_KALSHI_ROUTE_OVER_16_IN_DABBLE16"
        )
        at_limit = pp.synthetic_candidate("MLB", "KALSHI_COMBO", 16)
        at_limit["dabble_slip_legs"] = 16
        decision = pp.simulate_placement("route16", at_limit)
        self.assertEqual(decision.paper_decision, "PAPER_PASS")


class CappedPlayerTests(unittest.TestCase):
    def _swap_candidate(self, sport="NBA"):
        candidate = pp.synthetic_candidate(sport, "KALSHI_COMBO", 1)
        ladder, current, alt = pp._ladder_with_alternative(sport)
        candidate["legs"][0]["player"] = current
        candidate["legs"][0]["tier"] = "L2"
        candidate["ladder"] = ladder
        return candidate, current, alt

    def test_capped_player_swaps_same_tier_never_tighter_rung(self):
        candidate, current, alternative = self._swap_candidate("NBA")
        decision = pp.simulate_placement("capped_swap", candidate)
        self.assertEqual(decision.paper_decision, "PAPER_PASS")
        self.assertEqual(decision.reason_code, "PASS_SAME_TIER_PLAYER_SWAP")
        self.assertEqual(decision.requested_player, current)
        self.assertEqual(decision.placed_player, alternative)
        self.assertNotEqual(decision.placed_player, current)

    def test_capped_no_alternative_rejects_not_tighter_rung_or_tier(self):
        candidate = pp.synthetic_candidate("NFL", "KALSHI_COMBO", 1)
        ladder, current = pp._ladder_without_alternative("NFL")
        candidate["legs"][0]["player"] = current
        candidate["legs"][0]["tier"] = "L2"
        candidate["ladder"] = ladder
        decision = pp.simulate_placement("capped_no_alt", candidate)
        self.assertEqual(decision.paper_decision, "PAPER_REJECT")
        self.assertEqual(decision.reason_code, "REJECT_NO_SAME_TIER_ALTERNATIVE")
        self.assertEqual(decision.placed_player, "")
        self.assertEqual(decision.requested_player, current)

    def test_uncapped_player_is_kept(self):
        candidate, current, _ = self._swap_candidate("NHL")
        for entry in candidate["ladder"]:
            if entry["player"] == current and entry["is_safer_ceiling"]:
                entry["exposure_used"] = 50
        decision = pp.simulate_placement("uncapped_keep", candidate)
        self.assertEqual(decision.paper_decision, "PAPER_PASS")
        self.assertEqual(decision.reason_code, "PASS_OK")
        self.assertEqual(decision.placed_player, current)


class MetadataGuardTests(unittest.TestCase):
    def test_core_six_only_rejects_soccer_tennis_ufc(self):
        for sport in ("soccer", "tennis", "UFC", "nba"):
            candidate = {
                "sport": sport,
                "product": "KALSHI_COMBO",
                "synthetic_date": "2026-12-10",
                "legs": [
                    {
                        "player": "Synthetic",
                        "side": "YES *PROT",
                        "stake": 10.0,
                        "fill": 0.72,
                        "fair": 0.72,
                    }
                ],
            }
            decision = pp.simulate_placement("non_core", candidate)
            self.assertEqual(decision.paper_decision, "PAPER_REJECT", sport)
            self.assertEqual(decision.reason_code, "REJECT_UNSUPPORTED_SPORT")

    def test_dates_through_2026_12_26_only_and_holdout_rejected(self):
        for date_text, expected_code in (
            ("2026-12-26", None),
            ("2026-12-27", "REJECT_DATE_OUTSIDE_SYNTHETIC_RANGE"),
            ("2026-12-28", "REJECT_HOLDOUT_DATE"),
            ("2027-02-25", "REJECT_HOLDOUT_DATE"),
            ("2027-02-26", "REJECT_DATE_OUTSIDE_SYNTHETIC_RANGE"),
            ("not-a-date", "REJECT_INVALID_DATE"),
        ):
            candidate = pp.synthetic_candidate("NBA", "KALSHI_COMBO", 1)
            candidate["synthetic_date"] = date_text
            decision = pp.simulate_placement("date_case", candidate)
            if expected_code is None:
                self.assertEqual(decision.paper_decision, "PAPER_PASS", date_text)
            else:
                self.assertEqual(decision.paper_decision, "PAPER_REJECT", date_text)
                self.assertEqual(decision.reason_code, expected_code, date_text)


class SuiteTests(unittest.TestCase):
    def test_every_core_sport_has_valid_and_rejected_cases(self):
        rows = pp.run_suite()
        for sport in pp.CORE_SIX:
            sport_rows = [r for r in rows if r["sport"] == sport]
            self.assertTrue(any(r["paper_decision"] == "PAPER_PASS" for r in sport_rows))
            self.assertTrue(any(r["paper_decision"] == "PAPER_REJECT" for r in sport_rows))
            self.assertTrue(all(r["synthetic_date"] <= "2026-12-26" for r in sport_rows))
            self.assertTrue(all(r["matched"] for r in sport_rows))

    def test_expected_pass_reject_counts_by_sport(self):
        summary = pp.summarize(pp.run_suite())
        self.assertTrue(summary["all_matched"])
        for sport in pp.CORE_SIX:
            self.assertEqual(
                summary["by_sport"][sport],
                {"pass": 3, "reject": 6, "total": 9},
            )
        self.assertEqual(summary["totals"], {"pass": 18, "reject": 36, "total": 54})

    def test_all_decisions_are_paper_only_never_live(self):
        rows = pp.run_suite()
        for row in rows:
            self.assertIs(row["live_placement"], False)
            self.assertIn(row["paper_decision"], ("PAPER_PASS", "PAPER_REJECT"))
            self.assertTrue(row["reason_code"])
            self.assertNotIn("LIVE", row["paper_decision"])

    def test_all_capped_swap_rows_replace_with_different_same_tier_player(self):
        rows = pp.run_suite()
        swap_rows = [r for r in rows if r["case_id"].startswith("capped_swap_")]
        self.assertEqual(len(swap_rows), 6)
        for row in swap_rows:
            self.assertEqual(row["paper_decision"], "PAPER_PASS")
            self.assertEqual(row["reason_code"], "PASS_SAME_TIER_PLAYER_SWAP")
            self.assertTrue(row["placed_player"])
            self.assertNotEqual(row["placed_player"], row["requested_player"])

    def test_cases_are_deterministic(self):
        self.assertEqual(pp.run_suite(), pp.run_suite())

    def test_cases_csv_matches_generated_suite(self):
        path = Path(__file__).resolve().with_name("cases.csv")
        self.assertTrue(path.exists(), "cases.csv should be generated by placement_path.py")
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            self.assertEqual(reader.fieldnames, pp.CSV_FIELDS)
            rows = list(reader)
        expected = pp.run_suite()
        self.assertEqual(len(rows), len(expected))
        self.assertEqual([r["case_id"] for r in rows], [r["case_id"] for r in expected])
        for csv_row, generated in zip(rows, expected):
            self.assertEqual(csv_row["sport"], generated["sport"])
            self.assertEqual(csv_row["paper_decision"], generated["paper_decision"])
            self.assertEqual(csv_row["reason_code"], generated["reason_code"])
            self.assertEqual(csv_row["live_placement"], str(generated["live_placement"]))
            self.assertEqual(csv_row["matched"], str(generated["matched"]))


if __name__ == "__main__":
    unittest.main()
