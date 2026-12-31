#!/usr/bin/env python3
"""Deterministic tests for Lane 87 synthetic paper-only placement guard."""
from __future__ import annotations

import copy
import csv
import math
import unittest
from datetime import date
from pathlib import Path

import placement_guard as g

HERE = Path(__file__).resolve().parent


def valid_case(case_id="unit", **kw):
    return g.make_case(case_id, "unit", **kw)


class TestPassAndSyntheticScope(unittest.TestCase):
    def test_pass_cases_cover_six_sports_both_platforms(self):
        cases = g.build_cases()
        passes = [c for c in cases if c["group"] == "pass"]
        self.assertEqual(len(passes), 12)
        self.assertEqual({c["sport"] for c in passes}, set(g.CORE_SPORTS))
        platforms_by_sport = {(c["sport"], c["platform"]) for c in passes}
        for sport in g.CORE_SPORTS:
            self.assertIn((sport, "kalshi"), platforms_by_sport)
            self.assertIn((sport, "dabble"), platforms_by_sport)
        for c in passes:
            r = g.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_PASS", (c["case_id"], r))
            self.assertEqual(r["reasons"], [])
            self.assertFalse(r["live_placement"])

    def test_status_domain_and_no_live_path(self):
        self.assertEqual(g.STATUSES, ("PAPER_PASS", "PAPER_REJECT"))
        self.assertFalse(g.LIVE_PLACEMENT_ENABLED)
        self.assertFalse(g.live_placement_path_exists())
        r = g.evaluate_case(valid_case())
        self.assertEqual(r["status"], "PAPER_PASS")
        self.assertFalse(r["live_placement"])
        self.assertFalse(hasattr(g, "place_order"))
        source = (HERE / "placement_guard.py").read_text(encoding="utf-8")
        for forbidden in ("sqlite3", "urllib", "requests", "socket", "subprocess"):
            self.assertNotIn(forbidden, source)

    def test_result_deterministic_and_input_not_mutated(self):
        case = g.build_cases()[0]
        original = copy.deepcopy(case)
        r1 = g.evaluate_case(case)
        r2 = g.evaluate_case(case)
        self.assertEqual(r1, r2)
        self.assertEqual(case, original)
        self.assertEqual(r1["reasons"], sorted(r1["reasons"]))


class TestSportDateStakeProtected(unittest.TestCase):
    def test_sport_guard(self):
        for sport in g.REJECTED_SPORTS:
            c = valid_case(sport=sport)
            r = g.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT")
            self.assertIn("sport_not_core6", r["reasons"])
        for sport in g.CORE_SPORTS:
            self.assertEqual(g.evaluate_case(valid_case(sport=sport))["status"], "PAPER_PASS")
        self.assertEqual(g.evaluate_case(valid_case(sport=123))["status"], "PAPER_REJECT")

    def test_date_guard_cutoff_and_holdout(self):
        self.assertEqual(g.evaluate_case(valid_case(date_value="2026-12-26"))["status"], "PAPER_PASS")
        self.assertEqual(g.evaluate_case(valid_case(date_value=date(2026, 12, 26)))["status"], "PAPER_PASS")
        r27 = g.evaluate_case(valid_case(date_value="2026-12-27"))
        self.assertEqual(r27["status"], "PAPER_REJECT")
        self.assertIn("date_after_2026-12-26", r27["reasons"])
        r28 = g.evaluate_case(valid_case(date_value="2026-12-28"))
        self.assertIn("date_after_2026-12-26", r28["reasons"])
        self.assertIn("holdout_window_blocked", r28["reasons"])
        rbad = g.evaluate_case(valid_case(date_value="2026-02-30"))
        self.assertEqual(rbad["status"], "PAPER_REJECT")
        self.assertIn("date_invalid", rbad["reasons"])
        self.assertIn("date_invalid", g.evaluate_case(valid_case(date_value="2026-12-26T00:00:00"))["reasons"])

    def test_stake_guard_positive_finite_dollars_only(self):
        for good in (1, 1.0, 5.5, 0.01):
            self.assertEqual(g.evaluate_case(valid_case(stake_dollars=good))["status"], "PAPER_PASS")
        bads = (0, -1, -0.01, True, False, "10", "garbage", float("nan"),
                float("inf"), float("-inf"), None, [5])
        for bad in bads:
            r = g.evaluate_case(valid_case(stake_dollars=bad))
            self.assertEqual(r["status"], "PAPER_REJECT", f"{bad!r}")
            self.assertIn("stake_invalid", r["reasons"])

    def test_protected_picks_guard(self):
        for bad in (False, None, 0, "true"):
            r = g.evaluate_case(valid_case(platform="kalshi", protected_picks=bad))
            self.assertEqual(r["status"], "PAPER_REJECT")
            self.assertIn("protected_picks_disabled", r["reasons"])
        self.assertEqual(g.evaluate_case(valid_case(platform="kalshi", protected_picks=True))["status"], "PAPER_PASS")
        missing = valid_case(platform="kalshi")
        missing.pop("protected_picks")
        self.assertIn("protected_picks_disabled", g.evaluate_case(missing)["reasons"])


