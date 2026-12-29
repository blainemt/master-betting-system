#!/usr/bin/env python3
"""Deterministic unit tests for Lane 42 guard-hole reproduction and research-only fix."""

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

import guard_holes as eng  # noqa: E402


def _load_results() -> dict:
    return json.loads((HERE / "guard_results.json").read_text(encoding="utf-8"))


def _case_map(results: dict) -> dict[str, dict]:
    return {c["case_id"]: c for c in results["lane34_lane38_comparison"]["cases"]}


class TestReproduction(unittest.TestCase):
    def test_guard_results_in_sync_and_schema(self):
        text = (HERE / "guard_results.json").read_text(encoding="utf-8")
        loaded = json.loads(text)
        self.assertEqual(loaded, eng.build_guard_results())
        self.assertNotIn(": NaN", text)
        self.assertNotIn(": Infinity", text)
        self.assertNotIn(": -Infinity", text)
        self.assertEqual(loaded["schema_version"], eng.SCHEMA_VERSION)
        self.assertTrue(loaded["synthetic_only"])
        self.assertTrue(loaded["research_only"])
        self.assertFalse(loaded["real_oos_edge_claimed"])
        self.assertEqual(loaded["holdout_start"], "2026-12-28")
        self.assertEqual(loaded["holdout_end"], "2027-02-25")
        self.assertEqual(loaded["synthetic_date_limit"], "2026-12-26")

    def test_source_hashes_pinned_and_unchanged_by_audit(self):
        results = _load_results()
        root = HERE.parent.parent
        lanes = ("lane33", "lane34", "lane37", "lane38")
        before = {}
        for lane in lanes:
            for path in sorted((root / "outputs" / lane).iterdir()):
                if path.is_file():
                    before[f"outputs/{lane}/{path.name}"] = eng.sha256_file(path)
        self.assertEqual(
            {k: v["sha256"] for k, v in results["audited_files_sha256"].items()},
            before,
        )
        rebuilt = eng.build_guard_results()
        after = {
            k: v["sha256"] for k, v in rebuilt["audited_files_sha256"].items()
        }
        self.assertEqual(before, after)
        for lane in lanes:
            self.assertFalse((root / "outputs" / lane / "__pycache__").exists(), lane)
            self.assertEqual(list((root / "outputs" / lane).glob("*.pyc")), [], lane)
        self.assertTrue(results["summary"]["source_files_unchanged_during_audit"])

    def test_lane37_reported_guard_probes_all_reproduce(self):
        results = _load_results()
        reported_from_file = results["lane37_guard_probes_from_file"]
        reproduced = results["reproduction"]["lane37_reported_guard_probes_reproduced"]
        self.assertEqual(
            set(reported_from_file),
            {
                "nan_stake_puts_capped_player_on_slip",
                "lowercase_yes_without_PROT_accepted",
                "missing_side_without_PROT_accepted",
                "uppercase_yes_without_PROT_accepted",
            },
        )
        self.assertEqual(reproduced, reported_from_file)
        self.assertTrue(reproduced["nan_stake_puts_capped_player_on_slip"])
        self.assertTrue(reproduced["lowercase_yes_without_PROT_accepted"])
        self.assertTrue(reproduced["missing_side_without_PROT_accepted"])
        self.assertFalse(reproduced["uppercase_yes_without_PROT_accepted"])
        summary = results["summary"]
        self.assertEqual(summary["lane37_guard_probes_total"], 4)
        self.assertEqual(summary["lane37_guard_probes_reproduced"], 4)
        self.assertTrue(summary["lane37_guard_probes_match_lane37_results"])
        self.assertEqual(results["reproduced_vs_disputed"]["disputed_lane37_guard_findings"], [])

    def test_nan_stake_passes_lane33_stake_check_and_bypasses_cap(self):
        results = _load_results()
        direct = results["reproduction"]["nan_stake_direct"]
        self.assertTrue(direct["route_accepts_nan_without_exception"])
        self.assertTrue(direct["normal_cap_excludes_top_player"])
        self.assertTrue(direct["normal_cap_skipped_contains_top"])
        self.assertTrue(direct["nan_stake_route_returned"])
        self.assertTrue(direct["nan_stake_top_in_slip"])
        self.assertEqual(direct["nan_stake_skipped_capped"], [])
        self.assertIsInstance(direct["nan_stake_capped_top_player"], str)

        # Direct independent re-probe of the Lane 33 router (read-only source load).
        lane33 = eng.load_source_module(
            eng.lane_dirs()["lane33"] / "gb145_multiplier_audit.py", "lane33_test_probe"
        )
        pool = lane33.make_pool("NFL")
        top = lane33.route(pool, ladder=100)["legs"][0]["player"]
        ledger = {top: lane33.CAP_USD}
        normal = lane33.route(pool, ladder=100, ledger=ledger)
        nan_route = lane33.route(pool, ladder=100, ledger=ledger, stake=float("nan"))
        self.assertNotIn(top, [x["player"] for x in normal["legs"]])
        self.assertIn(top, normal["skipped_capped"])
        self.assertIn(top, [x["player"] for x in nan_route["legs"]])
        self.assertEqual(nan_route["skipped_capped"], [])

    def test_nan_stake_bypass_matrix_all_feasible_cells(self):
        results = _load_results()
        matrix = results["reproduction"]["nan_stake_matrix"]
        self.assertEqual(matrix["feasible_cells_tested"], 21)
        self.assertEqual(matrix["normal_cap_skips_top_player_cells"], 21)
        self.assertEqual(
            matrix["nan_stake_puts_capped_top_player_on_slip_cells"], 21
        )
        self.assertEqual(matrix["nan_stake_bypass_rate"], 1.0)
        cells = matrix["cells"]
        self.assertEqual(len(cells), 21)
        counts: dict[str, int] = {}
        for cell in cells:
            self.assertTrue(cell["normal_cap_top_skipped"], cell)
            self.assertFalse(cell["normal_cap_top_in_slip"], cell)
            self.assertTrue(cell["nan_stake_route_returned"], cell)
            self.assertTrue(cell["nan_stake_top_in_slip"], cell)
            self.assertEqual(cell["nan_stake_skipped_capped"], [], cell)
            self.assertIn(cell["sport"], eng.CORE_6_SPORTS)
            counts[cell["sport"]] = counts.get(cell["sport"], 0) + 1
        self.assertEqual(
            counts, {"NBA": 2, "NFL": 4, "NHL": 3, "NCAAB": 4, "NCAAF": 4, "MLB": 4}
        )

    def test_side_casing_and_missing_side_bypass_check_leg(self):
        results = _load_results()
        variants = {
            row["case_id"]: row["check_leg_accepts"]
            for row in results["reproduction"]["side_casing_check_leg_variants"]
        }
        self.assertEqual(
            variants,
            {
                "uppercase_yes_with_prot": True,
                "uppercase_yes_without_prot": False,
                "lowercase_yes_with_prot": True,
                "lowercase_yes_without_prot": True,
                "mixed_case_yes_without_prot": True,
                "whitespace_yes_without_prot": True,
                "missing_side_with_prot": True,
                "missing_side_without_prot": True,
                "none_side_without_prot": True,
            },
        )

    def test_side_casing_and_missing_side_bypass_route(self):
        results = _load_results()
        route_probes = results["reproduction"]["side_casing_route_probes"]
        self.assertTrue(route_probes["lowercase_yes_without_prot"]["route_accepts"])
        self.assertTrue(route_probes["lowercase_yes_without_prot"]["capped_leg_in_slip"])
        self.assertTrue(route_probes["missing_side_without_prot"]["route_accepts"])
        self.assertTrue(route_probes["missing_side_without_prot"]["capped_leg_in_slip"])
        self.assertTrue(route_probes["uppercase_yes_with_prot"]["route_accepts"])
        self.assertFalse(route_probes["uppercase_yes_without_prot"]["route_accepts"])
        self.assertFalse(route_probes["uppercase_yes_without_prot"]["capped_leg_in_slip"])
        self.assertIn("*PROT", route_probes["uppercase_yes_without_prot"]["error"])


