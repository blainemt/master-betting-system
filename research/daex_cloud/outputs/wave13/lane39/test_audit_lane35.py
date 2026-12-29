"""Deterministic checks for the Lane 39 audit of Lane 35. Synthetic only."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json
import unittest
from datetime import date
from pathlib import Path

import audit_lane35 as audit

HERE = Path(__file__).resolve().parent


class AuditLane35Test(unittest.TestCase):
    def test_small_and_zero_shrinkage(self):
        rate = audit.shrink_rate(8, 10, 0.47, 250)
        self.assertEqual(rate, 0.482692)
        self.assertLess(abs(rate - 0.47), abs(0.8 - 0.47))
        self.assertEqual(audit.shrink_rate(0, 0, 0.47, 250), 0.47)
        effect = audit.map_mlb_effect(round(rate - 0.47, 6))
        self.assertEqual(effect["cs_delta"], 0.012692)
        self.assertEqual(effect["run_shift"], -0.09519)
        self.assertEqual(effect["delta_hit"], 0.001587)
        self.assertLess(effect["run_shift"], 0)
        self.assertGreater(effect["delta_hit"], 0)

    def test_extreme_sample_clips_at_half_point(self):
        rate = audit.shrink_rate(6700, 10000, 0.47, 250)
        delta = round(rate - 0.47, 6)
        effect = audit.map_mlb_effect(delta)
        self.assertEqual(rate, 0.665122)
        self.assertEqual(delta, 0.195122)
        self.assertEqual(effect["run_shift"], -0.3)
        self.assertEqual(effect["k_shift"], 0.15)
        self.assertEqual(effect["delta_hit"], 0.005)
        self.assertEqual(effect["delta_hit_pitcher_k"], 0.005)
        full = audit.map_mlb_effect(0.04)
        self.assertEqual(full["run_shift"], -0.3)
        self.assertEqual(full["delta_hit"], 0.005)
        self.assertEqual(audit.classify_feature(0.005, False, True), "shadow_diagnostic")

    def test_analog_worked_examples(self):
        expected = {
            "NBA": (0.2, 0.015, 0.0024),
            "NFL": (0.118182, 0.008182, 0.001145),
            "NHL": (0.227273, 0.007273, 0.000873),
            "NCAAB": (0.4625, 0.0025, 0.00035),
            "NCAAF": (0.103704, 0.003704, 0.000444),
            "MLB": (0.482692, 0.012692, 0.001587),
        }
        for spec in audit.SPORT_SPECS:
            row = audit.worked_example(spec)
            self.assertEqual(
                (row["shrunk_rate"], row["rate_delta"], row["delta_hit"]),
                expected[spec["sport"]],
            )
            self.assertEqual(row["role"], "shadow_diagnostic")
            self.assertFalse(row["filter_candidate"])
            self.assertFalse(row["veto"])
            self.assertLess(row["ceiling"], 0.01)
        self.assertNotEqual(
            audit.worked_example(audit.SPORT_SPECS[0])["shrunk_rate"],
            audit.worked_example(audit.SPORT_SPECS[3])["shrunk_rate"],
        )
        self.assertNotEqual(audit.SPORT_SPECS[0]["event"], audit.SPORT_SPECS[3]["event"])

    def test_ceilings_sit_below_filter_floor(self):
        ceilings = {spec["sport"]: spec["ceiling"] for spec in audit.SPORT_SPECS}
        self.assertEqual(
            ceilings,
            {"NBA": 0.008, "NFL": 0.007, "NHL": 0.006, "NCAAB": 0.007, "NCAAF": 0.006, "MLB": 0.005},
        )
        self.assertTrue(all(value < audit.FILTER_FLOOR for value in ceilings.values()))
        with self.assertRaises(ValueError):
            audit.map_analog_effect(0.05, 0.01)
        self.assertEqual(audit.map_analog_effect(0.05, 0.008), 0.008)
        self.assertEqual(audit.map_analog_effect(-0.05, 0.008), -0.008)

    def test_walk_forward_pre_holdout_metrics(self):
        days = audit.recompute_walk_forward()
        summary = audit.summarize_walk(days)
        self.assertEqual(len(days), 26)
        self.assertEqual(days[0]["date"], "2026-12-01")
        self.assertEqual(days[-1]["date"], "2026-12-26")
        self.assertTrue(all(day["window"] == "ok" for day in days))
        self.assertTrue(all(day["date"] <= "2026-12-26" for day in days))
        self.assertEqual(summary["max_abs_delta_hit"], 0.004219)
        self.assertEqual(summary["mean_delta_hit"], 0.000273)
        self.assertEqual(summary["positive_days"], 13)
        self.assertEqual(summary["nonpositive_days"], 13)
        self.assertEqual(summary["filter_candidate_count"], 0)
        self.assertEqual(summary["veto_count"], 0)
        self.assertEqual(summary["leaked_days"], 0)
        self.assertEqual(days[0]["delta_hit"], -0.000937)
        self.assertEqual(days[0]["k"], 12)
        self.assertEqual(days[0]["n"], 30)

    def test_lattice_does_not_separate_hits(self):
        summary = audit.summarize_walk(audit.recompute_walk_forward())
        self.assertEqual(summary["max_u"], 0.94)
        self.assertLess(summary["max_u"], summary["quote"])
        self.assertEqual(summary["hit_rate_positive_delta"], 1.0)
        self.assertEqual(summary["hit_rate_nonpositive_delta"], 1.0)
        self.assertEqual(summary["days_hit_changed_vs_quote"], 0)
        self.assertFalse(summary["lattice_separates_hits"])

    def test_holdout_window_is_not_scored(self):
        self.assertEqual(audit.window_status(date(2026, 12, 26)), "ok")
        self.assertEqual(audit.window_status(date(2026, 12, 27)), "after_synthetic_cutoff")
        self.assertEqual(audit.window_status(date(2026, 12, 28)), "holdout_window")
        self.assertEqual(audit.window_status(date(2027, 2, 25)), "holdout_window")
        self.assertEqual(audit.window_status(date(2027, 2, 26)), "not_pre_holdout")
        self.assertEqual(audit.window_status(audit.parse_eastern_date("2026-12-27T04:30:00Z")), "ok")
        self.assertEqual(
            audit.window_status(audit.parse_eastern_date("2026-12-27T05:00:00Z")),
            "after_synthetic_cutoff",
        )
        plan = audit.preregistered_oos_plan()
        self.assertEqual(plan["status"], "not_executed")
        self.assertNotIn("scored_log_loss", plan)

    def test_shadow_role_never_vetoes(self):
        self.assertEqual(audit.classify_feature(0.02, True, False), "candidate_filter")
        self.assertEqual(audit.classify_feature(0.02, False, False), "shadow_diagnostic")
        self.assertEqual(audit.classify_feature(0.02, 1, False), "shadow_diagnostic")
        self.assertEqual(audit.classify_feature(0.02, True, True), "shadow_diagnostic")
        self.assertEqual(audit.classify_feature(0.009, True, False), "shadow_diagnostic")
        for spec in audit.SPORT_SPECS:
            row = audit.worked_example(spec)
            self.assertEqual(row["role"], "shadow_diagnostic")
            self.assertFalse(row["veto"])

    def test_swings_zones_and_non_core(self):
        shares = audit.shrunk_shares([10, 3, 0, 1], audit.ZONE_PRIORS, audit.ZONE_KAPPA)
        self.assertEqual(len(shares), 4)
        self.assertEqual(round(sum(shares), 6), 1.0)
        empty = audit.shrunk_shares([0, 0, 0, 0], audit.ZONE_PRIORS, audit.ZONE_KAPPA)
        self.assertEqual(round(sum(empty), 6), 1.0)
        results = audit.build_audit_results()
        behaviors = results["behaviors"]
        self.assertEqual(behaviors["mixed_trials"], 2)
        self.assertEqual(behaviors["non_core_rejected"], ["soccer", "tennis", "UFC", "EPL"])
        self.assertFalse(behaviors["holdout_scored"])
        self.assertFalse(behaviors["veto_on_rejected_holdout"])
        self.assertEqual(behaviors["holdout_as_of_reason"], "as_of_holdout_window")

    def test_published_walk_matches_independent_dgp(self):
        results = audit.build_audit_results()
        finding = {row["id"]: row for row in results["findings"]}
        self.assertEqual(finding["walk_forward_day_match"]["status"], "reproduced")
        self.assertEqual(finding["walk_forward_day_match"]["lane35"], 26)
        self.assertEqual(finding["matrix_matches_builder"]["status"], "reproduced")
        self.assertEqual(results["summary"]["disputed"], 0)
        self.assertEqual(results["summary"]["verdict"], "reproduced")
        self.assertGreaterEqual(results["summary"]["reproduced"], 12)
        self.assertEqual(results["disputes"], [])

    def test_slip_and_rung_guards_match_lane35(self):
        results = audit.build_audit_results()
        finding = {row["id"]: row for row in results["findings"]}
        for finding_id in (
            "exposure_switches_player",
            "exposure_no_substitute",
            "tighter_rung_refused",
            "dabble_sixteen",
            "prot_marker",
            "stakes_are_dollars",
            "swings_out_of_denominator",
            "ncaaf_targeting_excluded",
            "nfl_roughing_not_primary",
            "unassigned_no_veto",
            "low_history_still_returned",
        ):
            self.assertEqual(finding[finding_id]["status"], "reproduced", finding_id)
            self.assertEqual(finding[finding_id]["lane35"], finding[finding_id]["recomputed"])

    def test_lane35_bytes_unchanged(self):
        for name, (digest, size) in audit.FROZEN.items():
            current = audit.file_fingerprint(audit.LANE35 / name)
            self.assertEqual(current["sha256"], digest)
            self.assertEqual(current["bytes"], size)
            self.assertEqual(current["cr"], 0)
        self.assertFalse((audit.LANE35 / "__pycache__").exists())

    def test_audit_results_file_matches_builder(self):
        path = HERE / "audit_results.json"
        text = path.read_text(encoding="utf-8")
        self.assertEqual(text, audit.dump_json(audit.build_audit_results()))
        self.assertTrue(text.endswith("\n"))
        self.assertNotIn("\r", text)
        payload = json.loads(text)
        self.assertTrue(payload["synthetic"])
        self.assertTrue(payload["research_only"])
        self.assertFalse(payload["place_bets"])
        self.assertEqual(payload["claim"], "no_real_out_of_sample_edge")
        self.assertEqual(payload["recomputed"]["walk_forward"]["max_abs_delta_hit"], 0.004219)
        self.assertEqual(payload["recomputed"]["extreme"]["delta_hit"], 0.005)

    def test_report_documents_split_and_plan(self):
        text = (HERE / "REPORT.md").read_text(encoding="utf-8")
        self.assertNotIn("\r", text)
        for phrase in (
            "CLA-589",
            "Reproduced",
            "Disputed",
            "Verified",
            "Hypothesized",
            "Preregistered",
            "not_executed",
            "shadow_diagnostic",
            "0.482692",
            "0.665122",
            "0.004219",
            "0.000273",
            "2026-12-01",
            "2026-12-26",
            "2026-12-28",
            "2027-02-25",
            "*PROT",
            "synthetic",
        ):
            self.assertIn(phrase, text)
        self.assertIn("none", text.lower())

    def test_preregistered_plan_gates_stay_closed(self):
        plan = audit.preregistered_oos_plan()
        gates = plan["promote_to_candidate_filter_if"]
        self.assertEqual(plan["status"], "not_executed")
        self.assertEqual(gates["log_loss_improvement_per_leg_min"], 0.002)
        self.assertEqual(gates["improvement_positive_in_each_of_last_n_weeks"], 4)
        self.assertEqual(gates["min_officials_with_n_eff_gte_kappa"], 30)
        self.assertEqual(plan["holdout_start"], "2026-12-28")
        self.assertEqual(plan["holdout_end"], "2027-02-25")
        self.assertIn("hard_never_veto", plan["mlb_extra_lock"])
        results = audit.build_audit_results()
        self.assertEqual(results["preregistered_oos_plan"]["status"], "not_executed")
        self.assertFalse(results["behaviors"]["holdout_scored"])

    def test_core_six_only_and_outputs_are_local(self):
        self.assertEqual(audit.CORE_SPORTS, ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"))
        self.assertEqual(audit.OUT.name, "lane39")
        source = (HERE / "audit_lane35.py").read_text(encoding="utf-8")
        for banned in ("master.db", "pm.db", "snapshots.db", "odds_hist.db", "sqlite3", "8787"):
            self.assertNotIn(banned, source)
        self.assertNotIn("import lane31", source)
        self.assertNotIn("combo_and_mlb_hook", source)