class TestProtTagDabbleAndProbability(unittest.TestCase):
    def test_prot_tag_exact_suffix_and_every_yes_prop(self):
        good = valid_case()
        self.assertEqual(g.evaluate_case(good)["status"], "PAPER_PASS")
        for bad_ticker in ("KXNBA-SYN-00", "KXNBA-SYN-00*prot",
                           "KXNBA-SYN-00*PROTX", "KXNBA-SYN-00PROT",
                           "KXNBA-SYN-00*PROT "):
            leg = g.make_leg(0, sport="NBA", ticker=bad_ticker)
            r = g.evaluate_case(valid_case(legs=[leg]))
            self.assertEqual(r["status"], "PAPER_REJECT", bad_ticker)
            self.assertIn("yes_prop_missing_prot", r["reasons"])
        # NO player prop and non-player game line do not require *PROT.
        no_leg = g.make_leg(0, sport="NBA", side="NO", lean="UNDER", line=3.5,
                            main_line=3.0, is_player_prop=True, ticker="KXNBA-SYN-NO")
        self.assertEqual(g.evaluate_case(valid_case(legs=[no_leg]))["status"], "PAPER_PASS")
        game_leg = g.make_leg(0, sport="NBA", side="YES", lean="OVER", line=2.5,
                              main_line=3.0, is_player_prop=False, ticker="KXNBA-TOTAL-1")
        self.assertEqual(g.evaluate_case(valid_case(legs=[game_leg]))["status"], "PAPER_PASS")
        # One bad leg rejects the whole ticket.
        mixed = [g.make_leg(0), g.make_leg(1), g.make_leg(2, ticker="KXNBA-SYN-02")]
        r_mixed = g.evaluate_case(valid_case(legs=mixed))
        self.assertEqual(r_mixed["status"], "PAPER_REJECT")
        self.assertIn("yes_prop_missing_prot", r_mixed["reasons"])

    def test_dabble_exact_16_legs_and_kalshi_lengths(self):
        c16 = valid_case(platform="dabble", leg_count=16)
        self.assertEqual(g.evaluate_case(c16)["status"], "PAPER_PASS")
        for count in (0, 1, 15, 17, 32):
            c = valid_case(platform="dabble", leg_count=count)
            r = g.evaluate_case(c)
            self.assertEqual(r["status"], "PAPER_REJECT", count)
            if count != 0:
                self.assertIn("dabble_legs_not_16", r["reasons"])
            else:
                self.assertIn("legs_invalid", r["reasons"])
        for count in (1, 3, 5, 16, 45):
            self.assertEqual(g.evaluate_case(valid_case(platform="kalshi", leg_count=count))["status"], "PAPER_PASS")

    def test_model_prob_present_finite_floor_and_at_least_ask(self):
        boundaries = [(0.85, 0.85), (0.90, 0.90), (0.95, 0.90), (0.90, 0.85)]
        for p, ask in boundaries:
            c = valid_case(legs=[g.make_leg(0, model_prob=p, ask=ask)])
            self.assertEqual(g.evaluate_case(c)["status"], "PAPER_PASS", (p, ask))
        bad_probs = [
            ("missing", None), ("string", "0.95"), ("bool", True),
            ("nan", float("nan")), ("inf", float("inf")), ("neg_inf", float("-inf")),
            ("below_floor", 0.849), ("zero", 0.0), ("above_one", 1.2),
        ]
        for name, val in bad_probs:
            leg = g.make_leg(0)
            if name == "missing":
                leg.pop("model_prob")
            else:
                leg["model_prob"] = val
            r = g.evaluate_case(valid_case(legs=[leg]))
            self.assertEqual(r["status"], "PAPER_REJECT", name)
            if name in ("missing", "string", "bool", "nan", "inf", "neg_inf", "above_one"):
                self.assertIn("model_prob_invalid", r["reasons"])
            elif name == "below_floor":
                self.assertIn("model_prob_below_0.85", r["reasons"])
        r_ask = g.evaluate_case(valid_case(legs=[g.make_leg(0, model_prob=0.90, ask=0.91)]))
        self.assertEqual(r_ask["status"], "PAPER_REJECT")
        self.assertIn("model_prob_below_ask", r_ask["reasons"])
        # Every leg checked, not just first.
        mixed = [g.make_leg(0, model_prob=0.95, ask=0.90),
                 g.make_leg(1, model_prob=0.84, ask=0.80),
                 g.make_leg(2, model_prob=0.95, ask=0.90)]
        self.assertIn("model_prob_below_0.85", g.evaluate_case(valid_case(legs=mixed))["reasons"])
        mixed2 = [g.make_leg(0), g.make_leg(1, model_prob=0.88, ask=0.91)]
        self.assertIn("model_prob_below_ask", g.evaluate_case(valid_case(legs=mixed2))["reasons"])


