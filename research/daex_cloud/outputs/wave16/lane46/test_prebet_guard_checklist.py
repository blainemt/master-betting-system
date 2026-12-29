#!/usr/bin/env python3
"""Deterministic unit tests for Lane 46 core-6 pre-bet guard checklist."""

from __future__ import annotations

import copy
import json
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import prebet_guard_checklist as eng  # noqa: E402


def _load_results() -> dict:
    return json.loads((HERE / "checklist_results.json").read_text(encoding="utf-8"))


def _rejections_by_id(results: dict) -> dict[str, dict]:
    return {
        e["example_id"]: e
        for e in results["worked_examples"]["guard_rejection_examples"]
    }


def _has_nonfinite(value) -> bool:
    if isinstance(value, float):
        return not math.isfinite(value)
    if isinstance(value, dict):
        return any(_has_nonfinite(v) for v in value.values())
    if isinstance(value, list):
        return any(_has_nonfinite(v) for v in value)
    return False


class TestChecklistCore(unittest.TestCase):
    def test_results_in_sync_schema_and_summary(self):
        text = (HERE / "checklist_results.json").read_text(encoding="utf-8")
        loaded = json.loads(text)
        self.assertEqual(loaded, eng.build_checklist_results())
        self.assertNotIn(": NaN", text)
        self.assertNotIn(": Infinity", text)
        self.assertNotIn(": -Infinity", text)
        self.assertFalse(_has_nonfinite(loaded))
        self.assertEqual(loaded["schema_version"], eng.SCHEMA_VERSION)
        self.assertEqual(loaded["ruleset_version"], eng.RULESET_VERSION)
        self.assertTrue(loaded["synthetic_only"])
        self.assertTrue(loaded["research_only"])
        self.assertFalse(loaded["real_oos_edge_claimed"])
        self.assertTrue(loaded["no_go_live_proposed"])
        summary = loaded["summary"]
        self.assertTrue(summary["all_expected_behavior_observed"])
        self.assertEqual(summary["kalshi_valid_examples_total"], 6)
        self.assertEqual(summary["kalshi_valid_examples_pass"], 6)
        self.assertEqual(summary["dabble_valid_examples_total"], 6)
        self.assertEqual(summary["dabble_valid_examples_pass"], 6)
        self.assertEqual(summary["exposure_same_rung_substitute_examples_total"], 6)
        self.assertEqual(summary["exposure_same_rung_substitute_examples_correct"], 6)
        self.assertEqual(summary["guard_rejection_examples_total"], 27)
        self.assertEqual(
            summary["guard_rejection_examples_rejected_with_expected_reason"], 27
        )
        self.assertEqual(summary["control_pass_examples_total"], 4)
        self.assertEqual(summary["exposure_swap_rejection_examples_total"], 2)
        self.assertEqual(summary["exposure_swap_rejection_examples_correct"], 2)

    def test_upstream_context_hashes_and_lane45_status(self):
        results = _load_results()
        context = results["upstream_context"]
        self.assertEqual(context["sources_missing"], [])
        self.assertEqual(context["lane45_audit_summary"]["overall_status"], "ALL_REPRODUCED")
        self.assertEqual(context["lane45_audit_summary"]["claims_total"], 15)
        self.assertEqual(context["lane45_audit_summary"]["claims_reproduced"], 15)
        self.assertEqual(context["lane45_audit_summary"]["claims_disputed"], 0)
        outputs = HERE.parent
        for rel, record in context["files_sha256"].items():
            disk_rel = rel[len("outputs/"):]
            path = outputs / disk_rel
            self.assertTrue(path.is_file(), rel)
            self.assertEqual(record["sha256"], eng.hashlib.sha256(path.read_bytes()).hexdigest(), rel)
            self.assertEqual(record["bytes"], path.stat().st_size, rel)
        for lane in ("lane42", "lane43", "lane45"):
            self.assertFalse((outputs / lane / "__pycache__").exists(), lane)
            self.assertEqual(list((outputs / lane).glob("*.pyc")), [], lane)

    def test_constants_and_checklist_steps(self):
        results = _load_results()
        self.assertEqual(results["constants"]["core_6_sports"], list(eng.CORE_6_SPORTS))
        self.assertEqual(
            results["constants"]["tier_order"],
            {"100x": 1, "250x": 2, "500x": 3, "1000x": 4},
        )
        self.assertEqual(results["constants"]["fill_fair_floor"], 0.60)
        self.assertEqual(results["constants"]["dabble_exact_legs"], 16)
        self.assertEqual(results["constants"]["dabble_leg_cap"], 16)
        self.assertEqual(results["constants"]["exposure_cap_usd"], 25.0)
        self.assertEqual(results["constants"]["prot_suffix"], "*PROT")
        steps = results["checklist_steps"]
        self.assertEqual(len(steps), 7)
        self.assertEqual([s["step"] for s in steps], [1, 2, 3, 4, 5, 6, 7])
        names = [s["name"] for s in steps]
        self.assertIn("dollar_only_finite_positive_stake", names)
        self.assertIn("side_exact_and_prot_on_yes_player_props", names)
        self.assertIn("fill_fair_required_and_floor_060", names)
        self.assertIn("dabble_exact_16_and_dabble16_leg_cap", names)
        self.assertIn("exposure_cap_same_rung_player_substitution", names)

    def test_all_six_sports_have_worked_examples(self):
        results = _load_results()
        ex = results["worked_examples"]
        self.assertEqual(
            [e["sport"] for e in ex["valid_kalshi_by_sport"]], list(eng.CORE_6_SPORTS)
        )
        self.assertEqual(
            [e["sport"] for e in ex["valid_dabble_16leg_by_sport"]],
            list(eng.CORE_6_SPORTS),
        )
        self.assertEqual(
            [e["example_id"].rsplit("_", 1)[-1] for e in ex["exposure_same_rung_substitute_by_sport"]],
            list(eng.CORE_6_SPORTS),
        )


