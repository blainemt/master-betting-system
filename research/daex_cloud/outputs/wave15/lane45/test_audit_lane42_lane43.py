#!/usr/bin/env python3
"""Deterministic unit tests for Lane 45 independent audit of Lane 42 / Lane 43."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import audit_lane42_lane43 as eng  # noqa: E402


def _load_results() -> dict:
    return json.loads((HERE / "audit_results.json").read_text(encoding="utf-8"))


def _claim_map(results: dict) -> dict[str, dict]:
    return {
        c["id"]: c
        for c in results["lane42_audit"]["claims"]
        + results["lane43_audit"]["claims"]
    }


def _load_lane_modules():
    root = eng.outputs_root()
    lane33 = eng.load_source_module(
        root / "lane33/gb145_multiplier_audit.py", "lane33_test_ro"
    )
    lane42 = eng.load_source_module(
        root / "lane42/guard_holes.py", "lane42_test_ro"
    )
    return lane33, lane42


class TestAuditGeneral(unittest.TestCase):
    def test_results_in_sync_schema_and_overall_status(self):
        text = (HERE / "audit_results.json").read_text(encoding="utf-8")
        loaded = json.loads(text)
        self.assertEqual(loaded, eng.build_audit_results())
        self.assertNotIn(": NaN", text)
        self.assertNotIn(": Infinity", text)
        self.assertNotIn(": -Infinity", text)
        self.assertEqual(loaded["schema_version"], eng.AUDIT_SCHEMA_VERSION)
        self.assertTrue(loaded["synthetic_only"])
        self.assertTrue(loaded["research_only"])
        self.assertFalse(loaded["real_oos_edge_claimed"])
        self.assertTrue(loaded["no_go_live_proposed"])
        self.assertEqual(loaded["summary"]["overall_status"], "ALL_REPRODUCED")
        self.assertEqual(loaded["summary"]["claims_total"], 15)
        self.assertEqual(loaded["summary"]["claims_reproduced"], 15)
        self.assertEqual(loaded["summary"]["claims_disputed"], 0)
        self.assertEqual(loaded["summary"]["disputed_claims"], [])
        self.assertEqual(loaded["summary"]["lane42_claims_total"], 6)
        self.assertEqual(loaded["summary"]["lane42_claims_reproduced"], 6)
        self.assertEqual(loaded["summary"]["lane43_claims_total"], 9)
        self.assertEqual(loaded["summary"]["lane43_claims_reproduced"], 9)
        self.assertTrue(loaded["summary"]["source_files_unchanged_during_audit"])
        self.assertEqual(loaded["summary"]["sources_missing"], [])

    def test_source_hashes_pinned_and_files_not_modified(self):
        results = _load_results()
        root = eng.outputs_root()
        pinned = results["files_read_sha256"]
        self.assertEqual(results["files_missing"], [])
        self.assertGreaterEqual(len(pinned), 13)
        for rel, record in pinned.items():
            disk_rel = rel[len("outputs/"):] if rel.startswith("outputs/") else rel
            path = root / disk_rel
            self.assertTrue(path.is_file(), rel)
            self.assertEqual(record["sha256"], eng.sha256_file(path), rel)
            self.assertEqual(record["bytes"], path.stat().st_size, rel)
        rebuilt = eng.build_audit_results()
        self.assertEqual(
            {k: v["sha256"] for k, v in rebuilt["files_read_sha256"].items()},
            {k: v["sha256"] for k, v in pinned.items()},
        )
        self.assertTrue(rebuilt["summary"]["source_files_unchanged_during_audit"])
        for lane in ("lane42", "lane43", "lane31", "lane33"):
            self.assertFalse((root / lane / "__pycache__").exists(), lane)
            self.assertEqual(list((root / lane).glob("*.pyc")), [], lane)

    def test_sources_present_and_daex247_not_read(self):
        results = _load_results()
        sources = results["sources"]
        self.assertEqual(
            set(sources["sources_present"]),
            {"outputs/lane42", "outputs/lane43", "outputs/lane31", "outputs/lane33"},
        )
        self.assertEqual(sources["sources_missing"], [])
        self.assertTrue(results["summary"]["no_daex247_files_read"])
        self.assertTrue(sources["daex247_dirs_present_not_read"])
        for rel in results["files_read_sha256"]:
            self.assertNotIn("daex247", rel)

    def test_claim_index_and_epistemic_notes(self):
        results = _load_results()
        claim_index = results["claim_index"]
        self.assertEqual(set(claim_index), set(eng.LANE42_CLAIM_IDS) | set(eng.LANE43_CLAIM_IDS))
        self.assertEqual(len(claim_index), 15)
        for claim_id, row in claim_index.items():
            self.assertEqual(row["status"], "reproduced", claim_id)
        notes = results["epistemic_notes"]
        self.assertIn("synthetic", notes["hypothesized"][0].lower())
        self.assertTrue(
            any("no proposition to go live" in note.lower() for note in notes["hypothesized"])
        )
        self.assertEqual(results["summary"]["disputed_claims"], [])


class TestLane42Audit(unittest.TestCase):
    def test_nan_stake_bypass_matrix_recomputed_21_of_21(self):
        results = _load_results()
        matrix = results["lane42_audit"]["reproduction_lane33_router"][
            "nan_stake_matrix"
        ]
        self.assertEqual(matrix["feasible_cells_tested"], 21)
        self.assertEqual(matrix["normal_cap_skips_top_cells"], 21)
        self.assertEqual(matrix["normal_cap_top_in_slip_cells"], 0)
        self.assertEqual(
            matrix["nan_stake_puts_capped_top_player_on_slip_cells"], 21
        )
        self.assertEqual(matrix["nan_stake_route_returned_cells"], 21)
        self.assertTrue(matrix["nan_stake_all_skipped_capped_empty"])
        self.assertEqual(matrix["nan_stake_bypass_rate"], 1.0)
        self.assertEqual(
            matrix["by_sport"],
            {"MLB": 4, "NBA": 2, "NCAAB": 4, "NCAAF": 4, "NFL": 4, "NHL": 3},
        )
        self.assertEqual(len(matrix["cells"]), 21)
        for cell in matrix["cells"]:
            self.assertTrue(cell["normal_cap_top_skipped"])
            self.assertFalse(cell["normal_cap_top_in_slip"])
            self.assertTrue(cell["nan_stake_route_returned"])
            self.assertTrue(cell["nan_stake_top_in_slip"])
            self.assertEqual(cell["nan_stake_skipped_capped"], [])
        claim = _claim_map(results)["l42_nan_bypass_21_of_21"]
        self.assertEqual(claim["status"], "reproduced")
        self.assertEqual(claim["recomputed"]["bypass_cells"], 21)

    def test_side_casing_and_missing_side_reproduction(self):
        results = _load_results()
        side = results["lane42_audit"]["reproduction_lane33_router"][
            "side_and_nan_direct"
        ]
        check = {k: v["actual_accept"] for k, v in side["check_leg"].items()}
        self.assertEqual(
            check,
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
        self.assertTrue(all(v["matches"] for v in side["check_leg"].values()))
        route = side["route_level"]
        self.assertTrue(route["lowercase_yes_without_prot"]["route_accepts"])
        self.assertTrue(route["lowercase_yes_without_prot"]["modified_leg_in_slip"])
        self.assertTrue(route["missing_side_without_prot"]["route_accepts"])
        self.assertTrue(route["missing_side_without_prot"]["modified_leg_in_slip"])
        self.assertFalse(route["uppercase_yes_without_prot"]["route_accepts"])
        self.assertTrue(route["uppercase_yes_with_prot"]["route_accepts"])
        direct = side["nan_direct"]
        self.assertTrue(direct["normal_cap_excludes_top"])
        self.assertTrue(direct["normal_cap_skipped_contains_top"])
        self.assertTrue(direct["nan_stake_route_returned"])
        self.assertTrue(direct["nan_stake_top_in_slip"])
        self.assertTrue(direct["nan_stake_skipped_capped_empty"])
        claims = _claim_map(results)
        self.assertEqual(claims["l42_lowercase_side_without_prot_accepted"]["status"], "reproduced")
        self.assertEqual(claims["l42_missing_side_without_prot_accepted"]["status"], "reproduced")

    def test_wrapper_rejects_malformed_stakes_caps_and_ledgers(self):
        results = _load_results()
        wrapper = results["lane42_audit"]["wrapper_audit"]
        stake_probes = wrapper["malformed_stake_probes"]
        self.assertEqual(len(stake_probes), 9)
        self.assertEqual(
            {p["case"] for p in stake_probes},
            {
                "nan",
                "positive_inf",
                "negative_inf",
                "zero",
                "negative",
                "bool_true",
                "bool_false",
                "numeric_string",
                "none",
            },
        )
        self.assertTrue(all(p["rejected"] and p["actual"] == "GuardError" for p in stake_probes))
        self.assertTrue(wrapper["malformed_stakes_all_rejected"])
        self.assertEqual(len(wrapper["invalid_cap_probes"]), 6)
        self.assertTrue(wrapper["invalid_caps_all_rejected"])
        self.assertEqual(len(wrapper["invalid_ledger_probes"]), 6)
        self.assertTrue(wrapper["invalid_ledgers_all_rejected"])

        # Direct wrapper calls confirm the audit is not only reading its own JSON.
        lane33, lane42 = _load_lane_modules()
        pool = lane33.make_pool("NFL")
        top = lane33.route(pool, ladder=100)["legs"][0]["player"]
        for bad_stake in (float("nan"), float("inf"), float("-inf"), 0, -5, True, "5"):
            with self.assertRaises(lane42.GuardError):
                lane42.guarded_route(
                    lane33,
                    pool,
                    ladder=100,
                    ledger={top: lane33.CAP_USD},
                    stake=bad_stake,
                )
        with self.assertRaises(lane42.GuardError):
            lane42.guarded_route(
                lane33,
                pool,
                ladder=100,
                ledger={top: float("nan")},
                stake=5.0,
            )

    def test_wrapper_rejects_side_prot_bypasses(self):
        results = _load_results()
        wrapper = results["lane42_audit"]["wrapper_audit"]
        side_probes = wrapper["side_probes"]
        self.assertEqual(len(side_probes), 7)
        self.assertTrue(all(p["rejected"] and p["actual"] == "GuardError" for p in side_probes))
        self.assertTrue(wrapper["side_bypasses_all_rejected"])
        valid = wrapper["valid_uppercase_yes_prot_outcome"]
        self.assertFalse(valid["rejected"])
        self.assertTrue(valid["returned"])
        claim = _claim_map(results)["l42_wrapper_rejects_side_prot_bypasses"]
        self.assertEqual(claim["status"], "reproduced")

        lane33, lane42 = _load_lane_modules()
        pool = lane33.make_pool("NFL")
        for mutate in ("lowercase", "missing"):
            test_pool = [dict(x) for x in pool]
            if mutate == "lowercase":
                test_pool[0]["side"] = "yes"
            else:
                test_pool[0].pop("side", None)
            test_pool[0]["market"] = "SYN-no-marker"
            with self.assertRaises(lane42.GuardError):
                lane42.guarded_route(lane33, test_pool, ladder=100)

    def test_wrapper_valid_input_parity_21_baseline_and_21_cap(self):
        results = _load_results()
        parity = results["lane42_audit"]["wrapper_audit"]["valid_parity"]
        self.assertEqual(parity["feasible_cells_checked"], 21)
        self.assertEqual(parity["baseline_matches"], 21)
        self.assertEqual(parity["normal_cap_matches"], 21)
        self.assertEqual(parity["normal_cap_top_skipped_cells"], 21)
        self.assertEqual(parity["nan_stake_rejected_cells"], 21)
        self.assertEqual(parity["mismatches"], [])
        self.assertTrue(parity["all_baseline_and_cap_routes_match"])
        claim = _claim_map(results)["l42_wrapper_valid_parity_21_baseline_21_cap"]
        self.assertEqual(claim["status"], "reproduced")
        self.assertEqual(claim["recomputed"]["baseline_matches"], 21)
        self.assertEqual(claim["recomputed"]["normal_cap_matches"], 21)

        lane33, lane42 = _load_lane_modules()
        pool = lane33.make_pool("NFL")
        direct = lane33.route(pool, ladder=100)
        guarded = lane42.guarded_route(lane33, pool, ladder=100)
        self.assertEqual(guarded, direct)

    def test_lane42_claims_all_reproduced_and_saved_summary_matches(self):
        results = _load_results()
        audit = results["lane42_audit"]
        self.assertEqual(audit["disputed_claims"], [])
        self.assertTrue(audit["all_claims_reproduced"])
        self.assertEqual([c["id"] for c in audit["claims"]], list(eng.LANE42_CLAIM_IDS))
        self.assertTrue(all(c["status"] == "reproduced" for c in audit["claims"]))
        saved_l42 = json.loads(
            (eng.outputs_root() / "lane42" / "guard_results.json").read_text()
        )
        self.assertEqual(
            saved_l42["summary"]["nan_stake_bypass_cells"],
            audit["reproduction_lane33_router"]["nan_stake_matrix"][
                "nan_stake_puts_capped_top_player_on_slip_cells"
            ],
        )
        self.assertEqual(saved_l42["summary"]["feasible_cells_tested"], 21)
        self.assertTrue(saved_l42["summary"]["all_fix_probes_passed"])


class TestLane43Audit(unittest.TestCase):
    def test_route_reconstruction_matches_lane33_and_lane43(self):
        results = _load_results()
        recon = results["lane43_audit"]["route_reconstruction"]
        self.assertEqual(recon["independent_routes"], 21)
        self.assertEqual(recon["lane43_saved_routes"], 21)
        self.assertTrue(recon["route_keys_match"])
        self.assertEqual(recon["route_value_mismatches"], [])
        self.assertEqual(recon["max_abs_route_metric_diff"], 0.0)
        self.assertEqual(recon["lane33_route_mismatches"], [])
        self.assertEqual(recon["lane43_saved_lane33_route_mismatches"], [])

    def test_fill_fair_counts_and_exact_penalised_cell_list(self):
        results = _load_results()
        fill = results["lane43_audit"]["fill_fair"]
        self.assertEqual(fill["routed_cells"], 21)
        self.assertEqual(fill["below_floor_penalised"], 11)
        self.assertEqual(fill["below_floor_independent"], 0)
        self.assertEqual(fill["below_floor_penalised_net_basis"], 13)
        expected_pen = sorted(
            [
                "NBA_100x",
                "NBA_250x",
                "NFL_100x",
                "NFL_250x",
                "NFL_500x",
                "NFL_1000x",
                "NHL_100x",
                "NHL_250x",
                "NHL_500x",
                "MLB_500x",
                "MLB_1000x",
            ]
        )
        self.assertEqual(fill["below_floor_penalised_cells"], expected_pen)
        self.assertEqual(fill["below_floor_independent_cells"], [])
        self.assertEqual(len(fill["below_floor_penalised_net_basis_cells"]), 13)
        self.assertTrue(fill["reported_report_penalised_list_match"])
        claims = _claim_map(results)
        self.assertEqual(claims["l43_fill_fair_below_floor_penalised_11_of_21"]["status"], "reproduced")
        self.assertEqual(claims["l43_fill_fair_below_floor_independent_0_of_21"]["status"], "reproduced")
        self.assertEqual(claims["l43_fill_fair_below_floor_net_basis_13_of_21"]["status"], "reproduced")

    def test_20_leg_ev_and_breakeven_context(self):
        results = _load_results()
        fill = results["lane43_audit"]["fill_fair"]
        self.assertAlmostEqual(fill["ev_20_legs_0405"], -0.6229742382727683, places=12)
        self.assertAlmostEqual(fill["ev_20_legs_floor"], -0.4416242382727684, places=12)
        self.assertAlmostEqual(fill["breakeven_fill_fair_20_legs"], 1.07486477233631, places=12)
        self.assertEqual(round(fill["ev_20_legs_0405"], 3), -0.623)
        claim = _claim_map(results)["l43_20_leg_0405_ev_and_floor_context"]
        self.assertEqual(claim["status"], "reproduced")

    def test_all_21_routes_over_16_legs_min19_max35(self):
        results = _load_results()
        gb = results["lane43_audit"]["gb145"]
        self.assertEqual(gb["routes_over_16_legs"], 21)
        self.assertEqual(gb["min_legs"], 19)
        self.assertEqual(gb["max_legs"], 35)
        self.assertEqual(len(gb["n_legs_by_cell"]), 21)
        self.assertTrue(all(n > 16 for n in gb["n_legs_by_cell"].values()))
        self.assertEqual(
            gb["n_legs_by_cell"]["NFL_1000x"], 29
        )
        self.assertEqual(
            gb["n_legs_by_cell"]["NCAAB_1000x"], 35
        )
        claim = _claim_map(results)["l43_all_21_routes_over_16_legs"]
        self.assertEqual(claim["status"], "reproduced")

    def test_all_21_routes_vetoed_by_lane31_for_leg_cap_alone(self):
        results = _load_results()
        gb = results["lane43_audit"]["gb145"]
        self.assertEqual(gb["vetoed"], 21)
        self.assertEqual(gb["vetoed_only_for_leg_cap"], 21)
        self.assertEqual(gb["cut_to_16_passes"], 21)
        self.assertEqual(gb["saved_route_gb145_mismatches"], [])
        self.assertEqual(len(gb["per_route_failed_checks"]), 21)
        self.assertTrue(
            all(failed == ["dabble_leg_cap"] for failed in gb["per_route_failed_checks"].values())
        )
        claim = _claim_map(results)["l43_all_21_routes_vetoed_cla304_leg_cap_only"]
        self.assertEqual(claim["status"], "reproduced")

    def test_joint_floor_location_claim_reproduces(self):
        results = _load_results()
        loc = results["lane43_audit"]["joint_floor_location"]
        src = loc["source_location"]
        self.assertFalse(src["evaluate_gb145_mentions_joint_floor"])
        self.assertTrue(src["booster_sensitivity_mentions_min_joint_hit"])
        self.assertTrue(src["booster_sensitivity_mentions_below_joint_floor"])
        self.assertTrue(src["marginal_leg_effect_mentions_min_joint_hit"])
        self.assertTrue(src["marginal_leg_effect_mentions_joint_hit_below_floor"])
        self.assertEqual(
            loc["lane31_ladders_min_joint_hit"],
            {"100x": 0.008, "250x": 0.004, "500x": 0.002, "1000x": 0.001},
        )
        self.assertEqual(
            loc["joint_floor_times_ladder"],
            {"100x": 0.8, "250x": 1.0, "500x": 1.0, "1000x": 1.0},
        )
        self.assertEqual(loc["tiny_16_decision"]["decision"], "pass")
        self.assertEqual(loc["tiny_16_decision"]["failed_checks"], [])
        self.assertNotIn("joint_floor", " ".join(loc["tiny_16_decision"]["check_ids"]))
        self.assertLess(loc["tiny_16_joint_probability"], 0.001)
        self.assertEqual(loc["tiny_17_decision"]["decision"], "veto")
        self.assertEqual(loc["tiny_17_decision"]["failed_checks"], ["dabble_leg_cap"])
        self.assertTrue(loc["marginal_tiny_stop"]["stop"])
        self.assertEqual(
            loc["marginal_tiny_stop"]["stop_reasons"], ["joint_hit_below_floor"]
        )
        self.assertEqual(loc["booster_probe"]["min_joint_hit"], 0.008)
        self.assertEqual(loc["booster_probe"]["effective_cap_boosters"], 0)
        self.assertTrue(
            all(row["below_joint_floor"] for row in loc["booster_probe"]["sensitivity_rows"])
        )
        claim = _claim_map(results)["l43_joint_floors_in_cla305_not_evaluate_gb145"]
        self.assertEqual(claim["status"], "reproduced")

    def test_lane31_fill_fair_leg_gate_and_no_evaluate_gb145_check(self):
        results = _load_results()
        context = results["lane43_audit"]["lane31_fill_fair_context"]
        probes = context["liquidity_probes"]
        self.assertEqual(probes["0.599"]["decision"], "veto")
        self.assertIn("fill_fair_below_absolute_floor", probes["0.599"]["reasons"])
        self.assertEqual(probes["0.600"]["decision"], "pass")
        self.assertEqual(probes["0.601"]["decision"], "pass")
        self.assertEqual(probes["0.405"]["decision"], "veto")
        self.assertEqual(probes["missing"]["decision"], "pass")
        self.assertFalse(context["evaluate_gb145_mentions_fill_fair"])
        self.assertTrue(context["liquidity_gate_mentions_fill_fair"])
        claim = _claim_map(results)["l43_lane31_fill_fair_leg_gate_and_no_evaluate_gb145_check"]
        self.assertEqual(claim["status"], "reproduced")

    def test_lane33_report_omitted_fill_floor_context(self):
        results = _load_results()
        context = results["lane43_audit"]["lane33_report_context"]
        self.assertFalse(context["mentions_0405"])
        self.assertTrue(context["mentions_not_modelled"])
        self.assertTrue(context["mentions_fill_fair"])
        claim = _claim_map(results)["l43_lane33_report_omitted_fill_floor_context"]
        self.assertEqual(claim["status"], "reproduced")

    def test_lane43_claims_all_reproduced(self):
        results = _load_results()
        audit = results["lane43_audit"]
        self.assertEqual(audit["disputed_claims"], [])
        self.assertTrue(audit["all_claims_reproduced"])
        self.assertEqual([c["id"] for c in audit["claims"]], list(eng.LANE43_CLAIM_IDS))
        self.assertTrue(all(c["status"] == "reproduced" for c in audit["claims"]))


class TestDeliverables(unittest.TestCase):
    def test_deliverables_are_lf_only(self):
        for name in (
            "audit_lane42_lane43.py",
            "test_audit_lane42_lane43.py",
            "audit_results.json",
            "REPORT.md",
        ):
            path = HERE / name
            self.assertTrue(path.exists(), name)
            data = path.read_bytes()
            self.assertNotIn(b"\r", data, name)
            self.assertGreater(len(data), 0, name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
