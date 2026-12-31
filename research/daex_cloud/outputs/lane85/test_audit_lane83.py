#!/usr/bin/env python3
"""Deterministic tests for Lane 85 independent audit of Lane 83's role gate."""
from __future__ import annotations

import csv
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_lane83 as audit  # noqa: E402


def over_case():
    return audit.seed_case("T_OVER", "pass", "NBA", 2)


def under_case():
    return audit.seed_case("T_UNDER", "pass", "NBA", 1)


class TestLane85Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.summary = audit.audit()

    def test_core_six_only(self):
        self.assertEqual(audit.SPORTS, ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"))
        for sport in audit.SPORTS:
            r = audit.evaluate(audit.seed_case(f"T_{sport}", "pass", sport, 2))
            self.assertEqual(r["status"], "PAPER_PASS", (sport, r))
        for bad in ("Soccer", "Tennis", "UFC", "SOCCER", "MLB2", ""):
            c = audit.seed_case("T_BAD", "pass", "NBA", 2)
            c["sport"] = bad
            r = audit.evaluate(c)
            self.assertEqual(r["status"], "PAPER_REJECT")
            self.assertIn("R_NON_CORE_SPORT", r["reasons"])

    def test_counts_and_verdict_reproduced(self):
        self.assertEqual(len(audit.build_cases()), 177)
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

    def test_insecure_role_54_all_rejected(self):
        rows = [r for r in self.rows if r["category"] == "insecure_role"]
        self.assertEqual(len(rows), 54)
        self.assertTrue(all(r["actual_status"] == "PAPER_REJECT" for r in rows))
        self.assertTrue(all(r["reasons"] for r in rows))

    def test_projected_minutes_boundary(self):
        c = over_case()
        c["starter_equivalent"] = False
        c["projected_minutes"] = 25.0
        self.assertEqual(audit.evaluate(c)["status"], "PAPER_PASS")
        c["projected_minutes"] = 24.99
        r = audit.evaluate(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("R_INSECURE_ROLE", r["reasons"])
        c["projected_minutes"] = 24.0
        self.assertEqual(audit.evaluate(c)["status"], "PAPER_REJECT")

    def test_starter_equivalent_requires_no_restriction(self):
        c = over_case()
        c["projected_minutes"] = 20.0
        c["starter_equivalent"] = True
        c["minutes_restriction"] = False
        self.assertEqual(audit.evaluate(c)["status"], "PAPER_PASS")
        c["minutes_restriction"] = True
        r = audit.evaluate(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("R_INSECURE_ROLE", r["reasons"])
        c["starter_equivalent"] = None
        c["minutes_restriction"] = False
        self.assertEqual(audit.evaluate(c)["status"], "PAPER_REJECT")

    def test_missing_and_nonfinite_minutes_rejected(self):
        c = over_case()
        for bad in (None, float("nan"), float("inf"), True, "30"):
            c["projected_minutes"] = bad
            r = audit.evaluate(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("R_NO_MINUTES", r["reasons"])

    def test_blowout_risk_low_only(self):
        c = over_case()
        for ok in (False, "low", "LOW", " low "):
            c["blowout_bench_risk"] = ok
            self.assertEqual(audit.evaluate(c)["status"], "PAPER_PASS", ok)
        for bad in (True, "high", "medium", None, ""):
            c["blowout_bench_risk"] = bad
            r = audit.evaluate(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("R_BLOWOUT_RISK", r["reasons"])

    def test_injury_status_vetoes_and_safe_statuses(self):
        c = over_case()
        for bad in ("Out", "Doubtful", "Questionable", "GTD", "DTD", "out", "dtd",
                    "Game-Time Decision", "Day-To-Day", " day-to-day "):
            c["injury_status"] = bad
            r = audit.evaluate(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("R_INJURY_STATUS", r["reasons"])
        for ok in ("Available", "Probable", "Healthy", "None", None, ""):
            c["injury_status"] = ok
            self.assertEqual(audit.evaluate(c)["status"], "PAPER_PASS", ok)

    def test_just_traded_rejected(self):
        c = over_case()
        c["just_traded"] = True
        r = audit.evaluate(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("R_JUST_TRADED", r["reasons"])
        c["just_traded"] = False
        self.assertEqual(audit.evaluate(c)["status"], "PAPER_PASS")

    def test_side_first_direction_all_four_combinations(self):
        c = over_case()
        c.update(lean="OVER", side="YES", prot_tag="*PROT", alt_line=19.5)
        self.assertEqual(audit.evaluate(c)["status"], "PAPER_PASS")
        c["alt_line"] = 20.5
        self.assertIn("R_AGAINST_LEAN", audit.evaluate(c)["reasons"])
        c["alt_line"] = 21.5
        self.assertIn("R_AGAINST_LEAN", audit.evaluate(c)["reasons"])
        c.update(lean="OVER", side="NO", prot_tag=None, alt_line=19.5)
        self.assertIn("R_AGAINST_LEAN", audit.evaluate(c)["reasons"])
        u = under_case()
        u.update(lean="UNDER", side="NO", prot_tag=None, alt_line=21.5)
        self.assertEqual(audit.evaluate(u)["status"], "PAPER_PASS")
        u["alt_line"] = 20.5
        self.assertIn("R_AGAINST_LEAN", audit.evaluate(u)["reasons"])
        u["alt_line"] = 19.5
        self.assertIn("R_AGAINST_LEAN", audit.evaluate(u)["reasons"])
        u.update(lean="UNDER", side="YES", prot_tag="*PROT", alt_line=21.5)
        self.assertIn("R_AGAINST_LEAN", audit.evaluate(u)["reasons"])

    def test_all_12_against_lean_rejected(self):
        rows = [r for r in self.rows if r["category"] == "against_lean"]
        self.assertEqual(len(rows), 12)
        self.assertTrue(all(r["actual_status"] == "PAPER_REJECT" for r in rows))
        self.assertTrue(all("R_AGAINST_LEAN" in r["reasons"] for r in rows))

    def test_model_p_present_085_and_ask(self):
        c = over_case()
        for bad in (None, float("nan"), float("inf"), True, "0.90"):
            c["model_p"] = bad
            r = audit.evaluate(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("R_MODEL_P_MISSING", r["reasons"])
        c = over_case()
        c["model_p"], c["ask"] = 0.849, 0.80
        r = audit.evaluate(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("R_MODEL_P_LOW", r["reasons"])
        c["model_p"], c["ask"] = 0.85, 0.85
        self.assertEqual(audit.evaluate(c)["status"], "PAPER_PASS")
        c["model_p"], c["ask"] = 0.90, 0.91
        r = audit.evaluate(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("R_MODEL_P_BELOW_ASK", r["reasons"])
        c["model_p"], c["ask"] = 0.90, 0.90
        self.assertEqual(audit.evaluate(c)["status"], "PAPER_PASS")

    def test_exact_prot_yes_and_no_exemption(self):
        c = over_case()
        c["prot_tag"] = "*PROT"
        self.assertEqual(audit.evaluate(c)["status"], "PAPER_PASS")
        for bad in (None, "", "*prot", "PROT", " *PROT", "*PROT ", "*PROTX", "YES *PROT"):
            c["prot_tag"] = bad
            r = audit.evaluate(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("R_PROT_INVALID", r["reasons"])
        u = under_case()
        u["side"] = "NO"
        u["prot_tag"] = None
        self.assertEqual(audit.evaluate(u)["status"], "PAPER_PASS")
        u["prot_tag"] = "*PROT"
        self.assertEqual(audit.evaluate(u)["status"], "PAPER_PASS")

    def test_stake_dollar_validation(self):
        for bad in (0, -5, -0.01, float("nan"), float("inf"), float("-inf"), True,
                    False, "5", "10.00", None):
            c = over_case()
            c["stake_dollars"] = bad
            r = audit.evaluate(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("R_INVALID_STAKE", r["reasons"])
        for ok in (0.01, 1, 5.0, 25):
            c = over_case()
            c["stake_dollars"] = ok
            self.assertEqual(audit.evaluate(c)["status"], "PAPER_PASS", ok)

    def test_date_cutoff_and_holdout_avoidance(self):
        c = over_case()
        c["date"] = "2026-12-26"
        self.assertEqual(audit.evaluate(c)["status"], "PAPER_PASS")
        for bad in ("2026-12-27", "2026-12-28", "2027-01-15", "2027-02-25"):
            c["date"] = bad
            r = audit.evaluate(c)
            self.assertEqual(r["status"], "PAPER_REJECT", bad)
            self.assertIn("R_DATE_AFTER_2026_12_26", r["reasons"])
        for row in self.rows:
            if row["category"] != "after_cutoff":
                self.assertLessEqual(row["date"], "2026-12-26", row["case_id"])
        self.assertGreaterEqual(audit.HOLDOUT_START, "2026-12-28")

    def test_market_ticker_side_lean_validation(self):
        c = over_case()
        c["market_type"] = "game_total"
        r = audit.evaluate(c)
        self.assertIn("R_NON_PLAYER_MARKET", r["reasons"])
        c = over_case()
        c["kalshi_ticker"] = "KXNFLPASSYDS-26NOV01G-P"
        r = audit.evaluate(c)
        self.assertIn("R_TICKER_SPORT_MISMATCH", r["reasons"])
        c = over_case()
        c["side"] = "yes"
        r = audit.evaluate(c)
        self.assertEqual(r["status"], "PAPER_REJECT")
        self.assertIn("R_INVALID_SIDE", r["reasons"])
        c = over_case()
        c["lean"] = None
        r = audit.evaluate(c)
        self.assertIn("R_INVALID_LEAN", r["reasons"])

    def test_no_live_placement_path(self):
        self.assertTrue(audit.no_live_path())
        self.assertFalse(audit.LIVE_TRADING_ENABLED)
        self.assertEqual(audit.LIVE_PATH_NAMES, ())
        for forbidden_name in ("place_bet", "submit_order", "place_order", "create_rfq", "accept_rfq"):
            self.assertFalse(hasattr(audit, forbidden_name))
        statuses = {audit.evaluate(c)["status"] for c in audit.build_cases()}
        self.assertEqual(statuses, {"PAPER_PASS", "PAPER_REJECT"})
        src = (HERE / "audit_lane83.py").read_text(encoding="utf-8")
        for mod in ("requests", "urllib", "http.client", "socket", "sqlite3", "subprocess"):
            self.assertNotIn(f"import {mod}", src)
        for bad in ("place_bet(", "submit_order(", "place_order(", "create_rfq("):
            self.assertNotIn(bad, src)

    def test_role_gate_cases_csv_matches_summary(self):
        path = HERE / "role_gate_cases.csv"
        self.assertTrue(path.is_file())
        with path.open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            self.assertEqual(reader.fieldnames, audit.FIELDS)
            rows = list(reader)
        self.assertEqual(len(rows), 177)
        self.assertEqual(sum(1 for r in rows if r["actual_status"] == "PAPER_PASS"), 12)
        self.assertEqual(sum(1 for r in rows if r["actual_status"] == "PAPER_REJECT"), 165)
        self.assertTrue(all(r["actual_status"] == "PAPER_REJECT"
                            for r in rows if r["category"] in ("insecure_role", "against_lean")))
        self.assertTrue(all(r["date"] <= "2026-12-26"
                            for r in rows if r["category"] != "after_cutoff"))

    def test_verdict_logic_partial_and_disputed(self):
        good = dict(self.summary)
        self.assertEqual(audit.verdict(good), "REPRODUCED")
        partial = dict(good)
        partial["paper_pass"] = 13
        partial["paper_reject"] = 164
        self.assertEqual(audit.verdict(partial), "PARTIAL")
        bad = dict(good)
        bad["insecure_role_rejected"] = 53
        self.assertEqual(audit.verdict(bad), "DISPUTED")
        bad2 = dict(good)
        bad2["no_live_path"] = False
        self.assertEqual(audit.verdict(bad2), "DISPUTED")
        bad3 = dict(good)
        bad3["all_expected_matched"] = False
        self.assertEqual(audit.verdict(bad3), "DISPUTED")

    def test_category_totals_and_reason_counts(self):
        self.assertEqual(len(self.summary["category_counts"]), 15)
        self.assertEqual(sum(self.summary["category_counts"].values()), 177)
        self.assertEqual(self.summary["reason_counts"].get("R_AGAINST_LEAN"), 12)
        self.assertGreater(self.summary["reason_counts"].get("R_INSECURE_ROLE", 0), 0)
        self.assertGreater(self.summary["reason_counts"].get("R_INJURY_STATUS", 0), 0)
        self.assertGreater(self.summary["reason_counts"].get("R_JUST_TRADED", 0), 0)


if __name__ == "__main__":
    unittest.main()