class TestSlipGuards(unittest.TestCase):
    def test_kalshi_valid_examples_all_six_sports(self):
        results = _load_results()
        examples = results["worked_examples"]["valid_kalshi_by_sport"]
        self.assertEqual(len(examples), 6)
        for example in examples:
            result = example["result"]
            self.assertEqual(result["decision"], eng.DECISION_PASS, example["sport"])
            self.assertTrue(result["eligible"])
            self.assertEqual(result["reason_codes"], [])
            self.assertEqual(result["leg_count"], 2)
            self.assertEqual(result["stake_usd"], 5.0)
            self.assertGreaterEqual(result["fill_fair"], 0.60)
            self.assertTrue(all(r["eligible"] for r in result["leg_results"]))
            # Second leg is NO-side without *PROT and remains valid.
            self.assertEqual(example["slip"]["legs"][1]["side"], "NO")
            self.assertFalse(example["slip"]["legs"][1]["market_ticker"].endswith("*PROT"))

    def test_dabble_valid_examples_exactly_16_legs_all_sports(self):
        results = _load_results()
        examples = results["worked_examples"]["valid_dabble_16leg_by_sport"]
        self.assertEqual(len(examples), 6)
        for example in examples:
            result = example["result"]
            self.assertEqual(example["sport"], example["slip"]["legs"][0]["sport"])
            self.assertEqual(result["decision"], eng.DECISION_PASS, example["sport"])
            self.assertTrue(result["eligible"])
            self.assertEqual(result["reason_codes"], [])
            self.assertEqual(result["leg_count"], 16)
            self.assertEqual(len(example["slip"]["legs"]), 16)
            self.assertEqual(result["platform"], "dabble")
            self.assertTrue(all(r["eligible"] for r in result["leg_results"]))

    def test_malformed_stakes_all_rejected(self):
        results = _load_results()
        rejections = _rejections_by_id(results)
        for example_id in (
            "nan_stake",
            "inf_stake",
            "zero_stake",
            "negative_stake",
            "non_numeric_stake",
            "bool_stake_true",
            "bool_stake_false",
            "leg_level_nan_stake",
        ):
            case = rejections[example_id]
            self.assertTrue(case["expected_matched"], example_id)
            self.assertEqual(case["result"]["decision"], eng.DECISION_REJECT)
            self.assertIn(eng.REJECT_INVALID_STAKE_AMOUNT, case["result"]["reason_codes"])
        units = rejections["non_usd_stake_units"]
        self.assertIn(eng.REJECT_NOT_DOLLAR_STAKE, units["result"]["reason_codes"])
        self.assertTrue(units["expected_matched"])

        slip = eng._base_kalshi_slip("NBA")
        for amount in (float("nan"), float("inf"), float("-inf"), 0, -1, "5", True, False, None):
            bad = copy.deepcopy(slip)
            bad["stake"]["amount"] = amount
            res = eng.evaluate_slip(bad)
            self.assertEqual(res["decision"], eng.DECISION_REJECT, repr(amount))
            self.assertIn(eng.REJECT_INVALID_STAKE_AMOUNT, res["reason_codes"], repr(amount))

    def test_lowercase_and_missing_side_are_invalid_not_unprotected_yes(self):
        results = _load_results()
        rejections = _rejections_by_id(results)
        for example_id in (
            "lowercase_side_yes_without_prot",
            "missing_side_without_prot",
            "mixed_case_side_without_prot",
            "whitespace_side_without_prot",
        ):
            case = rejections[example_id]
            self.assertTrue(case["expected_matched"], example_id)
            reasons = case["result"]["reason_codes"]
            self.assertIn(eng.REJECT_INVALID_SIDE, reasons, example_id)
            self.assertNotIn(eng.REJECT_MISSING_PROT_SUFFIX, reasons, example_id)

        # Valid YES player prop still uses *PROT gate.
        for example_id in ("uppercase_yes_missing_prot", "uppercase_yes_lowercase_prot_suffix"):
            case = rejections[example_id]
            self.assertTrue(case["expected_matched"], example_id)
            self.assertEqual(
                case["result"]["reason_codes"], [eng.REJECT_MISSING_PROT_SUFFIX], example_id
            )

        # Positive controls: NO prop and YES game market need no *PROT.
        controls = {
            e["example_id"]: e
            for e in results["worked_examples"]["control_pass_examples"]
        }
        self.assertEqual(
            controls["control_no_side_player_prop_without_prot_passes"]["result"]["decision"],
            eng.DECISION_PASS,
        )
        self.assertEqual(
            controls["control_yes_game_market_without_prot_passes"]["result"]["decision"],
            eng.DECISION_PASS,
        )

    def test_missing_below_floor_and_invalid_fill_fair(self):
        results = _load_results()
        rejections = _rejections_by_id(results)
        expected = {
            "missing_slip_fill_fair": eng.REJECT_MISSING_FILL_FAIR,
            "missing_leg_fill_fair": eng.REJECT_MISSING_FILL_FAIR,
            "fill_fair_below_floor_slip": eng.REJECT_FILL_FAIR_BELOW_FLOOR,
            "fill_fair_below_floor_leg": eng.REJECT_FILL_FAIR_BELOW_FLOOR,
            "fill_fair_nan_invalid": eng.REJECT_INVALID_FILL_FAIR,
            "fill_fair_non_numeric_invalid": eng.REJECT_INVALID_FILL_FAIR,
        }
        for example_id, reason in expected.items():
            case = rejections[example_id]
            self.assertTrue(case["expected_matched"], example_id)
            self.assertIn(reason, case["result"]["reason_codes"], example_id)
        controls = {
            e["example_id"]: e
            for e in results["worked_examples"]["control_pass_examples"]
        }
        self.assertEqual(
            controls["control_fill_fair_exact_060_passes"]["result"]["decision"],
            eng.DECISION_PASS,
        )
        self.assertEqual(eng._validate_fill_fair(0.60, True), [])
        self.assertEqual(
            eng._validate_fill_fair(0.599, True), [eng.REJECT_FILL_FAIR_BELOW_FLOOR]
        )
        self.assertEqual(eng._validate_fill_fair(None, False), [eng.REJECT_MISSING_FILL_FAIR])

    def test_dabble_exact_16_and_kalshi_route_dabble16_cap(self):
        results = _load_results()
        rejections = _rejections_by_id(results)
        dabble15 = rejections["dabble_15_legs"]
        self.assertTrue(dabble15["expected_matched"])
        self.assertEqual(
            dabble15["result"]["reason_codes"], [eng.REJECT_DABBLE_NOT_16]
        )
        dabble17 = rejections["dabble_17_legs"]
        self.assertTrue(dabble17["expected_matched"])
        self.assertIn(eng.REJECT_DABBLE_NOT_16, dabble17["result"]["reason_codes"])
        self.assertIn(eng.REJECT_DABBLE_LEG_CAP, dabble17["result"]["reason_codes"])
        kalshi_route = rejections["kalshi_route_17_legs_in_dabble_16_context"]
        self.assertTrue(kalshi_route["expected_matched"])
        self.assertEqual(kalshi_route["result"]["reason_codes"], [eng.REJECT_DABBLE_LEG_CAP])
        self.assertEqual(kalshi_route["result"]["leg_count"], 17)

        valid_dabble = eng._base_dabble_slip("NBA")
        self.assertEqual(eng.evaluate_slip(valid_dabble)["decision"], eng.DECISION_PASS)

    def test_other_global_gates_and_direct_guards(self):
        results = _load_results()
        rejections = _rejections_by_id(results)
        self.assertEqual(
            rejections["kalshi_protected_picks_disabled"]["result"]["reason_codes"],
            [eng.REJECT_PROTECTED_PICKS_DISABLED],
        )
        self.assertEqual(
            rejections["non_core_sport_soccer"]["result"]["reason_codes"],
            [eng.REJECT_NON_CORE_SPORT],
        )
        self.assertEqual(
            rejections["invalid_ladder_tier"]["result"]["reason_codes"],
            [eng.REJECT_INVALID_LADDER_TIER],
        )
        for sport in ("Soccer", "Tennis", "UFC"):
            leg = eng.make_example_leg(sport, "X", "PX")
            res = eng.evaluate_leg_guard(leg, "kalshi")
            self.assertIn(eng.REJECT_NON_CORE_SPORT, res["reason_codes"])
        bad_date = eng.make_example_leg("NBA", "D", "PD", date_str="not-a-date")
        self.assertIn(
            eng.REJECT_INVALID_DATE, eng.evaluate_leg_guard(bad_date, "kalshi")["reason_codes"]
        )
        valid = eng.make_example_leg("NBA", "OK", "POK")
        self.assertTrue(eng.evaluate_leg_guard(valid, "kalshi")["eligible"])


