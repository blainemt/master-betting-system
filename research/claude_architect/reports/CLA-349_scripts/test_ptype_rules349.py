#!/usr/bin/env python3
"""NEVER EXECUTED (python3 is refused in the worker session).

Compares the Python port with the jq goldens in tests/:
  tests/fixture_in.jsonl        -> tests/out_fixture.jsonl     (16 legs, 1 ticket, 1 slate row)
  tests/fixture_feed_only.jsonl -> tests/out_feed_only.jsonl   (empty-slate guard)

Run from this folder:  python3 -m unittest test_ptype_rules349 -v
"""
import os
import unittest

import ptype_rules349 as m

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")


def close(a, b):
    """Deep equality with a 1e-9 tolerance on floats (ints and floats compare by value)."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= 1e-9
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(close(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(close(x, y) for x, y in zip(a, b))
    return a == b


class StageParity(unittest.TestCase):
    def _run(self, name_in, name_out):
        got = m.run_stage(m.read_values(os.path.join(T, name_in)))
        want = m.read_values(os.path.join(T, name_out))
        self.assertEqual(len(got), len(want))
        for g, w in zip(got, want):
            self.assertTrue(close(g, w), msg="row differs:\n got  %r\n want %r" % (g, w))
        return got

    def test_fixture_matches_jq_golden(self):
        got = self._run("fixture_in.jsonl", "out_fixture.jsonl")
        legs = [r for r in got if r["row"] == "leg"]
        self.assertEqual(len(legs), 16)
        counts = {}
        for r in legs:
            counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
        self.assertEqual(counts, {"BLOCK_HARD": 2, "VETO_SHADOW": 5, "WARN": 4, "PASS": 5})

    def test_feed_only_gives_one_empty_slate_row(self):
        got = self._run("fixture_feed_only.jsonl", "out_feed_only.jsonl")
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["tickets"], 0)
        self.assertEqual(got[0]["S4_TRDEP_SLATE_USD_CAP"], [])

    def test_every_row_is_shadow_only(self):
        got = m.run_stage(m.read_values(os.path.join(T, "fixture_in.jsonl")))
        for r in got:
            self.assertEqual((r["action"], r["p_adj"], r["stake_usd"]), ("none", 0, 0))

    def test_name_key_strips_diacritics(self):
        self.assertEqual(m.name_key("Nikola Jokić"), "nikolajokic")
        self.assertEqual(m.name_key("Étienne Šarić"), "etiennesaric")
        self.assertEqual(m.name_key("Jabari Smith Jr."), "jabarismithjr")

    def test_exact_five_cent_width_is_wide(self):
        self.assertEqual(m.r4(0.94 - 0.89), 0.05)
        self.assertGreaterEqual(m.r4(0.94 - 0.89), 0.05)

    def test_rounding_is_half_away_from_zero(self):
        self.assertEqual(m.r4(0.00005), 0.0001)
        self.assertEqual(m.r4(1.42), 1.42)


if __name__ == "__main__":
    unittest.main()
