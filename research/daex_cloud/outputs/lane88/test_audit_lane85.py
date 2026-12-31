#!/usr/bin/env python3
"""Deterministic tests for Lane 88 independent audit of Lane 85's role gate."""
from __future__ import annotations

import csv
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_lane85 as audit  # noqa: E402


def over():
    return audit.make_case("T_OVER", "pass", "NBA", 2)


def under():
    return audit.make_case("T_UNDER", "pass", "NBA", 1)


class TestLane88Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.summary = audit.run_audit()

    def test_core_six_only_and_ticker(self):
        self.assertEqual(audit.CORE6, ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"))
        for sport in audit.CORE6:
            r = audit.evaluate_case(audit.make_case(f"T_{sport}", "pass", sport, 2))
            self.assertEqual(r["status"], "PAPER_PASS", (sport, r))
        for bad in ("Soccer", "Tennis", "UFC", "SOCCER", "NHL2", ""):
            c = audit.make_case("T_BAD", "pass", "NBA", 2)
            c["sport"] = bad
            r = audit.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT")
            self.assertIn("F_NON_CORE_SPORT", r["reasons"])

    def test_reproduces_counts_and_verdict(self):
        self.assertEqual(len(audit.all_cases()), 177)
        self.assertEqual(self.summary["total"], 177)
        self.assertEqual(self.summary["pass"], 12)
        self.assertEqual(self.summary["reject"], 165)
        self.assertEqual(self.summary["insecure_role_cases"], 54)
        self.assertEqual(self.summary["insecure_role_rejected"], 54)
        self.assertEqual(self.summary["against_lean_cases"], 12)
        self.assertEqual(self.summary["against_lean_rejected"], 12)
        self.assertTrue(self.summary["all_expected_matched"])
        self.assertTrue(self.summary["no_live_path"])
        self.assertEqual(audit.compute_verdict(self.summary), "REPRODUCED")

    def test_all_54_insecure_role_cases_rejected(self):
        rows = [r for r in self.rows if r["category"] == "insecure_role"]
        self.assertEqual(len(rows), 54)
        self.assertTrue(all(r["actual_status"] == "PAPER_REJECT" for r in rows))
        self.assertTrue(all(r["reasons"] for r in rows))

    def test_minutes_threshold_25(self):
        c = over()
        c["starter_equivalent"] = False
        c["projected_minutes"] = 25.0
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS")
        c["projected_minutes"] = 24.99
        r = audit.evaluate_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("F_INSECURE_ROLE", r["reasons"])
        c["projected_minutes"] = 24.0
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_REJECT")

    def test_starter_equivalent_only_without_restriction(self):
        c = over()
        c["projected_minutes"] = 18.0
        c["starter_equivalent"] = True
        c["minutes_restriction"] = False
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS")
        c["minutes_restriction"] = True
        r = audit.evaluate_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("F_INSECURE_ROLE", r["reasons"])
        c["starter_equivalent"] = False
        c["minutes_restriction"] = False
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_REJECT")

    def test_missing_or_nonfinite_minutes(self):
        c = over()
        for bad in (None, float("nan"), float("inf"), True, "30"):
            c["projected_minutes"] = bad
            r = audit.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("F_NO_MINUTES", r["reasons"])

    def test_blowout_bench_risk(self):
        c = over()
        for ok in (False, "low", "LOW", " low "):
            c["blowout_bench_risk"] = ok
            self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS", ok)
        for bad in (True, "high", "medium", None, ""):
            c["blowout_bench_risk"] = bad
            r = audit.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("F_BLOWOUT_RISK", r["reasons"])

    def test_injury_status_rejects_and_safes(self):
        c = over()
        for bad in ("Out", "Doubtful", "Questionable", "GTD", "DTD", "out", "dtd",
                    "Game-Time Decision", "Day-To-Day", " day-to-day "):
            c["injury_status"] = bad
            r = audit.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("F_INJURY_STATUS", r["reasons"])
        for ok in ("Available", "Probable", "Healthy", "None", None, ""):
            c["injury_status"] = ok
            self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS", ok)

    def test_just_traded(self):
        c = over()
        c["just_traded"] = True
        r = audit.evaluate_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("F_JUST_TRADED", r["reasons"])
        c["just_traded"] = False
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS")

    def test_side_first_all_four_quadrants(self):
        c = over()
        c.update(lean="OVER", side="YES", prot_tag="*PROT", alt_line=19.5)
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS")
        c["alt_line"] = 20.5
        self.assertIn("F_AGAINST_LEAN", audit.evaluate_case(c)["reasons"])
        c["alt_line"] = 21.5
        self.assertIn("F_AGAINST_LEAN", audit.evaluate_case(c)["reasons"])
        c.update(lean="OVER", side="NO", prot_tag=None, alt_line=19.5)
        self.assertIn("F_AGAINST_LEAN", audit.evaluate_case(c)["reasons"])
        u = under()
        u.update(lean="UNDER", side="NO", prot_tag=None, alt_line=21.5)
        self.assertEqual(audit.evaluate_case(u)["status"], "PAPER_PASS")
        u["alt_line"] = 20.5
        self.assertIn("F_AGAINST_LEAN", audit.evaluate_case(u)["reasons"])
        u["alt_line"] = 19.5
        self.assertIn("F_AGAINST_LEAN", audit.evaluate_case(u)["reasons"])
        u.update(lean="UNDER", side="YES", prot_tag="*PROT", alt_line=21.5)
        self.assertIn("F_AGAINST_LEAN", audit.evaluate_case(u)["reasons"])

    def test_all_12_against_lean_rejected(self):
        rows = [r for r in self.rows if r["category"] == "against_lean"]
        self.assertEqual(len(rows), 12)
        self.assertTrue(all(r["actual_status"] == "PAPER_REJECT" for r in rows))
        self.assertTrue(all("F_AGAINST_LEAN" in r["reasons"] for r in rows))

    def test_model_p_missing_low_and_ask(self):
        c = over()
        for bad in (None, float("nan"), float("inf"), True, "0.90"):
            c["model_p"] = bad
            r = audit.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("F_MODEL_P_MISSING", r["reasons"])
        c = over()
        c["model_p"], c["ask"] = 0.849, 0.80
        r = audit.evaluate_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("F_MODEL_P_LOW", r["reasons"])
        c["model_p"], c["ask"] = 0.85, 0.85
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS")
        c["model_p"], c["ask"] = 0.90, 0.91
        r = audit.evaluate_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("F_MODEL_P_BELOW_ASK", r["reasons"])
        c["model_p"], c["ask"] = 0.90, 0.90
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS")

    def test_exact_prot_yes_only(self):
        c = over()
        c["prot_tag"] = "*PROT"
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS")
        for bad in (None, "", "*prot", "PROT", " *PROT", "*PROT ", "*PROTX", "YES *PROT"):
            c["prot_tag"] = bad
            r = audit.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("F_PROT_INVALID", r["reasons"])
        u = under()
        u["side"] = "NO"
        u["prot_tag"] = None
        self.assertEqual(audit.evaluate_case(u)["status"], "PAPER_PASS")
        u["prot_tag"] = "*PROT"
        self.assertEqual(audit.evaluate_case(u)["status"], "PAPER_PASS")

    def test_stake_dollars(self):
        for bad in (0, -5, -0.01, float("nan"), float("inf"), float("-inf"), True,
                    False, "5", "10.00", None):
            c = over()
            c["stake_dollars"] = bad
            r = audit.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("F_INVALID_STAKE", r["reasons"])
        for ok in (0.01, 1, 5.0, 25):
            c = over()
            c["stake_dollars"] = ok
            self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS", ok)

    def test_date_cap_and_holdout(self):
        c = over()
        c["date"] = "2026-12-26"
        self.assertEqual(audit.evaluate_case(c)["status"], "PAPER_PASS")
        for bad in ("2026-12-27", "2026-12-28", "2027-01-15", "2027-02-25"):
            c["date"] = bad
            r = audit.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("F_DATE_AFTER_2026_12_26", r["reasons"])
        for row in self.rows:
            if row["category"] != "after_cutoff":
                self.assertLessEqual(row["date"], "2026-12-26", row["case_id"])
        self.assertGreaterEqual(audit.HOLDOUT_START, "2026-12-28")

    def test_market_ticker_side_lean(self):
        c = over()
        c["market_type"] = "game_total"
        self.assertIn("F_NON_PLAYER_MARKET", audit.evaluate_case(c)["reasons"])
        c = over()
        c["kalshi_ticker"] = "KXNFLPASSYDS-26NOV01G-P"
        self.assertIn("F_TICKER_SPORT_MISMATCH", audit.evaluate_case(c)["reasons"])
        c = over()
        c["side"] = "yes"
        r = audit.evaluate_case(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("F_INVALID_SIDE", r["reasons"])
        c = over()
        c["lean"] = None
        self.assertIn("F_INVALID_LEAN", audit.evaluate_case(c)["reasons"])

    def test_no_live_route(self):
        self.assertTrue(audit.no_live_route())
        self.assertFalse(audit.LIVE_ROUTE)
        self.assertEqual(audit.LIVE_CALLABLES, ())
        for name in ("place_bet", "submit_order", "place_order", "create_rfq", "accept_rfq"):
            self.assertFalse(hasattr(audit, name))
        statuses = {audit.evaluate_case(c)["status"] for c in audit.all_cases()}
        self.assertEqual(statuses, {"PAPER_PASS", "PAPER_REJECT"})
        src = (HERE / "audit_lane85.py").read_text(encoding="utf-8")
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
        self.assertEqual(audit.compute_verdict(s), "REPRODUCED")
        p = dict(s)
        p["pass"] = 13
        p["reject"] = 164
        self.assertEqual(audit.compute_verdict(p), "PARTIAL")
        d = dict(s)
        d["insecure_role_rejected"] = 53
        self.assertEqual(audit.compute_verdict(d), "DISPUTED")
        d2 = dict(s)
        d2["no_live_path"] = False
        self.assertEqual(audit.compute_verdict(d2), "DISPUTED")
        d3 = dict(s)
        d3["all_expected_matched"] = False
        self.assertEqual(audit.compute_verdict(d3), "DISPUTED")

    def test_category_and_reason_totals(self):
        self.assertEqual(sum(self.summary["category_counts"].values()), 177)
        self.assertEqual(len(self.summary["category_counts"]), 15)
        self.assertEqual(self.summary["reason_counts"].get("F_AGAINST_LEAN"), 12)
        self.assertGreater(self.summary["reason_counts"].get("F_INSECURE_ROLE", 0), 0)
        self.assertGreater(self.summary["reason_counts"].get("F_INJURY_STATUS", 0), 0)
        self.assertGreater(self.summary["reason_counts"].get("F_JUST_TRADED", 0), 0)

    def test_categories_sum_and_expected_mismatch_check(self):
        expected_total = (
            self.summary["category_counts"]["pass"]
            + self.summary["category_counts"]["insecure_role"]
            + self.summary["category_counts"]["against_lean"]
            + 99
        )
        self.assertEqual(expected_total, 177)
        self.assertEqual(self.summary["category_counts"]["pass"], 12)
        self.assertEqual(self.summary["category_counts"]["insecure_role"], 54)
        self.assertEqual(self.summary["category_counts"]["against_lean"], 12)


if __name__ == "__main__":
    unittest.main()
