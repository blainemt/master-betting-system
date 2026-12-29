"""Unit tests for cla342_rules.py against the jq fixture outputs.

NEVER RUN. This file was written in a runner that refuses python3. Neither it
nor cla342_rules.py has been executed. Run with:
  python3 -m unittest test_cla342_rules
from this folder.
"""
import json
import os
import unittest

import cla342_rules as m

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")


def rows(name):
    return m.read_jsonl(os.path.join(T, name))


def diffs(a, b, path="$"):
    """Paths where two parsed JSON values differ (numbers within 1e-9)."""
    if isinstance(a, bool) or isinstance(b, bool):
        return [] if a is b else [path]
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return [] if abs(a - b) <= 1e-9 else [path]
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(path + "." + k)
            else:
                out += diffs(a[k], b[k], path + "." + k)
        return out
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [path + ".length"]
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out += diffs(x, y, path + "[" + str(i) + "]")
        return out
    return [] if a == b else [path]


class TestHelpers(unittest.TestCase):
    def test_round_half_away_from_zero(self):
        self.assertEqual(m.jround(0.5), 1)
        self.assertEqual(m.jround(2.5), 3)
        self.assertEqual(m.jround(-0.5), -1)

    def test_name_key(self):
        self.assertEqual(m.nk("tim stutzle"), "TSTUTZLE")
        self.assertEqual(m.nk("Tim Stützle"), "TSTTZLE")
        self.assertEqual(m.nk("jean-gabriel pageau"), "JPAGEAU")


class TestStages(unittest.TestCase):
    def setUp(self):
        self.inputs = (rows("feed_fixture.jsonl") + rows("tickets_fixture.jsonl")
                       + rows("tickets_fixture_nullquote.jsonl"))
        self.expected_tickets = rows("expected_tickets_fixed.jsonl")
        with open(os.path.join(T, "expected_exposure_fixed.json"), encoding="utf-8") as f:
            self.expected_exposure = json.load(f)

    def test_tickets_match_jq(self):
        got = m.run_tickets(self.inputs)
        self.assertEqual(diffs(got, self.expected_tickets), [])

    def test_exposure_matches_jq(self):
        got = m.run_exposure(self.expected_tickets)
        self.assertEqual(diffs(got, self.expected_exposure), [])

    def test_exposure_from_port_tickets(self):
        got = m.run_exposure(m.run_tickets(self.inputs))
        self.assertEqual(diffs(got, self.expected_exposure), [])

    def test_exposure_empty_input(self):
        got = m.run_exposure([])
        self.assertEqual(got["tickets"], 0)
        self.assertEqual(got["legs"], [])


if __name__ == "__main__":
    unittest.main()