class TestLane34Lane38Comparison(unittest.TestCase):
    def test_lane34_already_rejects_reported_hole_cases(self):
        results = _load_results()
        comparison = results["lane34_lane38_comparison"]
        cases = _case_map(results)
        expected = {
            "nan_stake": ["REJECT_INVALID_STAKE_AMOUNT"],
            "lowercase_yes_without_prot": ["REJECT_INVALID_SIDE"],
            "missing_side_without_prot": ["REJECT_MISSING_FIELD"],
        }
        for case_id, reasons in expected.items():
            case = cases[case_id]
            self.assertTrue(case["reported_lane37_hole"])
            self.assertFalse(case["lane34"]["eligible"], case_id)
            self.assertEqual(case["lane34"]["reason_codes"], reasons, case_id)
            self.assertTrue(case["lane34_rejects"], case_id)
        summary = comparison["summary"]
        self.assertEqual(summary["reported_hole_cases_total"], 3)
        self.assertEqual(summary["reported_hole_cases_rejected_by_lane34"], 3)
        self.assertTrue(summary["all_reported_hole_cases_rejected_by_both"])

    def test_lane38_already_rejects_same_hole_cases_with_matching_reasons(self):
        results = _load_results()
        cases = _case_map(results)
        for case_id in (
            "nan_stake",
            "lowercase_yes_without_prot",
            "missing_side_without_prot",
        ):
            case = cases[case_id]
            self.assertFalse(case["lane38"]["eligible"], case_id)
            self.assertTrue(case["lane38_rejects"], case_id)
            self.assertEqual(
                case["lane38"]["reason_codes"], case["lane34"]["reason_codes"], case_id
            )
            self.assertTrue(case["reason_sets_match"], case_id)
            self.assertTrue(case["both_reject"], case_id)
        # Every case in this audit has matching Lane 34 vs Lane 38 reason sets.
        self.assertTrue(all(case["reason_sets_match"] for case in cases.values()))
        summary = results["lane34_lane38_comparison"]["summary"]
        self.assertEqual(summary["reported_hole_cases_rejected_by_lane38"], 3)

    def test_lane34_lane38_controls_and_size_variants(self):
        results = _load_results()
        cases = _case_map(results)
        baseline = cases["baseline_eligible"]
        self.assertTrue(baseline["lane34"]["eligible"])
        self.assertTrue(baseline["lane38"]["eligible"])
        self.assertEqual(baseline["lane34"]["reason_codes"], [])
        self.assertEqual(baseline["lane38"]["reason_codes"], [])

        no_prop = cases["no_side_prop_without_prot_control"]
        self.assertTrue(no_prop["lane34"]["eligible"])
        self.assertTrue(no_prop["lane38"]["eligible"])
        self.assertEqual(no_prop["lane34"]["reason_codes"], [])

        uppercase = cases["uppercase_yes_without_prot"]
        self.assertFalse(uppercase["lane34"]["eligible"])
        self.assertFalse(uppercase["lane38"]["eligible"])
        self.assertEqual(
            uppercase["lane34"]["reason_codes"], ["REJECT_MISSING_PROT_SUFFIX"]
        )
        self.assertEqual(
            uppercase["lane38"]["reason_codes"], ["REJECT_MISSING_PROT_SUFFIX"]
        )

        variants = {
            "positive_inf_stake_extra": ["REJECT_INVALID_STAKE_AMOUNT"],
            "lowercase_yes_with_prot_extra": ["REJECT_INVALID_SIDE"],
            "none_side_without_prot_extra": ["REJECT_MISSING_FIELD"],
            "mixed_case_yes_without_prot_extra": ["REJECT_INVALID_SIDE"],
            "whitespace_yes_without_prot_extra": ["REJECT_INVALID_SIDE"],
        }
        for case_id, reasons in variants.items():
            case = cases[case_id]
            self.assertTrue(case["both_reject"], case_id)
            self.assertEqual(case["lane34"]["reason_codes"], reasons, case_id)
            self.assertEqual(case["lane38"]["reason_codes"], reasons, case_id)
        summary = results["lane34_lane38_comparison"]["summary"]
        self.assertEqual(summary["variant_hole_cases_total"], 5)
        self.assertEqual(summary["variant_hole_cases_rejected_by_both"], 5)

    def test_nan_stake_inside_combo_rejected_by_both(self):
        combo = _load_results()["lane34_lane38_comparison"]["combo_nan_stake"]
        self.assertTrue(combo["both_reject_combo"])
        self.assertFalse(combo["lane34"]["eligible"])
        self.assertEqual(combo["lane34"]["reason_codes"], ["REJECT_LEG_INELIGIBLE"])
        self.assertFalse(combo["lane38"]["eligible"])
        self.assertEqual(combo["lane38"]["reason_codes"], ["REJECT_LEG_INELIGIBLE"])
        leg_decisions = {
            item["leg_id"]: item for item in combo["lane34"]["leg_decisions"]
        }
        self.assertEqual(leg_decisions["C-VALID"]["decision"], "ELIGIBLE")
        self.assertEqual(leg_decisions["C-VALID"]["reason_codes"], [])
        self.assertEqual(leg_decisions["C-NAN"]["decision"], "INELIGIBLE")
        self.assertEqual(
            leg_decisions["C-NAN"]["reason_codes"], ["REJECT_INVALID_STAKE_AMOUNT"]
        )

    def test_lane34_base_leg_uses_synthetic_date_and_is_eligible(self):
        leg = eng.make_lane34_base_leg("T-BASE", "SYN-NBA-20261226-T1")
        for key in ("as_of_ts", "quote_ts", "event_start_ts"):
            self.assertTrue(leg[key].startswith("2026-12-26"), key)
        lane33, lane34, lane38 = eng.load_subjects()
        r34 = lane34.evaluate_leg(leg)
        r38 = lane38.independent_evaluate_leg(leg)
        self.assertEqual(r34["decision"], "ELIGIBLE")
        self.assertEqual(r34["reason_codes"], [])
        self.assertEqual(r38["decision"], "ELIGIBLE")
        self.assertEqual(r38["reason_codes"], [])


