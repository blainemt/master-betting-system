"""Deterministic unit tests for Lane 40 audit of Lane 36 deliverables."""

from __future__ import annotations

import json
import math
import os
import sys
import unittest

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import audit_lane36 as al


def assert_metric_matches(testcase, reported, recomputed, key, sport):
    testcase.assertIn(key, reported)
    testcase.assertIn(key, recomputed)
    if isinstance(reported[key], bool):
        testcase.assertEqual(reported[key], recomputed[key], f"{sport} {key}")
    else:
        testcase.assertLessEqual(
            abs(float(reported[key]) - float(recomputed[key])),
            1e-6,
            f"{sport} {key}",
        )


class TestIndependentMath(unittest.TestCase):
    def test_independent_leg_and_combo_multipliers(self):
        self.assertAlmostEqual(al.audit_leg_multiplier(0.6, 1.05), 1.0 / 0.63)
        combo = al.audit_combo_multiplier([0.6, 0.7], [1.05, 0.98])
        self.assertAlmostEqual(
            combo, (1.0 / (0.6 * 1.05)) * (1.0 / (0.7 * 0.98))
        )
        with self.assertRaises(al.AuditError):
            al.audit_leg_multiplier(0.0, 1.0)
        with self.assertRaises(al.AuditError):
            al.audit_leg_multiplier(0.6, -1.0)
        with self.assertRaises(al.AuditError):
            al.audit_combo_multiplier([0.6], [1.0, 1.1])

    def test_independent_joint_probability_and_delta_marginal_exact(self):
        self.assertAlmostEqual(al.audit_joint_prob([0.6, 0.65, 0.58]), 0.6 * 0.65 * 0.58)
        base_p = [0.6, 0.65]
        base_s = [1.02, 0.98]
        add_p = 0.58
        add_s = 0.97
        out = al.audit_marginal(base_p, base_s, add_p, add_s, stake=10.0)
        base_mult = al.audit_combo_multiplier(base_p, base_s)
        add_mult = al.audit_leg_multiplier(add_p, add_s)
        base_hit = 0.6 * 0.65
        combo_hit = base_hit * add_p
        self.assertAlmostEqual(out["delta_multiplier"], base_mult * (add_mult - 1.0))
        self.assertAlmostEqual(out["delta_joint_hit_prob"], base_hit * (add_p - 1.0))
        base_ev = base_hit * base_mult - 1.0
        combo_ev = combo_hit * base_mult * add_mult - 1.0
        self.assertAlmostEqual(out["delta_ev_per_dollar"], combo_ev - base_ev)
        self.assertAlmostEqual(out["delta_ev_dollars"], (combo_ev - base_ev) * 10.0)
        self.assertAlmostEqual(out["base_break_even_prob"], 1.0 / base_mult)
        self.assertAlmostEqual(out["combo_break_even_prob"], 1.0 / (base_mult * add_mult))
        self.assertAlmostEqual(out["combo_calibration_edge"], combo_hit - 1.0 / (base_mult * add_mult))
        self.assertTrue(out["add_decision"])

    def test_delta_ev_threshold_and_boundary_tolerance(self):
        base_p = [0.55, 0.60]
        base_s = [1.02, 0.98]
        fair = al.audit_marginal(base_p, base_s, 0.50, 1.0, stake=10.0)
        self.assertAlmostEqual(fair["delta_ev_per_dollar"], 0.0, places=12)
        self.assertFalse(fair["add_decision"])
        better = al.audit_marginal(base_p, base_s, 0.50, 0.99, stake=10.0)
        self.assertGreater(better["delta_ev_per_dollar"], 0.0)
        self.assertTrue(better["add_decision"])
        worse = al.audit_marginal(base_p, base_s, 0.50, 1.01, stake=10.0)
        self.assertLess(worse["delta_ev_per_dollar"], 0.0)
        self.assertFalse(worse["add_decision"])

    def test_independent_quote_band_sensitivity(self):
        base_p = [0.6, 0.65]
        base_s = [1.02, 0.98]
        fav = al.audit_quote_band(base_p, base_s, 0.58, 0.90, 0.98)
        self.assertTrue(fav["add_decision_at_low_shade"])
        self.assertTrue(fav["add_decision_at_mid_shade"])
        self.assertTrue(fav["add_decision_at_high_shade"])
        self.assertFalse(fav["decision_flips_within_band"])
        unfav = al.audit_quote_band(base_p, base_s, 0.58, 1.02, 1.10)
        self.assertFalse(unfav["decision_flips_within_band"])
        straddle = al.audit_quote_band(base_p, base_s, 0.58, 0.96, 1.08)
        self.assertTrue(straddle["add_decision_at_low_shade"])
        self.assertFalse(straddle["add_decision_at_mid_shade"])
        self.assertFalse(straddle["add_decision_at_high_shade"])
        self.assertTrue(straddle["decision_flips_within_band"])
        boundary = al.audit_quote_band(base_p, base_s, 0.58, 1.0, 1.10)
        self.assertFalse(boundary["add_decision_at_low_shade"])
        self.assertFalse(boundary["decision_flips_within_band"])
        with self.assertRaises(al.AuditError):
            al.audit_quote_band(base_p, base_s, 0.58, 1.2, 1.1)

    def test_independent_core_six_and_synthetic_date_rules(self):
        for sport in ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"):
            self.assertEqual(al.validate_sport(sport), sport)
        for bad in ("SOCCER", "TENNIS", "UFC", "MMA", "BOXING"):
            with self.assertRaises(al.AuditError):
                al.validate_sport(bad)
        self.assertTrue(al.audit_synthetic_date_ok("2025-11-01"))
        self.assertTrue(al.audit_synthetic_date_ok("2026-12-26"))
        for bad in (
            "2025-10-31",
            "2026-12-27",
            "2026-12-28",
            "2027-01-15",
            "2027-02-25",
            "2027-02-26",
        ):
            self.assertFalse(al.audit_synthetic_date_ok(bad))
        with self.assertRaises(al.AuditError):
            al.parse_iso_date("2026/12/26")


