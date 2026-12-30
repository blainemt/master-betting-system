#!/usr/bin/env python3
"""Deterministic synthetic tests for outputs/lane53/audit_lane50.py."""

import csv
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

import audit_lane50 as audit  # noqa: E402


class StakeGuardTests(unittest.TestCase):
    def test_positive_numeric_dollar_stakes_pass(self):
        for value in (1, 0.25, 12.5, 500):
            ok, code, _ = audit.stake_guard(value)
            self.assertTrue(ok, value)
            self.assertEqual(code, "STAKE_OK")

    def test_nan_and_infinite_stakes_rejected(self):
        for value, code in (
            (float("nan"), "REJECT_NAN_STAKE"),
            (float("inf"), "REJECT_INF_STAKE"),
            (float("-inf"), "REJECT_INF_STAKE"),
        ):
            ok, actual, _ = audit.stake_guard(value)
            self.assertFalse(ok)
            self.assertEqual(actual, code)

    def test_zero_and_negative_stakes_rejected(self):
        for value in (0, 0.0, -0.01, -25):
            ok, code, _ = audit.stake_guard(value)
            self.assertFalse(ok, value)
            self.assertEqual(code, "REJECT_NONPOSITIVE_STAKE")

    def test_bool_stakes_rejected(self):
        for value in (True, False):
            ok, code, _ = audit.stake_guard(value)
            self.assertFalse(ok)
            self.assertEqual(code, "REJECT_BOOL_STAKE")

    def test_nonnumeric_stakes_rejected_including_numeric_string(self):
        for value in ("12.50", "25", "$25", "25 USD", None, [25], {"amount": 25}):
            ok, code, _ = audit.stake_guard(value)
            self.assertFalse(ok, value)
            self.assertEqual(code, "REJECT_NON_NUMERIC_STAKE")

    def test_stake_checked_before_any_later_guard(self):
        # Bad side on leg 0, NaN stake on leg 1 -> stake reason wins.
        ticket = audit.make_ticket("NBA", "KALSHI_COMBO", 2)
        ticket["legs"][0]["side"] = "yes *prot"
        ticket["legs"][0]["fill"] = None
        ticket["legs"][1]["stake"] = float("nan")
        decision = audit.audit_ticket("priority_cross_leg", ticket)
        self.assertEqual(decision.paper_decision, "PAPER_REJECT")
        self.assertEqual(decision.reason_code, "REJECT_NAN_STAKE")

        # Bad stake on a 15-leg Dabble slip -> stake wins over leg count.
        ticket = audit.make_ticket("NHL", "DABBLE_SLIP", 15)
        ticket["legs"][0]["stake"] = 0
        decision = audit.audit_ticket("priority_dabble", ticket)
        self.assertEqual(decision.reason_code, "REJECT_NONPOSITIVE_STAKE")

        # Bad stake on a 17-leg Kalshi route in Dabble-16 context.
        ticket = audit.make_ticket("MLB", "KALSHI_COMBO", 17)
        ticket["dabble_context_legs"] = 16
        ticket["legs"][0]["stake"] = False
        decision = audit.audit_ticket("priority_route", ticket)
        self.assertEqual(decision.reason_code, "REJECT_BOOL_STAKE")


class SideGuardTests(unittest.TestCase):
    def _run(self, side):
        ticket = audit.make_ticket("NBA", "KALSHI_COMBO", 1)
        ticket["legs"][0]["side"] = side
        return audit.audit_ticket("side_case", ticket)

    def test_exact_protected_yes_and_no_pass(self):
        for side in ("YES *PROT", "NO"):
            decision = self._run(side)
            self.assertEqual(decision.paper_decision, "PAPER_PASS", side)

    def test_all_invalid_side_forms_rejected_not_unprotected_yes(self):
        for side in (
            "yes *prot",
            None,
            "Yes *PROT",
            "YES *PROT ",
            " YES *PROT",
            "YES ",
            "YES",
            "YES *prot",
            "",
        ):
            decision = self._run(side)
            self.assertEqual(decision.paper_decision, "PAPER_REJECT", repr(side))
            self.assertEqual(decision.reason_code, "REJECT_INVALID_SIDE", repr(side))


