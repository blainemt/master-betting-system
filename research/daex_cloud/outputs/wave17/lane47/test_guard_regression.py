#!/usr/bin/env python3
"""Deterministic synthetic unit tests for outputs/lane47/guard_regression.py."""

import json
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

import guard_regression as gr  # noqa: E402


class StakeTests(unittest.TestCase):
    def test_accepts_positive_numeric_dollar_stakes(self):
        for stake in (10, 0.01, 25.5, 1000):
            result = gr.validate_stake(stake)
            self.assertTrue(result.ok, stake)
            self.assertEqual(result.code, "STAKE_OK")

    def test_rejects_nan_and_infinite_stakes(self):
        for stake, code in (
            (float("nan"), "REJECT_NAN_STAKE"),
            (float("inf"), "REJECT_INF_STAKE"),
            (float("-inf"), "REJECT_INF_STAKE"),
        ):
            result = gr.validate_stake(stake)
            self.assertFalse(result.ok)
            self.assertEqual(result.code, code)

    def test_rejects_bool_stakes(self):
        for stake in (True, False):
            result = gr.validate_stake(stake)
            self.assertFalse(result.ok)
            self.assertEqual(result.code, "REJECT_BOOL_STAKE")

    def test_rejects_zero_and_negative_stakes(self):
        for stake in (0, 0.0, -1, -0.01):
            result = gr.validate_stake(stake)
            self.assertFalse(result.ok)
            self.assertEqual(result.code, "REJECT_NONPOSITIVE_STAKE")

    def test_rejects_non_numeric_including_numeric_string_and_currency(self):
        for stake in ("25", "25.0", "$25", "25 USD", None, [25], {"usd": 25}):
            result = gr.validate_stake(stake)
            self.assertFalse(result.ok, stake)
            self.assertEqual(result.code, "REJECT_NON_NUMERIC_STAKE")


class FillFairTests(unittest.TestCase):
    def test_060_inclusive_passes(self):
        for fill, fair in (
            (0.60, 0.60),
            (0.60, 0.75),
            (0.75, 0.60),
            (1, 1),
            (1.0, 0.60),
        ):
            result = gr.validate_fill_fair(fill, fair)
            self.assertTrue(result.ok, (fill, fair))
            self.assertEqual(result.code, "FILL_FAIR_OK")

    def test_0599_below_floor_rejected(self):
        for fill, fair in ((0.599, 0.75), (0.75, 0.599), (0.599, 0.599)):
            result = gr.validate_fill_fair(fill, fair)
            self.assertFalse(result.ok, (fill, fair))
            self.assertEqual(result.code, "REJECT_FILL_FAIR_BELOW_FLOOR")

    def test_missing_and_nonfinite_fill_fair_rejected(self):
        for fill, fair, code in (
            (None, 0.75, "REJECT_MISSING_FILL_FAIR"),
            (0.75, None, "REJECT_MISSING_FILL_FAIR"),
            (float("nan"), 0.75, "REJECT_NONFINITE_FILL_FAIR"),
            (0.75, float("inf"), "REJECT_NONFINITE_FILL_FAIR"),
            (True, 0.75, "REJECT_NON_NUMERIC_FILL_FAIR"),
            ("0.75", 0.75, "REJECT_NON_NUMERIC_FILL_FAIR"),
            (1.2, 0.75, "REJECT_FILL_FAIR_ABOVE_ONE"),
        ):
            result = gr.validate_fill_fair(fill, fair)
            self.assertFalse(result.ok, (fill, fair))
            self.assertEqual(result.code, code, (fill, fair))


