#!/usr/bin/env python3
"""Unit tests for cla711_gate.py. NOT EXECUTED in the worker (python is refused there).

The expected values come from running cla711_gate.jq on fx_batch.json; that output is
saved in fx_out.json. Run: python3 -m unittest test_cla711_gate (from this folder).
"""
import json
import os
import unittest

import cla711_gate as G

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    with open(os.path.join(HERE, name)) as f:
        return json.load(f)


def mk(n, live_index=None):
    legs = []
    for i in range(n):
        legs.append({"ticker": "KXNBAPTSPROT-26DEC21CHIMIA-CHIP%d-10" % (i % 16), "side": "yes",
                     "sport": "nba", "cls": "PROT_FLOOR_YES",
                     "tip_ts": 1799990000 if i == live_index else 1800010800,
                     "bid": 0.975 if i == 16 else 0.965, "ask": 0.985 if i == 16 else 0.975})
    return {"now_ts": 1800000000, "p_floor": 0.85, "legs": legs}


class TestGate(unittest.TestCase):
    def setUp(self):
        self.out = G.run_batch(load("fx_batch.json"))
        self.rows = {r["id"]: r for r in self.out["rows"]}

    def test_matches_jq_output_exactly(self):
        jq = load("fx_out.json")
        for a, b in zip(jq["rows"], self.out["rows"]):
            for k in ("gmb_asof", "gq_asof", "gmb_at_screen", "listing_growth", "p_leg",
                      "action", "reasons", "not_evaluated", "checks", "entity", "consumers"):
                self.assertEqual(a[k], b[k], (a["id"], k))
        self.assertEqual(jq["dabble16"], self.out["dabble16"])

    def test_ties_counted(self):
        # four stamps <= now (three tied at now); CLA-665 bsearch would return fewer
        self.assertEqual(self.rows["L1"]["gmb_asof"], 4)
        self.assertEqual(G.cnt([5, 5, 5, 9], 5), 3)

    def test_later_listing_ignored(self):
        self.assertEqual(G.cnt([1, 2, 3, 10], 3), 3)

    def test_requote_and_kalshi_reprice(self):
        r = self.rows["L1"]
        self.assertEqual(r["action"], "REQUOTE")
        self.assertEqual(r["checks"]["kalshi_steam"], "REPRICE")
        self.assertEqual(r["p_shift_cov"], 0)

    def test_standing_order_blocks(self):
        self.assertEqual(self.rows["L2"]["reasons"], ["wide_ask_96"])
        self.assertEqual(self.rows["L3"]["reasons"], ["prot_yes_mid"])
        self.assertEqual(self.rows["L4"]["reasons"], ["prot_required"])
        self.assertEqual(self.rows["L5"]["reasons"], ["ncaab_excluded"])
        self.assertEqual(self.rows["L11"]["reasons"], ["core_sport"])

    def test_book_steam(self):
        self.assertEqual(self.rows["L6"]["action"], "BLOCK")
        self.assertEqual(self.rows["L7"]["action"], "REPRICE")
        self.assertAlmostEqual(self.rows["L7"]["p_leg"], 0.90)
        self.assertEqual(self.rows["L8"]["checks"]["book_steam"], "NOT_EVALUATED")  # stale stamp
        self.assertFalse(self.rows["L8"]["consumers"]["prebet_audit"]["complete"])

    def test_news_and_live(self):
        self.assertEqual(self.rows["L9"]["action"], "HOLD")
        self.assertEqual(self.rows["L10"]["action"], "BLOCK")
        self.assertAlmostEqual(self.rows["L10"]["p_leg"], 0.85)

    def test_dabble16(self):
        self.assertEqual(G.run_batch(mk(17))["dabble16"]["status"], "OK_16")
        self.assertAlmostEqual(G.run_batch(mk(17))["dabble16"]["joint_p_indep"], 0.6206)
        self.assertEqual(G.run_batch(mk(15))["dabble16"]["status"], "INSUFFICIENT")
        self.assertEqual(G.run_batch(mk(17, live_index=3))["dabble16"]["n_legs"], 15)

    def test_jq_round(self):
        self.assertEqual(G.jq_round(2.5), 3)
        self.assertEqual(G.jq_round(-2.5), -3)


if __name__ == "__main__":
    unittest.main()