class TestIndependentGuards(unittest.TestCase):
    def test_independent_kalshi_guard_accept_and_reject(self):
        good = [
            {"market_type": "player_prop", "side": "YES", "ticker": "SYN-NBA-P1*PROT"},
            {"market_type": "team", "side": "NO", "ticker": "SYN-NBA-TEAM"},
        ]
        self.assertTrue(al.audit_kalshi_kalshi_guard(good, True, 10.0)["valid"])
        self.assertTrue(
            al.audit_kalshi_kalshi_guard(good, True, {"amount": 10, "currency": "USD"})[
                "valid"
            ]
        )
        missing = [
            {"market_type": "player_prop", "side": "YES", "ticker": "SYN-NBA-P1"}
        ]
        self.assertFalse(al.audit_kalshi_kalshi_guard(missing, True, 10.0)["valid"])
        self.assertFalse(al.audit_kalshi_kalshi_guard(good, False, 10.0)["valid"])
        for stake in (
            0,
            -1,
            True,
            "10 USD",
            {"amount": 10, "currency": "contracts"},
            {"amount": 10, "unit": "shares"},
            {"amount": 10, "unit": "percent"},
            {"amount": 10, "currency": "USD", "contracts": 10},
        ):
            self.assertFalse(al.audit_kalshi_kalshi_guard(good, True, stake)["valid"])

    def test_independent_dabble_guard_accept_and_reject(self):
        good = [{"event_id": f"E{i}", "independence_flag": True} for i in range(16)]
        self.assertTrue(al.audit_dabble_guard(good)["valid"])
        self.assertFalse(al.audit_dabble_guard(good[:15])["valid"])
        self.assertFalse(
            al.audit_dabble_guard(good + [{"event_id": "E16", "independence_flag": True}])[
                "valid"
            ]
        )
        missing = [{"event_id": f"E{i}"} for i in range(16)]
        self.assertFalse(al.audit_dabble_guard(missing)["valid"])
        false_flag = [dict(x) for x in good]
        false_flag[5]["independence_flag"] = False
        self.assertFalse(al.audit_dabble_guard(false_flag)["valid"])
        duplicate = [
            {"event_id": f"E{i % 15}", "independence_flag": True} for i in range(16)
        ]
        self.assertFalse(al.audit_dabble_guard(duplicate)["valid"])
        same_event = [{"event_id": "E1", "independence_flag": True} for _ in range(16)]
        self.assertFalse(al.audit_dabble_guard(same_event)["valid"])


class TestSubjectAndFullAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = al.run_audit(write_json=False)
        cls.reported = al.load_reported_rows()

    def test_reported_csv_parse_six_rows_and_columns(self):
        self.assertEqual(list(self.reported.keys()), list(al.CORE_SPORTS))
        first = self.reported["NBA"]
        self.assertEqual(len(first), 57)
        self.assertTrue(first["synthetic_only"])
        self.assertEqual(first["n_books"], 1000)
        self.assertEqual(first["kalshi_base_legs"], 4)
        self.assertEqual(first["kalshi_combo_legs"], 5)
        self.assertEqual(first["dabble_base_legs"], 15)
        self.assertEqual(first["dabble_combo_legs"], 16)
        self.assertEqual(first["stake_dollars"], 10.0)
        for sport in al.CORE_SPORTS:
            self.assertTrue(self.reported[sport]["synthetic_only"])
        bands = {self.reported[s]["quote_band_lo"] for s in al.CORE_SPORTS}
        self.assertEqual(len(bands), 6)

    def test_subject_config_matches_csv(self):
        cfg = al.subject_config_audit()
        self.assertEqual(cfg["MASTER_SEED"], 360581)
        self.assertEqual(cfg["N_BOOKS_DEFAULT"], 1000)
        self.assertEqual(cfg["STAKE_DOLLARS"], 10.0)
        self.assertEqual(cfg["KALSHI_BASE_LEGS"], 4)
        self.assertEqual(cfg["DABBLE_BASE_LEGS"], 15)
        self.assertEqual(cfg["DABBLE_EXACT_LEGS"], 16)
        for sport in al.CORE_SPORTS:
            rep = self.reported[sport]
            sc = cfg["SPORT_CONFIGS"][sport]
            self.assertAlmostEqual(sc["p_band"][0], rep["p_band_lo"], places=12)
            self.assertAlmostEqual(sc["p_band"][1], rep["p_band_hi"], places=12)
            self.assertAlmostEqual(sc["quote_band"][0], rep["quote_band_lo"], places=12)
            self.assertAlmostEqual(sc["quote_band"][1], rep["quote_band_hi"], places=12)
            self.assertEqual(sc["base_legs"], rep["kalshi_base_legs"])

    def test_subject_guard_probes_accept_valid_and_reject_bad(self):
        probes = al._probe_subject_guards()
        self.assertTrue(probes["kalshi"]["valid_case_accepted"])
        for key, value in probes["kalshi"].items():
            if isinstance(value, dict):
                self.assertTrue(value["ok"], key)
                self.assertTrue(value["rejected"], key)
                self.assertEqual(value["error_type"], "ComboRuleError")
        self.assertTrue(probes["dabble"]["valid_case_accepted"])
        for key, value in probes["dabble"].items():
            if isinstance(value, dict):
                self.assertTrue(value["ok"], key)
                self.assertTrue(value["rejected"], key)
                self.assertEqual(value["error_type"], "DabbleRuleError")
        for required in (
            "missing_star_prot",
            "protected_picks_disabled",
            "stake_contracts",
            "stake_shares",
            "stake_percent",
        ):
            self.assertIn(required, probes["kalshi"])
        for required in (
            "15_legs",
            "17_legs",
            "missing_independence_flag",
            "false_independence_flag",
            "duplicate_event",
        ):
            self.assertIn(required, probes["dabble"])

    def test_subject_rule_checks_dates_holdout_and_stdlib(self):
        rules = al._subject_rule_checks()
        self.assertTrue(rules["core_six_matches"])
        self.assertEqual(rules["core_sports"], list(al.CORE_SPORTS))
        self.assertTrue(all(rules["non_core_rejections"].values()))
        self.assertTrue(all(v["match"] for v in rules["date_checks"].values()))
        for name in (
            "accept_2025_11_01",
            "accept_2026_12_26",
            "reject_2026_12_27",
            "reject_2026_12_28",
            "reject_2027_01_15",
            "reject_2027_02_25",
        ):
            self.assertIn(name, rules["date_checks"])
        self.assertEqual(rules["unexpected_imports"], [])
        self.assertEqual(rules["forbidden_db_or_network_imports"], [])
        self.assertIn("not_applicable", rules["ceiling_rung_exposure_cap_rule"])

    def test_full_audit_reproduces_all_csv_fields(self):
        self.assertEqual(self.audit["status"], "reproduced")
        self.assertEqual(self.audit["disputes"], [])
        summary = self.audit["summary"]
        self.assertEqual(summary["sports_audited"], list(al.CORE_SPORTS))
        self.assertEqual(summary["kalshi_books_audited"], 6000)
        self.assertEqual(summary["dabble16_slips_audited"], 6000)
        self.assertEqual(summary["fields_compared"], 342)
        self.assertEqual(summary["fields_matched"], 342)
        self.assertEqual(summary["disputed_fields_count"], 0)
        self.assertLess(summary["max_abs_diff_vs_csv"], 1e-6)
        self.assertTrue(summary["subject_files_unchanged"])
        self.assertTrue(self.audit["all_metrics_synthetic"])

    def test_required_kalshi_metrics_match_reported_for_all_sports(self):
        for sport in al.CORE_SPORTS:
            entry = self.audit["kalshi"][sport]
            self.assertTrue(entry["match"], sport)
            rep = entry["reported"]
            rec = entry["recomputed"]
            for key in (
                "delta_multiplier",
                "delta_joint_hit_prob",
                "delta_ev_dollars",
                "add_rate",
                "quote_band_low_add_rate",
                "quote_band_mid_add_rate",
                "quote_band_high_add_rate",
                "quote_band_flip_rate",
                "decision_changes_with_quote_band",
                "mean_delta_ev_at_band_low",
                "mean_delta_ev_at_band_mid",
                "mean_delta_ev_at_band_high",
                "combo_calibration_edge",
            ):
                assert_metric_matches(self, rep, rec, key, sport)
            self.assertEqual(entry["guards"]["books_checked"], 1000)
            self.assertEqual(entry["guards"]["books_valid"], 1000)
            self.assertEqual(entry["fields_compared"], 57)
            self.assertEqual(entry["fields_matched"], 57)

    def test_required_dabble16_metrics_match_reported_for_all_sports(self):
        for sport in al.CORE_SPORTS:
            entry = self.audit["dabble16"][sport]
            self.assertTrue(entry["match"], sport)
            rep = entry["reported"]
            rec = entry["recomputed"]
            for key in (
                "delta_multiplier",
                "delta_joint_hit_prob",
                "delta_ev_dollars",
                "add_rate",
                "quote_band_low_add_rate",
                "quote_band_high_add_rate",
                "quote_band_flip_rate",
                "decision_changes_with_quote_band",
                "combo_calibration_edge",
            ):
                assert_metric_matches(self, rep, rec, key, sport)
            self.assertEqual(entry["guards"]["slips_checked"], 1000)
            self.assertEqual(entry["guards"]["slips_valid"], 1000)
            self.assertEqual(entry["fields_compared"], 57)
            self.assertEqual(entry["fields_matched"], 57)
            self.assertLess(entry["recomputed_extra"]["combo_calibrated_hit_prob"], 0.01)
            self.assertGreater(entry["recomputed_extra"]["base_multiplier"], 100)

    def test_known_quantitative_reproduction_values(self):
        nba = self.audit["kalshi"]["NBA"]["recomputed"]
        mlb = self.audit["kalshi"]["MLB"]["recomputed"]
        self.assertAlmostEqual(nba["delta_multiplier"], 4.664137, places=6)
        self.assertAlmostEqual(nba["delta_joint_hit_prob"], -0.062383, places=6)
        self.assertAlmostEqual(nba["delta_ev_dollars"], 0.812448, places=6)
        self.assertEqual(nba["add_rate"], 1.0)
        self.assertAlmostEqual(mlb["delta_multiplier"], 2.252110, places=6)
        self.assertAlmostEqual(mlb["delta_joint_hit_prob"], -0.055995, places=6)
        self.assertAlmostEqual(mlb["delta_ev_dollars"], -0.607504, places=6)
        self.assertEqual(mlb["add_rate"], 0.0)
        self.assertFalse(nba["decision_changes_with_quote_band"])
        self.assertTrue(
            self.audit["kalshi"]["NFL"]["recomputed"]["decision_changes_with_quote_band"]
        )
        dabble_nhl = self.audit["dabble16"]["NHL"]["recomputed"]
        self.assertAlmostEqual(dabble_nhl["delta_multiplier"], 1817.150221, places=5)
        self.assertAlmostEqual(dabble_nhl["delta_ev_dollars"], -0.191810, places=6)

    def test_guard_audit_totals_and_probes(self):
        ga = self.audit["guard_audit"]
        self.assertTrue(ga["all_guard_checks_passed"])
        self.assertEqual(ga["kalshi_generated_books_checked"], 6000)
        self.assertEqual(ga["kalshi_generated_books_valid"], 6000)
        self.assertEqual(ga["kalshi_generated_guard_rate"], 1.0)
        self.assertEqual(ga["dabble_generated_slips_checked"], 6000)
        self.assertEqual(ga["dabble_generated_slips_valid"], 6000)
        self.assertEqual(ga["dabble_generated_guard_rate"], 1.0)
        self.assertTrue(ga["kalshi_probe_all_ok"])
        self.assertTrue(ga["dabble_probe_all_ok"])
        self.assertEqual(ga["kalshi_subject_probes"]["missing_star_prot"]["error_type"], "ComboRuleError")
        self.assertEqual(ga["dabble_subject_probes"]["15_legs"]["error_type"], "DabbleRuleError")

    def test_rule_checks_and_config_in_full_audit(self):
        rules = self.audit["rule_checks"]
        self.assertTrue(rules["all_rule_checks_passed"])
        self.assertEqual(rules["config_issues"], [])
        self.assertTrue(all(v["match"] for v in rules["date_checks"].values()))
        self.assertTrue(all(rules["non_core_rejections"].values()))
        self.assertEqual(rules["forbidden_db_or_network_imports"], [])
        self.assertEqual(rules["unexpected_imports"], [])

    def test_committed_audit_results_json_matches_fresh_audit(self):
        self.assertTrue(os.path.exists(al.RESULTS_PATH))
        with open(al.RESULTS_PATH, "r", encoding="utf-8") as fh:
            loaded = json.load(fh)
        self.assertEqual(loaded["lane"], "lane40")
        self.assertEqual(loaded["audit_of"], "outputs/lane36")
        self.assertEqual(loaded["status"], "reproduced")
        self.assertTrue(loaded["all_metrics_synthetic"])
        self.assertEqual(loaded["summary"], self.audit["summary"])
        self.assertEqual(loaded["disputes"], [])
        self.assertEqual(loaded["guard_audit"]["all_guard_checks_passed"], True)
        self.assertEqual(loaded["rule_checks"]["all_rule_checks_passed"], True)
        self.assertTrue(loaded["rule_checks"]["ceiling_rung_exposure_cap_rule"].startswith("not_applicable"))

    def test_lane36_files_unchanged_and_no_pycache_created(self):
        current_hashes = al.subject_file_hashes()
        self.assertEqual(current_hashes, self.audit["subject_files_sha256"])
        for name, digest in current_hashes.items():
            self.assertEqual(len(digest), 64, name)
        self.assertFalse(os.path.exists(os.path.join(al.SUBJECT_DIR, "__pycache__")))
        with open(al.RESULTS_PATH, "rb") as fh:
            raw = fh.read()
        self.assertNotIn(b"\r", raw)


if __name__ == "__main__":
    unittest.main()
