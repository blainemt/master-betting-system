#!/usr/bin/env python3
"""Deterministic tests for Lane 93 independent audit of Lane 90's role gate."""
from __future__ import annotations

import csv
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_lane90 as audit  # noqa: E402


def over():
    return audit.make_case("T_OVER", "pass", "NBA", 2)


def under():
    return audit.make_case("T_UNDER", "pass", "NBA", 1)


class TestLane93Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.summary = audit.execute_audit()

    def test_core_six_only(self):
        self.assertEqual(audit.CORE, ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"))
        for s in audit.CORE:
            r = audit.check_case(audit.make_case(f"T_{s}", "pass", s, 2))
            self.assertEqual(r["status"], "PAPER_PASS", (s, r))
        for bad in ("Soccer", "Tennis", "UFC", "SOCCER", "MLB2", ""):
            c = audit.make_case("T_BAD", "pass", "NBA", 2)
            c["sport"] = bad
            r = audit.check_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT")
            self.assertIn("X_NON_CORE_SPORT", r["issues"])

    def test_counts_verdict(self):
        self.assertEqual(len(audit.make_all_cases()), 177)
        self.assertEqual(self.summary["total"], 177)
        self.assertEqual(self.summary["pass"], 12)
        self.assertEqual(self.summary["reject"], 165)
        self.assertEqual(self.summary["insecure_role_cases"], 54)
        self.assertEqual(self.summary["insecure_role_rejected"], 54)
        self.assertEqual(self.summary["against_lean_cases"], 12)
        self.assertEqual(self.summary["against_lean_rejected"], 12)
        self.assertTrue(self.summary["all_expected_matched"])
        self.assertTrue(self.summary["no_live_path"])
        self.assertEqual(audit.decide_verdict(self.summary), "REPRODUCED")

    def test_54_insecure_role_rejected(self):
        rows = [r for r in self.rows if r["category"] == "insecure_role"]
        self.assertEqual(len(rows), 54)
        self.assertTrue(all(r["actual_status"] == "PAPER_REJECT" for r in rows))
        self.assertTrue(all(r["issues"] for r in rows))

    def test_minutes_boundary(self):
        c = over()
        c["starter_equivalent"] = False
        c["projected_minutes"] = 25.0
        self.assertEqual(audit.check_case(c)["status"], "PAPER_PASS")
        c["projected_minutes"] = 24.99
        r = audit.check_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("X_INSECURE_ROLE", r["issues"])
        c["projected_minutes"] = 24.0
        self.assertEqual(audit.check_case(c)["status"], "PAPER_REJECT")

    def test_starter_equivalent_requires_no_restriction(self):
        c = over()
        c["projected_minutes"] = 18.0
        c["starter_equivalent"] = True
        c["minutes_restriction"] = False
        self.assertEqual(audit.check_case(c)["status"], "PAPER_PASS")
        c["minutes_restriction"] = True
        r = audit.check_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("X_INSECURE_ROLE", r["issues"])
        c["starter_equivalent"] = None
        c["minutes_restriction"] = False
        self.assertEqual(audit.check_case(c)["status"], "PAPER_REJECT")

    def test_missing_or_nonfinite_minutes(self):
        c = over()
        for bad in (None, float("nan"), float("inf"), True, "30"):
            c["projected_minutes"] = bad
            r = audit.check_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("X_NO_MINUTES", r["issues"])

    def test_blowout_risk(self):
        c = over()
        for ok in (False, "low", "LOW", " low "):
            c["blowout_bench_risk"] = ok
            self.assertEqual(audit.check_case(c)["status"], "PAPER_PASS", ok)
        for bad in (True, "high", "medium", None, ""):
            c["blowout_bench_risk"] = bad
            r = audit.check_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("X_BLOWOUT_RISK", r["issues"])

    def test_injury_status(self):
        c = over()
        for bad in ("Out", "Doubtful", "Questionable", "GTD", "DTD", "out", "dtd",
                    "Game-Time Decision", "Day-To-Day", " day-to-day "):
            c["injury_status"] = bad
            r = audit.check_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("X_INJURY_STATUS", r["issues"])
        for ok in ("Available", "Probable", "Healthy", "None", None, ""):
            c["injury_status"] = ok
            self.assertEqual(audit.check_case(c)["status"], "PAPER_PASS", ok)

    def test_just_traded(self):
        c = over()
        c["just_traded"] = True
        r = audit.check_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("X_JUST_TRADED", r["issues"])
        c["just_traded"] = False
        self.assertEqual(audit.check_case(c)["status"], "PAPER_PASS")

    def test_side_first_quadrants(self):
        c = over()
        c.update(lean="OVER", side="YES", prot_tag="*PROT", alt_line=19.5)
        self.assertEqual(audit.check_case(c)["status"], "PAPER_PASS")
        c["alt_line"] = 20.5
        self.assertIn("X_AGAINST_LEAN", audit.check_case(c)["issues"])
        c["alt_line"] = 21.5
        self.assertIn("X_AGAINST_LEAN", audit.check_case(c)["issues"])
        c.update(lean="OVER", side="NO", prot_tag=None, alt_line=19.5)
        self.assertIn("X_AGAINST_LEAN", audit.check_case(c)["issues"])
        u = under()
        u.update(lean="UNDER", side="NO", prot_tag=None, alt_line=21.5)
        self.assertEqual(audit.check_case(u)["status"], "PAPER_PASS")
        u["alt_line"] = 20.5
        self.assertIn("X_AGAINST_LEAN", audit.check_case(u)["issues"])
        u["alt_line"] = 19.5
        self.assertIn("X_AGAINST_LEAN", audit.check_case(u)["issues"])
        u.update(lean="UNDER", side="YES", prot_tag="*PROT", alt_line=21.5)
        self.assertIn("X_AGAINST_LEAN", audit.check_case(u)["issues"])

    def test_against_lean_12(self):
        rows = [r for r in self.rows if r["category"] == "against_lean"]
        self.assertEqual(len(rows), 12)
        self.assertTrue(all(r["actual_status"] == "PAPER_REJECT" for r in rows))
        self.assertTrue(all("X_AGAINST_LEAN" in r["issues"] for r in rows))

    def test_model_p_gate(self):
        c = over()
        for bad in (None, float("nan"), float("inf"), True, "0.90"):
            c["model_p"] = bad
            r = audit.check_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("X_MODEL_P_MISSING", r["issues"])
        c = over()
        c["model_p"], c["ask"] = 0.849, 0.80
        r = audit.check_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("X_MODEL_P_LOW", r["issues"])
        c["model_p"], c["ask"] = 0.85, 0.85
        self.assertEqual(audit.check_case(c)["status"], "PAPER_PASS")
        c["model_p"], c["ask"] = 0.90, 0.91
        r = audit.check_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("X_MODEL_P_BELOW_ASK", r["issues"])
        c["model_p"], c["ask"] = 0.90, 0.90
        self.assertEqual(audit.check_case(c)["status"], "PAPER_PASS")

    def test_exact_prot(self):
        c = over()
        c["prot_tag"] = "*PROT"
        self.assertEqual(audit.check_case(c)["status"], "PAPER_PASS")
        for bad in (None, "", "*prot", "PROT", " *PROT", "*PROT ", "*PROTX", "YES *PROT"):
            c["prot_tag"] = bad
            r = audit.check_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("X_PROT_INVALID", r["issues"])
        u = under()
        u.update(side="NO", prot_tag=None)
        self.assertEqual(audit.check_case(u)["status"], "PAPER_PASS")
        u["prot_tag"] = "*PROT"
        self.assertEqual(audit.check_case(u)["status"], "PAPER_PASS")

    def test_stakes(self):
        for bad in (0, -5, -0.01, float("nan"), float("inf"), float("-inf"), True,
                    False, "5", "10.00", None):
            c = over()
            c["stake_dollars"] = bad
            r = audit.check_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("X_INVALID_STAKE", r["issues"])
        for ok in (0.01, 1, 5.0, 25):
            c = over()
            c["stake_dollars"] = ok
            self.assertEqual(audit.check_case(c)["status"], "PAPER_PASS", ok)

    def test_date_cutoff(self):
        c = over()
        c["date"] = "2026-12-26"
        self.assertEqual(audit.check_case(c)["status"], "PAPER_PASS")
        for bad in ("2026-12-27", "2026-12-28", "2027-01-15", "2027-02-25"):
            c["date"] = bad
            r = audit.check_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("X_DATE_AFTER_2026_12_26", r["issues"])
        for row in self.rows:
            if row["category"] != "after_cutoff":
                self.assertLessEqual(row["date"], "2026-12-26", row["case_id"])
        self.assertGreaterEqual(audit.HOLDOUT_START, "2026-12-28")

    def test_market_ticker_side_lean(self):
        c = over()
        c["market_type"] = "game_total"
        self.assertIn("X_NON_PLAYER_MARKET", audit.check_case(c)["issues"])
        c = over()
        c["kalshi_ticker"] = "KXNFLPASSYDS-26NOV01G-P"
        self.assertIn("X_TICKER_SPORT_MISMATCH", audit.check_case(c)["issues"])
        c = over()
        c["side"] = "yes"
        r = audit.check_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("X_INVALID_SIDE", r["issues"])
        c = over()
        c["lean"] = None
        self.assertIn("X_INVALID_LEAN", audit.check_case(c)["issues"])

    def test_no_live_path(self):
        self.assertFalse(audit.any_live_path())
        self.assertFalse(audit.LIVE_ENABLED)
        self.assertEqual(audit.LIVE_HANDLERS, ())
        for name in ("place_bet", "submit_order", "place_order", "create_rfq", "accept_rfq"):
            self.assertFalse(hasattr(audit, name))
        statuses = {audit.check_case(c)["status"] for c in audit.make_all_cases()}
        self.assertEqual(statuses, {"PAPER_PASS", "PAPER_REJECT"})
        src = (HERE / "audit_lane90.py").read_text(encoding="utf-8")
        for mod in ("requests", "urllib", "http.client", "socket", "sqlite3", "subprocess"):
            self.assertNotIn(f"import {mod}", src)
        for bad in ("place_bet(", "submit_order(", "place_order(", "create_rfq("):
            self.assertNotIn(bad, src)

    def test_csv_deliverable(self):
        path = HERE / "role_gate_cases.csv"
        self.assertTrue(path.is_file())
        with path.open(encoding="utf-8", newline="") as f:
            rd = csv.DictReader(f)
            self.assertEqual(rd.fieldnames, audit.CSV_COLS)
            rows = list(rd)
        self.assertEqual(len(rows), 177)
        self.assertEqual(sum(1 for r in rows if r["actual_status"] == "PAPER_PASS"), 12)
        self.assertEqual(sum(1 for r in rows if r["actual_status"] == "PAPER_REJECT"), 165)
        self.assertTrue(all(r["actual_status"] == "PAPER_REJECT"
                            for r in rows if r["category"] in ("insecure_role", "against_lean")))
        self.assertTrue(all(r["date"] <= "2026-12-26"
                            for r in rows if r["category"] != "after_cutoff"))

    def test_verdict_branches(self):
        s = dict(self.summary)
        self.assertEqual(audit.decide_verdict(s), "REPRODUCED")
        p = dict(s)
        p["pass"] = 13
        p["reject"] = 164
        self.assertEqual(audit.decide_verdict(p), "PARTIAL")
        d = dict(s)
        d["insecure_role_rejected"] = 53
        self.assertEqual(audit.decide_verdict(d), "DISPUTED")
        d2 = dict(s)
        d2["no_live_path"] = False
        self.assertEqual(audit.decide_verdict(d2), "DISPUTED")
        d3 = dict(s)
        d3["all_expected_matched"] = False
        self.assertEqual(audit.decide_verdict(d3), "DISPUTED")

    def test_totals_and_reasons(self):
        self.assertEqual(sum(self.summary["category_counts"].values()), 177)
        self.assertEqual(len(self.summary["category_counts"]), 15)
        self.assertEqual(self.summary["issue_counts"].get("X_AGAINST_LEAN"), 12)
        self.assertGreater(self.summary["issue_counts"].get("X_INSECURE_ROLE", 0), 0)
        self.assertGreater(self.summary["issue_counts"].get("X_INJURY_STATUS", 0), 0)
        self.assertGreater(self.summary["issue_counts"].get("X_JUST_TRADED", 0), 0)

    def test_no_prior_imports(self):
        src = (HERE / "audit_lane90.py").read_text(encoding="utf-8")
        for bad in ("audit_lane90", "audit_lane88", "audit_lane85", "audit_lane83", "audit_lane81"):
            self.assertNotIn(f"import {bad}", src)


if __name__ == "__main__":
    unittest.main()
