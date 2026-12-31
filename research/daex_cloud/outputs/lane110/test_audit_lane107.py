#!/usr/bin/env python3
"""Deterministic tests for Lane 110 independent audit of the Lane 107 gate."""
from __future__ import annotations

import csv
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_lane107 as audit  # noqa: E402


def over():
    return audit.new_case("T_OVER", "pass", "NBA", 2)


def under():
    return audit.new_case("T_UNDER", "pass", "NBA", 1)


class TestLane110Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.summary = audit.run_audit()

    def test_core_six_only(self):
        self.assertEqual(audit.CORE, ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"))
        for sport in audit.CORE:
            result = audit.evaluate(audit.new_case(f"T_{sport}", "pass", sport, 2))
            self.assertEqual(result["status"], "PAPER_PASS", (sport, result))
        for bad in ("Soccer", "Tennis", "UFC", "SOCCER", "MLB2", ""):
            case = audit.new_case("T_BAD", "pass", "NBA", 2)
            case["sport"] = bad
            result = audit.evaluate(case)
            self.assertEqual(result["status"], "PAPER_REJECT")
            self.assertIn("T_NON_CORE_SPORT", result["issues"])

    def test_counts_and_verdict(self):
        self.assertEqual(len(audit.all_cases()), 177)
        self.assertEqual(self.summary["total_cases"], 177)
        self.assertEqual(self.summary["paper_pass"], 12)
        self.assertEqual(self.summary["paper_reject"], 165)
        self.assertEqual(self.summary["insecure_role_cases"], 54)
        self.assertEqual(self.summary["insecure_role_rejected"], 54)
        self.assertEqual(self.summary["against_lean_cases"], 12)
        self.assertEqual(self.summary["against_lean_rejected"], 12)
        self.assertTrue(self.summary["all_expected_matched"])
        self.assertTrue(self.summary["no_live_path"])
        self.assertEqual(audit.verdict(self.summary), "REPRODUCED")

    def test_insecure_role_54_rejected(self):
        rows = [r for r in self.rows if r["category"] == "insecure_role"]
        self.assertEqual(len(rows), 54)
        self.assertTrue(all(r["actual_status"] == "PAPER_REJECT" for r in rows))
        self.assertTrue(all(r["issues"] for r in rows))

    def test_minutes_boundary(self):
        case = over()
        case["starter_equivalent"] = False
        case["projected_minutes"] = 25.0
        self.assertEqual(audit.evaluate(case)["status"], "PAPER_PASS")
        case["projected_minutes"] = 24.99
        result = audit.evaluate(case)
        self.assertEqual(result["status"], "PAPER_REJECT")
        self.assertIn("T_INSECURE_ROLE", result["issues"])
        case["projected_minutes"] = 24.0
        self.assertEqual(audit.evaluate(case)["status"], "PAPER_REJECT")

    def test_starter_equivalent_unrestricted(self):
        case = over()
        case["projected_minutes"] = 18.0
        case["starter_equivalent"] = True
        case["minutes_restriction"] = False
        self.assertEqual(audit.evaluate(case)["status"], "PAPER_PASS")
        case["minutes_restriction"] = True
        result = audit.evaluate(case)
        self.assertEqual(result["status"], "PAPER_REJECT")
        self.assertIn("T_INSECURE_ROLE", result["issues"])
        case["starter_equivalent"] = None
        case["minutes_restriction"] = False
        self.assertEqual(audit.evaluate(case)["status"], "PAPER_REJECT")

    def test_missing_and_nonfinite_minutes(self):
        case = over()
        for bad in (None, float("nan"), float("inf"), True, "30"):
            case["projected_minutes"] = bad
            result = audit.evaluate(case)
            self.assertEqual(result["status"], "PAPER_REJECT", bad)
            self.assertIn("T_NO_MINUTES", result["issues"])

    def test_blowout_risk(self):
        case = over()
        for ok in (False, "low", "LOW", " low "):
            case["blowout_bench_risk"] = ok
            self.assertEqual(audit.evaluate(case)["status"], "PAPER_PASS", ok)
        for bad in (True, "high", "medium", None, ""):
            case["blowout_bench_risk"] = bad
            result = audit.evaluate(case)
            self.assertEqual(result["status"], "PAPER_REJECT", bad)
            self.assertIn("T_BLOWOUT_RISK", result["issues"])

    def test_injury_status(self):
        case = over()
        for bad in (
            "Out", "Doubtful", "Questionable", "GTD", "DTD", "out", "dtd",
            "Game-Time Decision", "Day-To-Day", " day-to-day ",
        ):
            case["injury_status"] = bad
            result = audit.evaluate(case)
            self.assertEqual(result["status"], "PAPER_REJECT", bad)
            self.assertIn("T_INJURY_STATUS", result["issues"])
        for ok in ("Available", "Probable", "Healthy", "None", None, ""):
            case["injury_status"] = ok
            self.assertEqual(audit.evaluate(case)["status"], "PAPER_PASS", ok)

    def test_just_traded(self):
        case = over()
        case["just_traded"] = True
        result = audit.evaluate(case)
        self.assertEqual(result["status"], "PAPER_REJECT")
        self.assertIn("T_JUST_TRADED", result["issues"])
        case["just_traded"] = False
        self.assertEqual(audit.evaluate(case)["status"], "PAPER_PASS")

    def test_side_first_all_quadrants(self):
        case = over()
        case.update(lean="OVER", side="YES", prot_tag="*PROT", alt_line=19.5)
        self.assertEqual(audit.evaluate(case)["status"], "PAPER_PASS")
        case["alt_line"] = 20.5
        self.assertIn("T_AGAINST_LEAN", audit.evaluate(case)["issues"])
        case["alt_line"] = 21.5
        self.assertIn("T_AGAINST_LEAN", audit.evaluate(case)["issues"])
        case.update(lean="OVER", side="NO", prot_tag=None, alt_line=19.5)
        self.assertIn("T_AGAINST_LEAN", audit.evaluate(case)["issues"])
        case = under()
        case.update(lean="UNDER", side="NO", prot_tag=None, alt_line=21.5)
        self.assertEqual(audit.evaluate(case)["status"], "PAPER_PASS")
        case["alt_line"] = 20.5
        self.assertIn("T_AGAINST_LEAN", audit.evaluate(case)["issues"])
        case["alt_line"] = 19.5
        self.assertIn("T_AGAINST_LEAN", audit.evaluate(case)["issues"])
        case.update(lean="UNDER", side="YES", prot_tag="*PROT", alt_line=21.5)
        self.assertIn("T_AGAINST_LEAN", audit.evaluate(case)["issues"])

    def test_all_12_against_lean(self):
        rows = [r for r in self.rows if r["category"] == "against_lean"]
        self.assertEqual(len(rows), 12)
        self.assertTrue(all(r["actual_status"] == "PAPER_REJECT" for r in rows))
        self.assertTrue(all("T_AGAINST_LEAN" in r["issues"] for r in rows))

    def test_model_p_gate(self):
        case = over()
        for bad in (None, float("nan"), float("inf"), True, "0.90"):
            case["model_p"] = bad
            result = audit.evaluate(case)
            self.assertEqual(result["status"], "PAPER_REJECT", bad)
            self.assertIn("T_MODEL_P_MISSING", result["issues"])
        case = over()
        case["model_p"], case["ask"] = 0.849, 0.80
        result = audit.evaluate(case)
        self.assertEqual(result["status"], "PAPER_REJECT")
        self.assertIn("T_MODEL_P_LOW", result["issues"])
        case["model_p"], case["ask"] = 0.85, 0.85
        self.assertEqual(audit.evaluate(case)["status"], "PAPER_PASS")
        case["model_p"], case["ask"] = 0.90, 0.91
        result = audit.evaluate(case)
        self.assertEqual(result["status"], "PAPER_REJECT")
        self.assertIn("T_MODEL_P_BELOW_ASK", result["issues"])
        case["model_p"], case["ask"] = 0.90, 0.90
        self.assertEqual(audit.evaluate(case)["status"], "PAPER_PASS")

    def test_exact_prot(self):
        case = over()
        case["prot_tag"] = "*PROT"
        self.assertEqual(audit.evaluate(case)["status"], "PAPER_PASS")
        for bad in (None, "", "*prot", "PROT", " *PROT", "*PROT ", "*PROTX", "YES *PROT"):
            case["prot_tag"] = bad
            result = audit.evaluate(case)
            self.assertEqual(result["status"], "PAPER_REJECT", bad)
            self.assertIn("T_PROT_INVALID", result["issues"])
        case = under()
        case.update(side="NO", prot_tag=None)
        self.assertEqual(audit.evaluate(case)["status"], "PAPER_PASS")
        case["prot_tag"] = "*PROT"
        self.assertEqual(audit.evaluate(case)["status"], "PAPER_PASS")

    def test_stake_dollars(self):
        for bad in (
            0, -5, -0.01, float("nan"), float("inf"), float("-inf"), True,
            False, "5", "10.00", None,
        ):
            case = over()
            case["stake_dollars"] = bad
            result = audit.evaluate(case)
            self.assertEqual(result["status"], "PAPER_REJECT", bad)
            self.assertIn("T_INVALID_STAKE", result["issues"])
        for ok in (0.01, 1, 5.0, 25):
            case = over()
            case["stake_dollars"] = ok
            self.assertEqual(audit.evaluate(case)["status"], "PAPER_PASS", ok)

    def test_date_cutoff(self):
        case = over()
        case["date"] = "2026-12-26"
        self.assertEqual(audit.evaluate(case)["status"], "PAPER_PASS")
        for bad in ("2026-12-27", "2026-12-28", "2027-01-15", "2027-02-25"):
            case["date"] = bad
            result = audit.evaluate(case)
            self.assertEqual(result["status"], "PAPER_REJECT", bad)
            self.assertIn("T_DATE_AFTER_2026_12_26", result["issues"])
        for row in self.rows:
            if row["category"] != "after_cutoff":
                self.assertLessEqual(row["date"], "2026-12-26", row["case_id"])
        self.assertGreaterEqual(audit.HOLDOUT, "2026-12-28")

    def test_market_ticker_side_lean(self):
        case = over()
        case["market_type"] = "game_total"
        self.assertIn("T_NON_PLAYER_MARKET", audit.evaluate(case)["issues"])
        case = over()
        case["kalshi_ticker"] = "KXNFLPASSYDS-26NOV01G-P"
        self.assertIn("T_TICKER_SPORT_MISMATCH", audit.evaluate(case)["issues"])
        case = over()
        case["side"] = "yes"
        result = audit.evaluate(case)
        self.assertEqual(result["status"], "PAPER_REJECT")
        self.assertIn("T_INVALID_SIDE", result["issues"])
        case = over()
        case["lean"] = None
        self.assertIn("T_INVALID_LEAN", audit.evaluate(case)["issues"])

    def test_no_live_path(self):
        self.assertFalse(audit.live_path_exists())
        self.assertFalse(audit.LIVE_PATH)
        self.assertEqual(audit.LIVE_FUNCS, ())
        for name in ("place_bet", "submit_order", "place_order", "create_rfq", "accept_rfq"):
            self.assertFalse(hasattr(audit, name))
        statuses = {audit.evaluate(case)["status"] for case in audit.all_cases()}
        self.assertEqual(statuses, {"PAPER_PASS", "PAPER_REJECT"})
        source = (HERE / "audit_lane107.py").read_text(encoding="utf-8")
        for module in ("requests", "urllib", "http.client", "socket", "sqlite3", "subprocess"):
            self.assertNotIn(f"import {module}", source)
        for bad in ("place_bet(", "submit_order(", "place_order(", "create_rfq("):
            self.assertNotIn(bad, source)

    def test_csv_matches_summary(self):
        path = HERE / "role_gate_cases.csv"
        self.assertTrue(path.is_file())
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            self.assertEqual(reader.fieldnames, audit.CSV_HEADERS)
            rows = list(reader)
        self.assertEqual(len(rows), 177)
        self.assertEqual(sum(1 for r in rows if r["actual_status"] == "PAPER_PASS"), 12)
        self.assertEqual(sum(1 for r in rows if r["actual_status"] == "PAPER_REJECT"), 165)
        self.assertTrue(
            all(
                r["actual_status"] == "PAPER_REJECT"
                for r in rows
                if r["category"] in ("insecure_role", "against_lean")
            )
        )
        self.assertTrue(
            all(
                r["date"] <= "2026-12-26"
                for r in rows
                if r["category"] != "after_cutoff"
            )
        )

    def test_verdict_logic(self):
        summary = dict(self.summary)
        self.assertEqual(audit.verdict(summary), "REPRODUCED")
        partial = dict(summary)
        partial["paper_pass"] = 13
        partial["paper_reject"] = 164
        self.assertEqual(audit.verdict(partial), "PARTIAL")
        disputed = dict(summary)
        disputed["insecure_role_rejected"] = 53
        self.assertEqual(audit.verdict(disputed), "DISPUTED")
        disputed2 = dict(summary)
        disputed2["no_live_path"] = False
        self.assertEqual(audit.verdict(disputed2), "DISPUTED")
        disputed3 = dict(summary)
        disputed3["all_expected_matched"] = False
        self.assertEqual(audit.verdict(disputed3), "DISPUTED")

    def test_totals_and_reasons(self):
        self.assertEqual(sum(self.summary["category_counts"].values()), 177)
        self.assertEqual(len(self.summary["category_counts"]), 15)
        self.assertEqual(self.summary["issue_counts"].get("T_AGAINST_LEAN"), 12)
        self.assertGreater(self.summary["issue_counts"].get("T_INSECURE_ROLE", 0), 0)
        self.assertGreater(self.summary["issue_counts"].get("T_INJURY_STATUS", 0), 0)
        self.assertGreater(self.summary["issue_counts"].get("T_JUST_TRADED", 0), 0)

    def test_no_prior_lane_imports(self):
        source = (HERE / "audit_lane107.py").read_text(encoding="utf-8")
        for bad in (
            "import audit_lane103",
            "import audit_lane100",
            "import audit_lane96",
            "import audit_lane93",
            "import audit_lane90",
            "import audit_lane88",
            "import audit_lane85",
            "import audit_lane83",
            "import audit_lane81",
        ):
            self.assertNotIn(bad, source)


if __name__ == "__main__":
    unittest.main()