class TestExposureRungGuard(unittest.TestCase):
    def test_same_rung_substitution_for_all_six_sports(self):
        results = _load_results()
        examples = results["worked_examples"]["exposure_same_rung_substitute_by_sport"]
        self.assertEqual(len(examples), 6)
        for example in examples:
            result = example["result"]
            self.assertEqual(result["decision"], eng.DECISION_SUBSTITUTE, example["example_id"])
            self.assertTrue(result["eligible"])
            self.assertEqual(result["selected_tier"], result["primary_tier"])
            self.assertEqual(result["selected_tier"], "250x")
            self.assertFalse(result["tighter_rung_used"])
            self.assertFalse(result["rung_changed"])
            self.assertIn(
                eng.EXPOSURE_CAP_SAME_RUNG_PLAYER_SUBSTITUTION,
                result["reason_codes"],
            )
            self.assertNotEqual(result["selected_player_id"], result["primary_player_id"])
            self.assertEqual(len(result["tighter_candidates_ignored"]), 1)
            self.assertEqual(result["tighter_candidates_ignored"][0]["tier"], "1000x")
            self.assertEqual(result["selected_leg_id"], f"SWAP-{example['example_id'].rsplit('_',1)[-1]}-SAME-TIER-A")

    def test_only_tighter_candidate_rejected_never_used(self):
        results = _load_results()
        examples = {
            e["example_id"]: e
            for e in results["worked_examples"]["exposure_swap_rejection_examples"]
        }
        case = examples["exposure_only_tighter_available_reject"]["result"]
        self.assertEqual(case["decision"], eng.DECISION_REJECT)
        self.assertFalse(case["eligible"])
        self.assertIsNone(case["selected_leg_id"])
        self.assertIsNone(case["selected_player_id"])
        self.assertFalse(case["tighter_rung_used"])
        self.assertFalse(case["rung_changed"])
        self.assertIn(eng.REJECT_EXPOSURE_CAP_NO_SAME_RUNG_SUBSTITUTE, case["reason_codes"])
        self.assertIn(eng.REJECT_TIGHTER_RUNG_FORBIDDEN, case["reason_codes"])
        self.assertEqual(len(case["tighter_candidates_ignored"]), 1)

        all_capped = examples["exposure_same_tier_candidates_also_capped_reject"]["result"]
        self.assertEqual(all_capped["decision"], eng.DECISION_REJECT)
        self.assertEqual(
            all_capped["reason_codes"], [eng.REJECT_EXPOSURE_CAP_NO_SAME_RUNG_SUBSTITUTE]
        )
        self.assertIsNone(all_capped["selected_leg_id"])
        self.assertFalse(all_capped["tighter_rung_used"])

    def test_under_cap_no_swap_needed(self):
        results = _load_results()
        control = [
            e for e in results["worked_examples"]["control_pass_examples"]
            if e["example_id"] == "exposure_under_cap_no_swap_needed"
        ][0]
        res = control["result"]
        self.assertEqual(res["decision"], eng.DECISION_NO_SWAP)
        self.assertTrue(res["eligible"])
        self.assertEqual(res["reason_codes"], [])
        self.assertEqual(res["selected_player_id"], res["primary_player_id"])
        self.assertEqual(res["selected_tier"], res["primary_tier"])
        self.assertFalse(res["tighter_rung_used"])

    def test_exposure_guard_rejects_invalid_inputs(self):
        primary, alternatives, ledger = eng._swap_fixture("NBA")
        res = eng.evaluate_exposure_swap(
            primary, alternatives, ledger=ledger, stake_usd=float("nan")
        )
        self.assertEqual(res["decision"], eng.DECISION_REJECT)
        self.assertIn(eng.REJECT_INVALID_STAKE_AMOUNT, res["reason_codes"])
        res_cap = eng.evaluate_exposure_swap(
            primary, alternatives, ledger=ledger, stake_usd=5.0, cap_usd=0.0
        )
        self.assertIn(eng.REJECT_INVALID_CAP, res_cap["reason_codes"])
        bad_ledger = {"NBA-CAPPED-PLAYER": float("nan")}
        res_ledger = eng.evaluate_exposure_swap(
            primary, alternatives, ledger=bad_ledger, stake_usd=5.0
        )
        self.assertIn(eng.REJECT_INVALID_LEDGER, res_ledger["reason_codes"])
        bad_primary = copy.deepcopy(primary)
        bad_primary["side"] = "yes"
        res_primary = eng.evaluate_exposure_swap(
            bad_primary, alternatives, ledger=ledger, stake_usd=5.0
        )
        self.assertEqual(res_primary["decision"], eng.DECISION_REJECT)
        self.assertIn(eng.REJECT_INVALID_SIDE, res_primary["reason_codes"])

    def test_tier_helpers(self):
        self.assertEqual(
            eng.TIER_ORDER, {"100x": 1, "250x": 2, "500x": 3, "1000x": 4}
        )
        self.assertTrue(eng.is_tighter_rung("250x", "1000x"))
        self.assertTrue(eng.is_tighter_rung("100x", "250x"))
        self.assertFalse(eng.is_tighter_rung("1000x", "250x"))
        self.assertFalse(eng.is_tighter_rung("250x", "250x"))
        self.assertFalse(eng.is_tighter_rung("250x", "bad"))


class TestDeliverables(unittest.TestCase):
    def test_deliverables_are_lf_only(self):
        for name in (
            "prebet_guard_checklist.py",
            "test_prebet_guard_checklist.py",
            "checklist_results.json",
            "REPORT.md",
        ):
            path = HERE / name
            self.assertTrue(path.exists(), name)
            data = path.read_bytes()
            self.assertNotIn(b"\r", data, name)
            self.assertGreater(len(data), 0, name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