class SideTests(unittest.TestCase):
    def test_exact_protected_yes_and_plain_no_pass(self):
        self.assertTrue(gr.validate_side("YES *PROT").ok)
        self.assertTrue(gr.validate_side("NO").ok)

    def test_lowercase_missing_mixed_whitespace_and_unprotected_invalid(self):
        invalid = (
            "yes *prot",
            "Yes *PROT",
            "YES *PROT ",
            " YES *PROT",
            "YES",
            "yes",
            "Yes",
            "YES ",
            None,
            "",
        )
        for side in invalid:
            result = gr.validate_side(side)
            self.assertFalse(result.ok, repr(side))
            self.assertEqual(result.code, "REJECT_INVALID_SIDE", repr(side))

    def test_yes_trailing_space_is_invalid_side(self):
        result = gr.validate_side("YES ")
        self.assertFalse(result.ok)
        self.assertEqual(result.code, "REJECT_INVALID_SIDE")

    def test_lowercase_prot_suffix_is_invalid_side(self):
        result = gr.validate_side("YES *prot")
        self.assertFalse(result.ok)
        self.assertEqual(result.code, "REJECT_INVALID_SIDE")


class SlipAndRouteTests(unittest.TestCase):
    def test_dabble_accepts_exactly_16_legs(self):
        for sport in gr.CORE_SIX:
            result = gr.validate_dabble_slip(gr.synthetic_dabble_slip(sport))
            self.assertTrue(result.ok, sport)
            self.assertEqual(result.code, "DABBLE_SLIP_OK")

    def test_dabble_rejects_15_and_17_legs(self):
        for leg_count in (15, 17, 0, 14, 18):
            legs = [gr.synthetic_leg("NBA", i) for i in range(leg_count)]
            result = gr.validate_dabble_slip(legs)
            self.assertFalse(result.ok, leg_count)
            self.assertEqual(result.code, "REJECT_DABBLE_LEG_COUNT")

    def test_kalshi_over_16_rejected_in_dabble_16_context(self):
        legs16 = [gr.synthetic_leg("MLB", i) for i in range(16)]
        legs17 = [gr.synthetic_leg("MLB", i) for i in range(17)]
        ok = gr.validate_kalshi_route(legs16, dabble_slip_legs=16)
        self.assertTrue(ok.ok)
        rejected = gr.validate_kalshi_route(legs17, dabble_slip_legs=16)
        self.assertFalse(rejected.ok)
        self.assertEqual(
            rejected.code, "REJECT_KALSHI_ROUTE_OVER_16_DABBLE_CONTEXT"
        )

    def test_six_valid_kalshi_combos_pass(self):
        for sport in gr.CORE_SIX:
            result = gr.validate_kalshi_route(gr.synthetic_kalshi_combo(sport))
            self.assertTrue(result.ok, sport)
            self.assertEqual(result.code, "KALSHI_ROUTE_OK")


class CappedPlayerTests(unittest.TestCase):
    def _ladder(self):
        return [
            {
                "tier": "L2",
                "player": "NBA Synth Capped",
                "is_safer_ceiling": True,
                "exposure_used": 500,
                "exposure_cap": 500,
            },
            {
                "tier": "L2",
                "player": "NBA Synth Capped",
                "is_safer_ceiling": False,  # uncapped tighter rung trap
                "exposure_used": 0,
                "exposure_cap": 500,
            },
            {
                "tier": "L2",
                "player": "NBA Synth Alternative",
                "is_safer_ceiling": True,
                "exposure_used": 120,
                "exposure_cap": 500,
            },
        ]

    def test_capped_player_swaps_same_tier_not_tighter_rung(self):
        decision = gr.resolve_capped_player(
            self._ladder(), "NBA Synth Capped", "L2"
        )
        self.assertEqual(decision["action"], "SWITCH_PLAYER")
        self.assertEqual(decision["player"], "NBA Synth Alternative")
        self.assertEqual(decision["tier"], "L2")
        self.assertEqual(decision["rung"], "safer_ceiling")
        self.assertNotEqual(decision["player"], "NBA Synth Capped")
        self.assertEqual(decision["code"], "SWITCH_PLAYER_SAME_TIER")

    def test_capped_no_same_tier_alt_returns_no_bet_not_tighter(self):
        ladder = [
            {
                "tier": "L2",
                "player": "NFL Synth Capped",
                "is_safer_ceiling": True,
                "exposure_used": 400,
                "exposure_cap": 400,
            },
            {
                "tier": "L2",
                "player": "NFL Synth Capped",
                "is_safer_ceiling": False,  # uncapped tighter rung trap
                "exposure_used": 0,
                "exposure_cap": 400,
            },
            {
                "tier": "L2",
                "player": "NFL Synth Also Capped",
                "is_safer_ceiling": True,
                "exposure_used": 400,
                "exposure_cap": 400,
            },
            {
                "tier": "L1",
                "player": "NFL Synth Tighter Tier",
                "is_safer_ceiling": True,
                "exposure_used": 0,
                "exposure_cap": 400,
            },
        ]
        decision = gr.resolve_capped_player(ladder, "NFL Synth Capped", "L2")
        self.assertEqual(decision["action"], "NO_BET")
        self.assertEqual(
            decision["code"], "NO_UNCAPPED_SAME_TIER_ALTERNATIVE"
        )
        self.assertNotIn("player", decision)

    def test_uncapped_player_keeps_current(self):
        decision = gr.resolve_capped_player(
            self._ladder(), "NBA Synth Alternative", "L2"
        )
        self.assertEqual(decision["action"], "KEEP_PLAYER")
        self.assertEqual(decision["player"], "NBA Synth Alternative")