class TestSideFirstDirection(unittest.TestCase):
    def test_valid_mapping_and_line_relation(self):
        over_yes = g.make_leg(0, lean="OVER", side="YES", line=2.5, main_line=3.0)
        under_no = g.make_leg(1, lean="UNDER", side="NO", line=3.5, main_line=3.0,
                              is_player_prop=True, ticker="KXNBA-SYN-01")
        self.assertEqual(g.evaluate_case(valid_case(legs=[over_yes, under_no]))["status"], "PAPER_PASS")
        # Game-line pass (no *PROT required when not a player prop).
        game = g.make_leg(0, lean="UNDER", side="NO", line=3.5, main_line=3.0,
                          is_player_prop=False, ticker="KXNBA-TOTAL-2")
        self.assertEqual(g.evaluate_case(valid_case(legs=[game]))["status"], "PAPER_PASS")

    def test_side_mapping_inversions_reject(self):
        for lean, side in (("OVER", "NO"), ("UNDER", "YES")):
            leg = g.make_leg(0, lean=lean, side=side, line=2.5 if lean == "OVER" else 3.5,
                             main_line=3.0)
            r = g.evaluate_case(valid_case(legs=[leg]))
            self.assertEqual(r["status"], "PAPER_REJECT")
            self.assertIn("direction_side_mismatch", r["reasons"])

    def test_line_alt_relation_strict(self):
        cases = [
            ("OVER", "YES", 3.0, 3.0, "over_line_not_lower_alt"),
            ("OVER", "YES", 3.5, 3.0, "over_line_not_lower_alt"),
            ("UNDER", "NO", 3.0, 3.0, "under_line_not_higher_alt"),
            ("UNDER", "NO", 2.5, 3.0, "under_line_not_higher_alt"),
        ]
        for lean, side, line, main_line, reason in cases:
            leg = g.make_leg(0, lean=lean, side=side, line=line, main_line=main_line)
            r = g.evaluate_case(valid_case(legs=[leg]))
            self.assertEqual(r["status"], "PAPER_REJECT", (lean, side, line, main_line))
            self.assertIn(reason, r["reasons"])

    def test_invalid_direction_fields_and_every_leg(self):
        bad_lean = g.make_leg(0, lean="SIDEWAYS", side="YES", line=2.5, main_line=3.0)
        self.assertIn("lean_invalid", g.evaluate_case(valid_case(legs=[bad_lean]))["reasons"])
        bad_side = g.make_leg(0, lean="OVER", side="MAYBE", line=2.5, main_line=3.0)
        self.assertIn("side_invalid", g.evaluate_case(valid_case(legs=[bad_side]))["reasons"])
        bad_line = g.make_leg(0, lean="OVER", side="YES", line=float("nan"), main_line=3.0)
        self.assertIn("line_invalid", g.evaluate_case(valid_case(legs=[bad_line]))["reasons"])
        mixed = [g.make_leg(0), g.make_leg(1, lean="OVER", side="NO", line=2.5, main_line=3.0)]
        self.assertEqual(g.evaluate_case(valid_case(legs=mixed))["status"], "PAPER_REJECT")


