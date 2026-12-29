"""Unit tests for cla710_ump_block.py. CLA-736 copy: same tests, run against the patched port cla736_ump_block_fixed.py.

Run: python3 -m unittest research/claude_architect/reports/CLA-710_scripts/test_cla710_ump_block.py
1. golden: hand-derived expectations (golden_expect.jsonl; the jq stage passes all 102 checks).
2. parity: Python output == jq output (fixture_out.json and the two 2026-09-25 replays), every field.
3. invariants: weight 0 and action NONE everywhere.
"""
import json
import os
import sys
import unittest

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "CLA-710_scripts")
MOD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, MOD)
import cla736_ump_block_fixed as m  # noqa: E402


def load(name):
    with open(os.path.join(HERE, name)) as f:
        return json.load(f)


def norm(v):
    """jq prints integral numbers without a decimal; compare on that basis."""
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, float) and v.is_integer():
        return int(v)
    if isinstance(v, list):
        return [norm(x) for x in v]
    if isinstance(v, dict):
        return {k: norm(x) for k, x in v.items()}
    return v


class Golden(unittest.TestCase):
    def setUp(self):
        self.out = m.build(load("fixture_bundle.json"))
        with open(os.path.join(HERE, "golden_expect.jsonl")) as f:
            self.golden = [json.loads(x) for x in f if x.strip()]

    def test_golden(self):
        legs = {r["case_id"]: r for r in self.out["legs"]}
        tix = {t["ticket_id"]: t for t in self.out["tickets"]}
        n = 0
        for g in self.golden:
            row = legs[g["case_id"]] if "case_id" in g else tix[g["ticket_id"]]
            for k, v in g["expect"].items():
                n += 1
                self.assertEqual(norm(row[k]), norm(v), f"{g.get('case_id') or g.get('ticket_id')}.{k}")
        self.assertEqual(n, 102)

    def test_invariants(self):
        for r in self.out["legs"]:
            self.assertEqual(r["bum_weight"], 0)
            self.assertEqual((r["action"], r["parlay_action"], r["dabble_action"]), ("NONE", "NONE", "NONE"))
        for t in self.out["tickets"]:
            self.assertEqual(t["action"], "NONE")

    def test_requote_leg_not_ranked(self):
        legs = {r["case_id"]: r for r in self.out["legs"]}
        self.assertTrue(legs["C11"]["requote_required"])
        self.assertIsNone(legs["C11"]["tiebreak_rank_shadow"])

    def test_jq_round_half_away(self):
        self.assertEqual(m.r4(0.00005), 0.0001)
        self.assertEqual(m.r4(-0.00005), -0.0001)


class Parity(unittest.TestCase):
    CASES = [("fixture_bundle.json", "fixture_out.json"),
             ("replay_20260925_bundle_backfill.json", "replay_20260925_out_backfill.json"),
             ("replay_20260925_bundle_simclock.json", "replay_20260925_out_simclock.json")]

    def test_parity_with_jq(self):
        for src, ref in self.CASES:
            py, jq = norm(m.build(load(src))), norm(load(ref))
            self.assertEqual(len(py["legs"]), len(jq["legs"]), src)
            for a, b in zip(py["legs"], jq["legs"]):
                for k in b:
                    self.assertEqual(a.get(k), b[k], f"{src} {b['leg_key']} {k}")
            self.assertEqual(py["tickets"], jq["tickets"], src)


if __name__ == "__main__":
    unittest.main()