class FillFairGuardTests(unittest.TestCase):
    def _run(self, **changes):
        ticket = audit.make_ticket("NFL", "KALSHI_COMBO", 1)
        ticket["legs"][0].update(changes)
        return audit.audit_ticket("ff_case", ticket)

    def test_060_inclusive_passes(self):
        for fill, fair in ((0.60, 0.60), (0.60, 0.70), (0.70, 0.60), (1, 1.0)):
            decision = self._run(fill=fill, fair=fair)
            self.assertEqual(decision.paper_decision, "PAPER_PASS", (fill, fair))

    def test_below_060_rejected(self):
        for fill, fair in ((0.599, 0.70), (0.70, 0.599), (0.599, 0.599), (0.0, 0.70)):
            decision = self._run(fill=fill, fair=fair)
            self.assertEqual(decision.paper_decision, "PAPER_REJECT", (fill, fair))
            self.assertEqual(decision.reason_code, "REJECT_FILL_FAIR_BELOW_FLOOR")

    def test_missing_fill_or_fair_rejected(self):
        for changes in ({"fill": None}, {"fair": None}):
            decision = self._run(**changes)
            self.assertEqual(decision.paper_decision, "PAPER_REJECT")
            self.assertEqual(decision.reason_code, "REJECT_MISSING_FILL_FAIR")


class DabbleAndRouteTests(unittest.TestCase):
    def test_dabble_requires_exactly_16_legs(self):
        good = audit.make_ticket("NBA", "DABBLE_SLIP", 16)
        self.assertEqual(audit.audit_ticket("good", good).paper_decision, "PAPER_PASS")
        for count in (15, 17):
            bad = audit.make_ticket("NBA", "DABBLE_SLIP", count)
            decision = audit.audit_ticket("bad_dabble", bad)
            self.assertEqual(decision.paper_decision, "PAPER_REJECT")
            self.assertEqual(decision.reason_code, "REJECT_DABBLE_LEG_COUNT")

    def test_kalshi_over_16_rejected_in_dabble16_context(self):
        ticket = audit.make_ticket("MLB", "KALSHI_COMBO", 17)
        ticket["dabble_context_legs"] = 16
        decision = audit.audit_ticket("route17", ticket)
        self.assertEqual(decision.paper_decision, "PAPER_REJECT")
        self.assertEqual(
            decision.reason_code, "REJECT_KALSHI_ROUTE_OVER_16_IN_DABBLE16"
        )
        at_limit = audit.make_ticket("MLB", "KALSHI_COMBO", 16)
        at_limit["dabble_context_legs"] = 16
        self.assertEqual(
            audit.audit_ticket("route16", at_limit).paper_decision, "PAPER_PASS"
        )


class CappedPlayerTests(unittest.TestCase):
    def test_capped_ceiling_swaps_to_different_same_tier_player(self):
        ticket = audit.make_ticket("NBA", "KALSHI_COMBO", 1)
        ladder, requested, alternative = audit.ladder_with_same_tier_alt("NBA")
        ticket["legs"][0]["player"] = requested
        ticket["legs"][0]["tier"] = "T2"
        ticket["ladder"] = ladder
        decision = audit.audit_ticket("capped_swap", ticket)
        self.assertEqual(decision.paper_decision, "PAPER_PASS")
        self.assertEqual(decision.reason_code, "PASS_SAME_TIER_SWAP")
        self.assertEqual(decision.requested_player, requested)
        self.assertEqual(decision.placed_player, alternative)
        self.assertNotEqual(decision.placed_player, decision.requested_player)

    def test_capped_without_alternative_rejects_never_tighter_rung_or_tier(self):
        ticket = audit.make_ticket("NFL", "KALSHI_COMBO", 1)
        ladder, requested = audit.ladder_no_same_tier_alt("NFL")
        ticket["legs"][0]["player"] = requested
        ticket["legs"][0]["tier"] = "T2"
        ticket["ladder"] = ladder
        decision = audit.audit_ticket("capped_no_alt", ticket)
        self.assertEqual(decision.paper_decision, "PAPER_REJECT")
        self.assertEqual(decision.reason_code, "REJECT_NO_SAME_TIER_ALT")
        self.assertEqual(decision.placed_player, "")
        self.assertEqual(decision.requested_player, requested)

    def test_uncapped_ceiling_player_is_kept(self):
        ticket = audit.make_ticket("NHL", "KALSHI_COMBO", 1)
        ladder, requested, _ = audit.ladder_with_same_tier_alt("NHL")
        for row in ladder:
            if row["player"] == requested and row["rung"] == "safer_ceiling":
                row["exposure"] = 25
        ticket["legs"][0]["player"] = requested
        ticket["legs"][0]["tier"] = "T2"
        ticket["ladder"] = ladder
        decision = audit.audit_ticket("uncapped", ticket)
        self.assertEqual(decision.paper_decision, "PAPER_PASS")
        self.assertEqual(decision.reason_code, "PASS_OK")
        self.assertEqual(decision.placed_player, requested)