class TestCasesAndOutputs(unittest.TestCase):
    def test_cases_cover_every_guard_with_pass_and_reject(self):
        cases = g.build_cases()
        self.assertEqual(len(cases), 44)
        groups = {}
        for c in cases:
            groups.setdefault(c["group"], []).append(c)
        self.assertEqual(len(groups["pass"]), 12)
        for group in ("sport", "date", "stake", "protected_picks", "prot_tag",
                      "dabble_legs", "model_prob", "direction"):
            self.assertIn(group, groups, group)
            self.assertGreaterEqual(len(groups[group]), 2, group)
            for c in groups[group]:
                r = g.evaluate_case(c)
                self.assertEqual(r["status"], "PAPER_REJECT", c["case_id"])
                self.assertTrue(r["reasons"], c["case_id"])
        for sport in g.CORE_SPORTS:
            self.assertTrue(any(c["sport"] == sport for c in cases))
            self.assertTrue(any(c["sport"] == sport and g.evaluate_case(c)["status"] == "PAPER_REJECT"
                                for c in cases))
        counts = {st: sum(g.evaluate_case(c)["status"] == st for c in cases)
                  for st in g.STATUSES}
        self.assertEqual(counts, {"PAPER_PASS": 12, "PAPER_REJECT": 32})

    def test_csv_case_ledger_matches_guard_outputs(self):
        path = HERE / "placement_cases.csv"
        self.assertTrue(path.is_file(), "run placement_guard.py --write-cases")
        with path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 44)
        self.assertEqual(set(rows[0].keys()), set(g.CSV_FIELDS))
        cases = {c["case_id"]: c for c in g.build_cases()}
        self.assertEqual({r["case_id"] for r in rows}, set(cases))
        seen_sports = set()
        seen_groups = set()
        for row in rows:
            case = cases[row["case_id"]]
            result = g.evaluate_case(case)
            self.assertEqual(row["status"], result["status"])
            self.assertEqual(row["expected_status"], result["status"])
            self.assertIn(row["status"], g.STATUSES)
            self.assertEqual(row["reasons"], "|".join(result["reasons"]))
            seen_sports.add(row["sport"])
            seen_groups.add(row["group"])
        self.assertTrue(set(g.CORE_SPORTS).issubset(seen_sports))
        self.assertTrue(set(g.REJECTED_SPORTS).issubset(seen_sports))
        self.assertEqual(seen_groups, set(g.build_cases()[i]["group"] for i in range(len(g.build_cases()))))

    def test_report_labels_are_synthetic_and_no_live_claim(self):
        path = HERE / "REPORT.md"
        self.assertTrue(path.is_file())
        text = path.read_text(encoding="utf-8")
        self.assertIn("SYNTHETIC", text.upper())
        self.assertIn("PAPER_PASS", text)
        self.assertIn("PAPER_REJECT", text)
        self.assertIn("no live placement path", text.lower())
        self.assertIn("Blaine", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
