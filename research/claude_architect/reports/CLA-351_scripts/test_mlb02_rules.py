"""Tests for mlb02_rules.py against the jq goldens.

NOT EXECUTED in this session (2026-12-27): every python3 form was refused by the runner.
Run later with:  python3 -m unittest test_mlb02_rules  (from this folder).
"""
import os
import unittest

import mlb02_rules as m

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")


def _close(a, b):
    if a is None or b is None:
        return a is b
    return abs(a - b) < 1e-12


class LintGolden(unittest.TestCase):
    def setUp(self):
        self.tickets = m.read_jsonl(os.path.join(T, "fixture_tickets.jsonl"))
        self.golden = m.read_jsonl(os.path.join(T, "golden_lint.jsonl"))

    def test_same_count(self):
        self.assertEqual(len(self.tickets), len(self.golden))
        self.assertEqual(len(self.golden), 13)

    def test_rows_equal_golden(self):
        for tk, g in zip(self.tickets, self.golden):
            got = m.lint_ticket(tk)
            for key in ("schema", "ticket_id", "venue", "n_legs", "n_k_legs", "codes", "verdict"):
                self.assertEqual(got[key], g[key], (tk["ticket_id"], key))
            self.assertTrue(_close(got["p_k_block"], g["p_k_block"]), tk["ticket_id"])

    def test_expected_verdicts(self):
        want = {"T01_kalshi_clean_prot96": ("PASS", []),
                "T02_dabble_opposing_starters": ("PASS", ["MLB02_OPPOSING_STARTERS_OK"]),
                "T03_kalshi_no_ceiling": ("BLOCK", ["MLB02_NO_CEILING"]),
                "T04_kalshi_plain_yes": ("BLOCK", ["MLB02_PLAIN_YES"]),
                "T05_kalshi_prot_under_96": ("BLOCK", ["MLB02_PROT_UNDER_96"]),
                "T06_kalshi_nested_rung": ("BLOCK", ["MLB02_NESTED_RUNG"]),
                "T07_kalshi_k_leg_cap": ("BLOCK", ["MLB02_K_LEG_CAP"]),
                "T08_dabble_under_93": ("BLOCK", ["MLB02_DABBLE_UNDER_93"]),
                "T09_dabble_15_legs": ("BLOCK", ["MLB02_DABBLE_LEGS_NE_16"]),
                "T10_kalshi_chase_gate": ("BLOCK", ["MLB02_CHASE_GATE"]),
                "T11_kalshi_ask_anchor": ("WARN", ["MLB02_ASK_ANCHOR"]),
                "T12_kalshi_same_game_other": ("WARN", ["MLB02_SAME_GAME_OTHER"]),
                "T13_dabble_clean_16": ("PASS", [])}
        for tk in self.tickets:
            got = m.lint_ticket(tk)
            self.assertEqual((got["verdict"], got["codes"]), want[tk["ticket_id"]])

    def test_null_ask_guards(self):
        leg = {"kind": "pitcher_k", "side": "yes", "slate_date": "2026-06-16", "game_pk": 1, "pitcher_id": 2,
               "rung": 2, "ask": None, "mid": None, "is_prot": True, "p_leg": 0.95, "chase_action": "none"}
        got = m.lint_ticket({"ticket_id": "n", "venue": "kalshi", "stake_dollars": 2.5, "legs": [leg]})
        self.assertIn("MLB02_PROT_UNDER_96", got["codes"])
        self.assertIn("MLB02_ASK_ANCHOR", got["codes"])
        self.assertIsNone(got["p_k_block"])

    def test_is_prot_false_is_plain(self):
        leg = {"kind": "pitcher_k", "side": "yes", "slate_date": "2026-06-16", "game_pk": 1, "pitcher_id": 2,
               "rung": 2, "ask": 0.97, "mid": 0.95, "is_prot": False, "p_leg": 0.95}
        got = m.lint_ticket({"ticket_id": "p", "venue": "kalshi", "stake_dollars": 2.5, "legs": [leg]})
        self.assertEqual(got["codes"], ["MLB02_PLAIN_YES"])


class ExposureGolden(unittest.TestCase):
    def setUp(self):
        self.wave = m.read_jsonl(os.path.join(T, "fixture_wave.jsonl"))
        self.golden = m.read_jsonl(os.path.join(T, "golden_exposure.jsonl"))

    def test_rows_equal_golden(self):
        got = m.exposure(self.wave)
        self.assertEqual(len(got), len(self.golden))
        for a, g in zip(got, self.golden):
            for key in ("schema", "level", "slate_date", "pitcher_id", "game_pk", "tickets", "breach", "code"):
                self.assertEqual(a[key], g[key], key)
            for key in ("dollars", "wave_dollars", "share", "cap"):
                self.assertTrue(_close(a[key], g[key]), key)

    def test_boundary_is_not_a_breach(self):
        rows = {(r["level"], r["pitcher_id"], r["game_pk"]): r for r in m.exposure(self.wave)}
        self.assertFalse(rows[("starter", 805673, None)]["breach"])      # share exactly 0.30
        self.assertTrue(rows[("starter", 678022, None)]["breach"])       # share 0.40
        self.assertTrue(rows[("game", None, 824991)]["breach"])          # share 0.50
        self.assertFalse(rows[("game", None, 822888)]["breach"])         # share 0.30


class RulesAgainstShadow(unittest.TestCase):
    def test_first_200_rows(self):
        starters = m.read_jsonl(os.path.join(HERE, "starters351.jsonl"))
        shadow = m.read_jsonl(os.path.join(HERE, "shadow_rules_2026.jsonl"))
        got = m.rules_rows(starters)
        self.assertEqual(len(got), len(shadow))
        for a, g in zip(got[:200], shadow[:200]):
            self.assertEqual(a, g)

    def test_class_cuts(self):
        self.assertEqual(m.k_class(None), "NONE")
        self.assertEqual(m.k_class({"ask": 0.96}), "FLOOR_96")
        self.assertEqual(m.k_class({"ask": 0.95}), "FLOOR_93")
        self.assertEqual(m.k_class({"ask": 0.93}), "FLOOR_93")
        self.assertEqual(m.k_class({"ask": 0.92}), "FLOOR_90")


if __name__ == "__main__":
    unittest.main()
