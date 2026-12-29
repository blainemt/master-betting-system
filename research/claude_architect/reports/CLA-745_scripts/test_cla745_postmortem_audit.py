"""Parity and rule tests for cla745_postmortem_audit (not executed in the CLA-745 session).

Run: python3 -m unittest discover -s /workspace/master-betting/research/claude_architect/reports/CLA-745_scripts -p "test_cla745*.py"
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import cla745_postmortem_audit as pm  # noqa: E402


def _load():
    with open(os.path.join(HERE, "fixtures745.jsonl")) as f:
        legs = [json.loads(line) for line in f if line.strip()]
    with open(os.path.join(HERE, "fixtures745_expected.json")) as f:
        expected = json.load(f)
    return legs, expected


class Parity(unittest.TestCase):
    def test_matches_jq_output(self):
        legs, expected = _load()
        self.assertEqual(pm.run(legs), expected)


class Rules(unittest.TestCase):
    def test_tag_order(self):
        self.assertEqual(pm.tag_leg({"sp": "cbb", "lead": -5, "blead": -5}), "PM_SCOPE_NCAAB")
        self.assertEqual(pm.tag_leg({"sp": "nba", "lead": None, "blead": 10}), "PM_TRUE_START_UNKNOWN")
        self.assertEqual(pm.tag_leg({"sp": "nba", "lead": -30, "blead": 150}), "PM_INPLAY_START_LATE")

    def test_early_window_bounds(self):
        self.assertTrue(pm.is_early({"lead": -20}))
        self.assertFalse(pm.is_early({"lead": -21}))
        self.assertFalse(pm.is_early({"lead": 0}))

    def test_verdict_precedence(self):
        legs = [{"sp": "nba", "lead": 50, "blead": None}, {"sp": "nba", "lead": -3, "blead": -3}]
        self.assertEqual(pm.ticket_verdict(legs), "REFUSE_INPLAY")
        self.assertEqual(pm.ticket_verdict(legs[:1]), "REFUSE_NO_START")

    def test_excess(self):
        r = pm.excess_misses([{"hit": 0, "a": 0.9}, {"hit": 1, "a": 0.9}, {"hit": None, "a": 0.9}])
        self.assertEqual(r, {"n": 2, "miss": 1, "exp": 0.2, "excess": 0.8})

    def test_shadow_floor(self):
        self.assertEqual(pm.shadow_floor_p(0.93, 5), 0.83)
        self.assertEqual(pm.shadow_floor_p(0.93, 45), 0.93)
        self.assertEqual(pm.shadow_floor_p(0.93, None), 0.93)

    def test_submit_guard(self):
        self.assertTrue(pm.in_play_at_submit(1000, 1030))
        self.assertFalse(pm.in_play_at_submit(1000, 1100))
        self.assertIsNone(pm.in_play_at_submit(1000, None))


if __name__ == "__main__":
    unittest.main()