class MetadataAndPaperOnlyTests(unittest.TestCase):
    def test_core_six_only_rejects_soccer_tennis_ufc(self):
        for sport in ("soccer", "tennis", "UFC", "nba"):
            ticket = audit.make_ticket("NBA", "KALSHI_COMBO", 1)
            ticket["sport"] = sport
            decision = audit.audit_ticket("sport_case", ticket)
            self.assertEqual(decision.paper_decision, "PAPER_REJECT", sport)
            self.assertEqual(decision.reason_code, "REJECT_UNSUPPORTED_SPORT")

    def test_dates_through_2026_12_26_only_and_holdout_rejected(self):
        for date_text, expected in (
            ("2026-12-26", None),
            ("2026-12-27", "REJECT_DATE_AFTER_CAP"),
            ("2026-12-28", "REJECT_HOLDOUT_DATE"),
            ("2027-02-25", "REJECT_HOLDOUT_DATE"),
            ("2027-02-26", "REJECT_DATE_AFTER_CAP"),
            ("bad-date", "REJECT_INVALID_DATE"),
        ):
            ticket = audit.make_ticket("NBA", "KALSHI_COMBO", 1)
            ticket["synthetic_date"] = date_text
            decision = audit.audit_ticket("date_case", ticket)
            if expected is None:
                self.assertEqual(decision.paper_decision, "PAPER_PASS", date_text)
            else:
                self.assertEqual(decision.paper_decision, "PAPER_REJECT", date_text)
                self.assertEqual(decision.reason_code, expected, date_text)

    def test_all_decisions_are_paper_only(self):
        rows = audit.execute_audit()
        for row in rows:
            self.assertIs(row["live_placement"], False)
            self.assertIn(row["paper_decision"], ("PAPER_PASS", "PAPER_REJECT"))
            self.assertNotIn("LIVE", row["paper_decision"])
            self.assertTrue(row["reason_code"])
        sample = audit.audit_ticket("paper_property", audit.make_ticket("NBA", "KALSHI_COMBO", 1))
        self.assertIs(sample.live_placement, False)
        self.assertIs(sample.synthetic, True)


class AuditSuiteTests(unittest.TestCase):
    def test_every_core_sport_has_valid_and_rejected_cases(self):
        rows = audit.execute_audit()
        for sport in audit.CORE_SPORTS:
            sport_rows = [r for r in rows if r["sport"] == sport]
            self.assertTrue(any(r["paper_decision"] == "PAPER_PASS" for r in sport_rows))
            self.assertTrue(any(r["paper_decision"] == "PAPER_REJECT" for r in sport_rows))
            self.assertTrue(all(r["synthetic_date"] <= "2026-12-26" for r in sport_rows))
            self.assertTrue(all(r["matched"] for r in sport_rows))

    def test_reported_counts_match_lane50_claim(self):
        summary = audit.audit_summary(audit.execute_audit())
        self.assertTrue(summary["all_matched"])
        self.assertTrue(summary["all_paper_only"])
        for sport in audit.CORE_SPORTS:
            self.assertEqual(
                summary["by_sport"][sport], {"pass": 3, "reject": 6, "total": 9}
            )
        self.assertEqual(summary["totals"], {"pass": 18, "reject": 36, "total": 54})

    def test_all_capped_swap_rows_replace_with_different_same_tier_player(self):
        rows = audit.execute_audit()
        swaps = [r for r in rows if r["case_id"].startswith("audit_capped_swap_")]
        self.assertEqual(len(swaps), 6)
        for row in swaps:
            self.assertEqual(row["paper_decision"], "PAPER_PASS")
            self.assertEqual(row["reason_code"], "PASS_SAME_TIER_SWAP")
            self.assertEqual(row["placed_player"], f"Audit {row['sport']} Alt")
            self.assertNotEqual(row["placed_player"], row["requested_player"])

    def test_audit_is_deterministic(self):
        self.assertEqual(audit.execute_audit(), audit.execute_audit())

    def test_audit_cases_csv_matches_generated_rows(self):
        path = Path(__file__).resolve().with_name("audit_cases.csv")
        self.assertTrue(path.exists(), "audit_cases.csv should be generated by audit_lane50.py")
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            self.assertEqual(reader.fieldnames, audit.AUDIT_CSV_COLUMNS)
            rows = list(reader)
        expected = audit.execute_audit()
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