class SuiteTests(unittest.TestCase):
    def test_guard_cases_are_27_and_all_matched(self):
        cases = gr.build_cases()
        guards = [c for c in cases if "guard" in c["groups"]]
        self.assertEqual(len(guards), 27)
        self.assertTrue(all(c["matched"] for c in guards), [
            c["case_id"] for c in guards if not c["matched"]
        ])

    def test_required_boundary_cases_present_and_matched(self):
        cases = gr.build_cases()
        by_id = {c["case_id"]: c for c in cases}
        required = (
            "guard_stake_numeric_string",
            "guard_stake_zero",
            "guard_fill_599",
            "guard_fair_599",
            "boundary_fill_fair_exactly_060_pass",
            "guard_side_yes_trailing_space",
            "guard_side_lowercase_prot_suffix",
            "guard_dabble_15_legs",
            "guard_dabble_17_legs",
            "guard_capped_player_swap_same_tier",
        )
        for case_id in required:
            self.assertIn(case_id, by_id)
            self.assertIn("boundary", by_id[case_id]["groups"])
            self.assertTrue(by_id[case_id]["matched"], case_id)

    def test_reported_claims_reproduced(self):
        results = gr.build_results()
        self.assertEqual(results["verdict"], "REPRODUCED")
        self.assertEqual(results["summary"]["valid_kalshi_combos"], "6/6 PASS")
        self.assertEqual(results["summary"]["valid_dabble_slips"], "6/6 PASS")
        self.assertEqual(results["summary"]["guard_cases"], "27/27 matched")

    def test_all_core_six_have_worked_examples(self):
        cases = gr.build_cases()
        for sport in gr.CORE_SIX:
            kalshi = [c for c in cases if c["case_id"] == f"valid_kalshi_{sport}"]
            dabble = [c for c in cases if c["case_id"] == f"valid_dabble_{sport}"]
            self.assertEqual(len(kalshi), 1)
            self.assertEqual(len(dabble), 1)
            self.assertTrue(kalshi[0]["matched"])
            self.assertTrue(dabble[0]["matched"])

    def test_results_are_deterministic(self):
        first = gr.build_results()
        second = gr.build_results()
        self.assertEqual(first, second)
        json.dumps(first, allow_nan=False, sort_keys=True)

    def test_results_json_matches_recomputed(self):
        path = Path(__file__).resolve().with_name("results.json")
        self.assertTrue(path.exists(), "results.json should exist")
        on_disk = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(on_disk["verdict"], "REPRODUCED")
        self.assertEqual(on_disk["summary"], gr.build_results()["summary"])
        self.assertEqual(on_disk["cases"], gr.build_results()["cases"])


if __name__ == "__main__":
    unittest.main()
