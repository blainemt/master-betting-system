#!/usr/bin/env python3
"""Deterministic tests for Lane 83 independent audit of the Lane 81 side-first role gate."""
from __future__ import annotations

import csv
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_lane81 as audit  # noqa: E402


def base_over():
    # index 2 -> pass template with OVER/YES lower alt, *PROT, >=25 minutes
    return audit._base_case("T_OVER", "pass", "NBA", 2)


def base_under():
    # index 1 -> pass template with UNDER/NO higher alt
    return audit._base_case("T_UNDER", "pass", "NBA", 1)


class TestLane83Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.summary = audit.run_audit()

    def test_core_six_only(self):
        self.assertEqual(audit.CORE6, ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"))
        for sport in audit.CORE6:
            c = audit._base_case(f"T_{sport}", "pass", sport, 2)
            r = audit.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_PASS", (sport, r))
        for bad in ("Soccer", "Tennis", "UFC", "SOCCER", "MLB2", ""):
            c = audit._base_case("T_BAD", "pass", "NBA", 2)
            c["sport"] = bad
            r = audit.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT")
            self.assertIn("REJECT_NON_CORE_SPORT", r["reasons"])

    def test_total_counts_match_lane81_claims(self):
        self.assertEqual(len(audit.build_cases()), 177)
        self.assertEqual(self.summary["total_cases"], 177)
        self.assertEqual(self.summary["paper_pass"], 12)
        self.assertEqual(self.summary["paper_reject"], 165)
        self.assertEqual(self.summary["insecure_role_cases"], 54)
        self.assertEqual(self.summary["insecure_role_rejected"], 54)
        self.assertEqual(self.summary["against_lean_cases"], 12)
        self.assertEqual(self.summary["against_lean_rejected"], 12)
        self.assertEqual(self.summary["category_counts"]["pass"], 12)
        self.assertEqual(self.summary["category_counts"]["insecure_role"], 54)
        self.assertEqual(self.summary["category_counts"]["against_lean"], 12)
        self.assertTrue(self.summary["all_expected_outcomes_matched"])
        self.assertEqual(audit.determine_verdict(self.summary), "REPRODUCED")

    def test_all_54_insecure_role_cases_rejected(self):
        role_rows = [r for r in self.rows if r["category"] == "insecure_role"]
        self.assertEqual(len(role_rows), 54)
        self.assertTrue(all(r["actual_status"] == "PAPER_REJECT" for r in role_rows))
        self.assertTrue(all(r["reasons"] for r in role_rows))

    def test_projected_minutes_threshold(self):
        c = base_over()
        c["starter_equivalent"] = False
        c["projected_minutes"] = 25.0
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS")
        c["projected_minutes"] = 24.999
        r = audit.evaluate_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("REJECT_INSECURE_ROLE", r["reasons"])
        c["projected_minutes"] = 24.0
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_REJECT")

    def test_starter_equivalent_requires_no_restriction(self):
        c = base_over()
        c["projected_minutes"] = 20.0
        c["starter_equivalent"] = True
        c["minutes_restriction"] = False
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS")
        c["minutes_restriction"] = True
        r = audit.evaluate_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("REJECT_INSECURE_ROLE", r["reasons"])
        c["starter_equivalent"] = False
        c["minutes_restriction"] = False
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_REJECT")

    def test_missing_projected_minutes_rejected(self):
        c = base_over()
        c["projected_minutes"] = None
        r = audit.evaluate_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("REJECT_NO_PROJECTED_MINUTES", r["reasons"])
        c["projected_minutes"] = float("nan")
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_REJECT")

    def test_low_blowout_bench_risk_required(self):
        c = base_over()
        for ok in (False, "low", "LOW"):
            c["blowout_bench_risk"] = ok
            self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS", ok)
        for bad in (True, "high", "medium", None, ""):
            c["blowout_bench_risk"] = bad
            r = audit.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("REJECT_INSECURE_ROLE_BLOWOUT", r["reasons"])

    def test_injury_status_vetoes(self):
        for status in ("Out", "Doubtful", "Questionable", "GTD", "DTD", "out", "dtd",
                       "Game-Time Decision", "Day-To-Day", " day-to-day "):
            c = base_over()
            c["injury_status"] = status
            r = audit.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", status)
            self.assertIn("REJECT_INJURY_STATUS", r["reasons"])
        for ok in ("Available", "Probable", "Healthy", "None", None, ""):
            c = base_over()
            c["injury_status"] = ok
            self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS", ok)

    def test_just_traded_rejected(self):
        c = base_over()
        c["just_traded"] = True
        r = audit.evaluate_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("REJECT_JUST_TRADED", r["reasons"])
        c["just_traded"] = False
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS")

    def test_side_first_direction_all_four_cases(self):
        # OVER -> YES lower alt
        c = base_over()
        c["lean"], c["side"], c["prot_tag"], c["alt_line"] = "OVER", "YES", "*PROT", 19.5
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS")
        c["alt_line"] = 20.5
        self.assertIn("REJECT_AGAINST_LEAN", audit.evaluate_case(c)["reasons"])
        c["alt_line"] = 21.5
        self.assertIn("REJECT_AGAINST_LEAN", audit.evaluate_case(c)["reasons"])
        c["lean"], c["side"], c["prot_tag"], c["alt_line"] = "OVER", "NO", None, 19.5
        self.assertIn("REJECT_AGAINST_LEAN", audit.evaluate_case(c)["reasons"])
        # UNDER -> NO higher alt
        c = base_under()
        c["lean"], c["side"], c["prot_tag"], c["alt_line"] = "UNDER", "NO", None, 21.5
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS")
        c["alt_line"] = 20.5
        self.assertIn("REJECT_AGAINST_LEAN", audit.evaluate_case(c)["reasons"])
        c["alt_line"] = 19.5
        self.assertIn("REJECT_AGAINST_LEAN", audit.evaluate_case(c)["reasons"])
        c["lean"], c["side"], c["prot_tag"], c["alt_line"] = "UNDER", "YES", "*PROT", 21.5
        self.assertIn("REJECT_AGAINST_LEAN", audit.evaluate_case(c)["reasons"])

    def test_all_12_against_lean_cases_rejected(self):
        rows = [r for r in self.rows if r["category"] == "against_lean"]
        self.assertEqual(len(rows), 12)
        self.assertTrue(all(r["actual_status"] == "PAPER_REJECT" for r in rows))
        self.assertTrue(all("REJECT_AGAINST_LEAN" in r["reasons"] for r in rows))

    def test_model_p_present_threshold_and_ask(self):
        c = base_over()
        for bad in (None, float("nan"), float("inf"), True, "0.90"):
            c["model_p"] = bad
            r = audit.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("REJECT_MODEL_P_MISSING", r["reasons"])
        c = base_over()
        c["model_p"], c["ask"] = 0.849, 0.80
        r = audit.evaluate_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("REJECT_MODEL_P_LOW", r["reasons"])
        c["model_p"], c["ask"] = 0.85, 0.85
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS")
        c["model_p"], c["ask"] = 0.90, 0.91
        r = audit.evaluate_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("REJECT_MODEL_P_BELOW_ASK", r["reasons"])

    def test_exact_prot_on_yes_only(self):
        c = base_over()
        for ok in ("*PROT",):
            c["prot_tag"] = ok
            self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS")
        for bad in (None, "", "*prot", "PROT", " *PROT", "*PROT ", "*PROTX", "YES *PROT"):
            c["prot_tag"] = bad
            r = audit.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("REJECT_MISSING_OR_INVALID_PROT", r["reasons"])
        u = base_under()
        u["side"] = "NO"
        u["prot_tag"] = None
        self.assertEqual(audit.evaluate_case(u)["status"], "PAPER_PASS")
        u["prot_tag"] = "*PROT"  # NO does not require a tag; harmless extra
        self.assertEqual(audit.evaluate_case(u)["status"], "PAPER_PASS")

    def test_stake_validation(self):
        for bad in (0, -5, -0.01, float("nan"), float("inf"), float("-inf"), True, False,
                    "5", "10.00", None):
            c = base_over()
            c["stake_dollars"] = bad
            r = audit.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("REJECT_INVALID_STAKE", r["reasons"])
        for ok in (0.01, 1, 5.0, 25):
            c = base_over()
            c["stake_dollars"] = ok
            self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS", ok)

    def test_date_cutoff_and_holdout_avoidance(self):
        c = base_over()
        c["date"] = "2026-12-26"
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS")
        for bad in ("2026-12-27", "2026-12-28", "2027-01-15", "2027-02-25"):
            c["date"] = bad
            r = audit.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("REJECT_DATE_AFTER_2026_12_26", r["reasons"])
        # Every generated non-cutoff case is <= 2026-12-26.
        for row in self.rows:
            if row["category"] != "after_cutoff":
                self.assertLessEqual(row["date"], "2026-12-26", row["case_id"])
        self.assertGreaterEqual(audit.HELDOUT_START, "2026-12-28")

    def test_non_player_market_ticker_and_side_validation(self):
        c = base_over()
        c["market_type"] = "game_total"
        r = audit.evaluate_case(c)
        self.assertIn("REJECT_NON_PLAYER_MARKET", r["reasons"])
        c = base_over()
        c["kalshi_ticker"] = "KXNFLPASSYDS-26NOV01G-P"
        r = audit.evaluate_case(c)
        self.assertIn("REJECT_TICKER_SPORT_MISMATCH", r["reasons"])
        c = base_over()
        c["side"] = "yes"
        r = audit.evaluate_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("REJECT_INVALID_SIDE", r["reasons"])
        c = base_over()
        c["lean"] = None
        r = audit.evaluate_case(c)
        self.assertIn("REJECT_INVALID_LEAN", r["reasons"])

    def test_all_reasons_and_statuses_valid(self):
        allowed_statuses = {"PAPER_PASS", "PAPER_REJECT"}
        for row in self.rows:
            self.assertIn(row["actual_status"], allowed_statuses)
            self.assertIn(row["expected_status"], allowed_statuses)
            if row["actual_status"] == "PAPER_REJECT":
                self.assertTrue(row["reasons"])
            else:
                self.assertEqual(row["reasons"], "")

    def test_no_live_placement_path(self):
        self.assertTrue(hasattr(audit, "evaluate_case"))
        self.assertFalse(hasattr(audit, "place_bet"))
        self.assertFalse(hasattr(audit, "submit_order"))
        self.assertFalse(hasattr(audit, "place_order"))
        self.assertFalse(hasattr(audit, "create_rfq"))
        self.assertFalse(hasattr(audit, "accept_rfq"))
        self.assertEqual(audit.live_placement_paths(), [])
        self.assertFalse(audit.PLACEMENT_ALLOWED)
        self.assertEqual(audit.LIVE_PLACEMENT_METHODS, ())
        # Only paper statuses are ever emitted by the gate.
        statuses = {audit.evaluate_case(c)["status"] for c in audit.build_cases()}
        self.assertEqual(statuses, {"PAPER_PASS", "PAPER_REJECT"})
        # Source uses only stdlib imports and no network/live modules.
        src = (HERE / "audit_lane81.py").read_text(encoding="utf-8")
        for forbidden in ("requests", "urllib", "http.client", "socket", "sqlite3", "subprocess"):
            self.assertNotIn(f"import {forbidden}", src)
        self.assertNotIn("place_bet(", src)
        self.assertNotIn("submit_order(", src)

    def test_role_gate_cases_csv_deliverable(self):
        path = HERE / "role_gate_cases.csv"
        self.assertTrue(path.is_file())
        with path.open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            self.assertEqual(reader.fieldnames, audit.CSV_FIELDS)
            rows = list(reader)
        self.assertEqual(len(rows), 177)
        statuses = [r["actual_status"] for r in rows]
        self.assertEqual(statuses.count("PAPER_PASS"), 12)
        self.assertEqual(statuses.count("PAPER_REJECT"), 165)
        for r in rows:
            if r["category"] in ("insecure_role", "against_lean"):
                self.assertEqual(r["actual_status"], "PAPER_REJECT")
        self.assertTrue(all(r["date"] <= "2026-12-26" for r in rows if r["category"] != "after_cutoff"))

    def test_verdict_logic_partial_and_disputed(self):
        good = dict(self.summary)
        self.assertEqual(audit.determine_verdict(good), "REPRODUCED")
        partial = dict(good)
        partial["paper_pass"] = 13
        partial["paper_reject"] = 164
        self.assertEqual(audit.determine_verdict(partial), "PARTIAL")
        disputed = dict(good)
        disputed["against_lean_rejected"] = 11
        self.assertEqual(audit.determine_verdict(disputed), "DISPUTED")
        disputed2 = dict(good)
        disputed2["placement_allowed"] = True
        self.assertEqual(audit.determine_verdict(disputed2), "DISPUTED")

    def test_category_totals_sum_to_177(self):
        self.assertEqual(sum(self.summary["category_counts"].values()), 177)
        self.assertEqual(len(self.summary["category_counts"]), 15)
        self.assertGreater(self.summary["reason_counts"].get("REJECT_INSECURE_ROLE", 0), 0)
        self.assertGreater(self.summary["reason_counts"].get("REJECT_INJURY_STATUS", 0), 0)
        self.assertEqual(self.summary["reason_counts"].get("REJECT_AGAINST_LEAN", 0), 12)


if __name__ == "__main__":
    unittest.main()