class TestResearchOnlyFix(unittest.TestCase):
    def test_fix_strict_stake_cap_ledger_validation(self):
        self.assertEqual(eng.strict_stake_amount(5), 5.0)
        self.assertEqual(eng.strict_stake_amount(5.0), 5.0)
        for bad in (
            float("nan"),
            float("inf"),
            float("-inf"),
            0,
            -5.0,
            True,
            "5",
            None,
        ):
            with self.assertRaises(eng.GuardError, msg=repr(bad)):
                eng.strict_stake_amount(bad)
        self.assertEqual(eng.strict_cap(25), 25.0)
        for bad in (float("nan"), float("inf"), 0, -1.0, True, "25"):
            with self.assertRaises(eng.GuardError, msg=repr(bad)):
                eng.strict_cap(bad)
        self.assertEqual(eng.strict_ledger(None), {})
        self.assertEqual(eng.strict_ledger({"A": 25}), {"A": 25.0})
        for bad in (
            {"A": float("nan")},
            {"A": float("inf")},
            {"A": -1.0},
            {"A": True},
            {"": 1.0},
            ["not-a-mapping"],
        ):
            with self.assertRaises(eng.GuardError, msg=repr(bad)):
                eng.strict_ledger(bad)

    def test_fix_rejects_nan_stake_and_malformed_side_routes(self):
        results = _load_results()
        fix = results["research_only_fix"]
        self.assertTrue(fix["all_fix_probes_passed"])
        self.assertEqual(len(fix["probes"]), 13)
        self.assertTrue(all(probe["passed"] for probe in fix["probes"]))
        probe_ids = {probe["probe_id"] for probe in fix["probes"]}
        for required in (
            "nan_stake_with_capped_ledger",
            "positive_inf_stake",
            "negative_inf_stake",
            "zero_stake",
            "negative_stake",
            "bool_stake",
            "string_stake",
            "nan_ledger_exposure",
            "negative_ledger_exposure",
            "leg_lowercase_yes_without_prot",
            "leg_missing_side_without_prot",
            "leg_uppercase_yes_without_prot",
            "leg_mixed_case_yes_without_prot",
        ):
            self.assertIn(required, probe_ids)

        # Direct wrapper probe: NaN stake never returns a slip.
        lane33 = eng.load_source_module(
            eng.lane_dirs()["lane33"] / "gb145_multiplier_audit.py",
            "lane33_test_fix_probe",
        )
        pool = lane33.make_pool("NFL")
        top = lane33.route(pool, ladder=100)["legs"][0]["player"]
        with self.assertRaises(eng.GuardError):
            eng.guarded_route(
                lane33,
                pool,
                ladder=100,
                ledger={top: lane33.CAP_USD},
                stake=float("nan"),
            )
        malformed = [copy.deepcopy(x) for x in pool]
        malformed[0]["side"] = "yes"
        malformed[0]["market"] = "SYN-no-marker"
        with self.assertRaises(eng.GuardError):
            eng.guarded_route(lane33, malformed, ladder=100)
        missing = [copy.deepcopy(x) for x in pool]
        missing[0].pop("side", None)
        missing[0]["market"] = "SYN-no-marker"
        with self.assertRaises(eng.GuardError):
            eng.guarded_route(lane33, missing, ladder=100)

    def test_fix_preserves_valid_lane33_routes(self):
        results = _load_results()
        parity = results["research_only_fix"]["valid_behavior_parity"]
        self.assertTrue(parity["all_baseline_and_cap_routes_match"])
        self.assertEqual(parity["feasible_cells_checked"], 21)
        self.assertEqual(parity["baseline_routes_matching_lane33"], 21)
        self.assertEqual(parity["normal_cap_routes_checked"], 21)
        self.assertEqual(parity["normal_cap_routes_matching_lane33"], 21)

        lane33 = eng.load_source_module(
            eng.lane_dirs()["lane33"] / "gb145_multiplier_audit.py",
            "lane33_test_parity",
        )
        pool = lane33.make_pool("NFL")
        baseline = lane33.route(pool, ladder=100)
        guarded = eng.guarded_route(lane33, pool, ladder=100)
        self.assertEqual(guarded, baseline)
        top = baseline["legs"][0]["player"]
        ledger = {top: lane33.CAP_USD}
        normal = lane33.route(pool, ladder=100, ledger=ledger)
        guarded_cap = eng.guarded_route(lane33, pool, ladder=100, ledger=ledger)
        self.assertEqual(guarded_cap, normal)
        self.assertNotIn(top, [x["player"] for x in guarded_cap["legs"]])

    def test_fix_and_result_classification(self):
        results = _load_results()
        self.assertEqual(results["summary"]["disputed_guard_findings"], [])
        classification = results["reproduced_vs_disputed"]
        self.assertEqual(classification["disputed_lane37_guard_findings"], [])
        self.assertEqual(len(classification["reproduced_lane37_guard_findings"]), 5)
        status = classification["lane34_lane38_status"]
        self.assertIn("REJECT_INVALID_STAKE_AMOUNT", status["nan_stake"])
        self.assertIn("REJECT_INVALID_SIDE", status["lowercase_yes_without_prot"])
        self.assertIn("REJECT_MISSING_FIELD", status["missing_side_without_prot"])
        self.assertTrue(
            any("synthetic" in note.lower() for note in classification["hypothesized_notes"])
        )
        self.assertIn(eng.RESEARCH_ONLY_NOTE, results["research_only_fix"]["note"])


class TestDeliverables(unittest.TestCase):
    def test_deliverables_are_lf_only(self):
        for name in (
            "guard_holes.py",
            "test_guard_holes.py",
            "guard_results.json",
            "REPORT.md",
        ):
            path = HERE / name
            self.assertTrue(path.exists(), name)
            data = path.read_bytes()
            self.assertNotIn(b"\r", data, name)
            self.assertGreater(len(data), 0, name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
