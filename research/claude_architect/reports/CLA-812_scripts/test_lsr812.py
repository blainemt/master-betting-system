#!/usr/bin/env python3
"""Tests for lsr812_shadow.py plus parity and defect checks on CLA-788's prototype."""
import importlib.util
import json
import math
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


L812 = load("lsr812", os.path.join(HERE, "lsr812_shadow.py"))
L788 = load("lsr788", os.path.join(HERE, "..", "CLA-788_scripts", "lsr788_shadow.py"))


def sig_with(sport, family, s, n=100):
    w = L812.WalkForwardSigma()
    for _ in range(n):
        w.update(sport, family, s)
    return w


def leg(**kw):
    base = {"ticker": "T", "side": "no", "sport": "NBA", "leg_type": "tail_total_no", "family": "total",
            "game_key": "G1", "ask_now": 0.95, "bid_now": 0.94, "best_p_now": 0.95, "lead_min": 300,
            "strike": 251.5, "line_now": 224.5, "upper_tail": True}
    base.update(kw)
    return base


class T812(unittest.TestCase):
    def test_booster_pass(self):
        r = L812.score_leg(leg(), sig_with("NBA", "total", 17.7))
        self.assertEqual(r["verdict"], "PASS")
        self.assertAlmostEqual(r["p_model_now"], round(L812.phi(27 / 17.7), 4))

    def test_booster_swap_farther(self):
        r = L812.score_leg(leg(line_now=232.0), sig_with("NBA", "total", 17.7))
        self.assertEqual(r["verdict"], "SWAP")
        self.assertGreater(r["swap_to"]["same_game_strike"], 251.5)

    def test_never_tighter(self):
        # market mid under floor while model cushion is 2 sigma: same-k strike would be tighter
        r = L812.score_leg(leg(ask_now=0.89, bid_now=0.87, best_p_now=0.88, strike=260.5, line_now=225.0),
                           sig_with("NBA", "total", 17.7))
        self.assertEqual(r["verdict"], "SWAP")
        self.assertIsNone(r["swap_to"]["same_game_strike"])

    def test_margin_family_sigma(self):
        w = L812.WalkForwardSigma()
        for _ in range(50):
            w.update("NBA", "total", 17.7)
            w.update("NBA", "margin", 14.1)
        self.assertAlmostEqual(w.sigma("NBA", "margin"), 14.1)
        self.assertAlmostEqual(w.sigma("NBA", "total"), 17.7)

    def test_nfl_total_mult(self):
        w = sig_with("NFL", "total", 13.0)
        self.assertAlmostEqual(w.sigma("NFL", "total"), 13.0)
        r = L812.score_leg(leg(sport="NFL", strike=67.5, line_now=44.5), w)   # 1.77 sigma
        self.assertIn("WARN_NFL_TOTAL_FAT_TAIL", r["tags"])
        r = L812.score_leg(leg(sport="NFL", strike=71.5, line_now=44.5), w)   # 2.08 sigma
        self.assertNotIn("WARN_NFL_TOTAL_FAT_TAIL", r["tags"])
        self.assertAlmostEqual(sig_with("NFL", "margin", 12.3).sigma("NFL", "margin"), 12.3)

    def test_prot_rules(self):
        w = L812.WalkForwardSigma()
        p = dict(leg_type="player_prop", side="yes", protected=True, family=None, player="A")
        self.assertIn("BLOCK_PROT_ASK_LT_96", L812.score_leg(leg(ask_now=0.95, bid_now=0.94, **p), w)["tags"])
        self.assertEqual(L812.score_leg(leg(ask_now=0.97, bid_now=0.96, best_p_now=0.97, **p), w)["verdict"], "PASS")
        self.assertIn("BLOCK_WIDTH_GE_5C", L812.score_leg(leg(ask_now=0.97, bid_now=0.91, **p), w)["tags"])
        self.assertIn("BLOCK_YES_PROP_NOT_PROT", L812.score_leg(leg(ask_now=0.97, bid_now=0.96, leg_type="player_prop",
                                                                    side="yes", protected=False, family=None), w)["tags"])
        self.assertIn("BLOCK_PLAYER_NO_CEILING", L812.score_leg(leg(leg_type="player_prop", family=None), w)["tags"])

    def test_ncaab_and_lead(self):
        w = L812.WalkForwardSigma()
        self.assertEqual(L812.score_leg(leg(sport="NCAAB"), w)["verdict"], "BLOCK")
        self.assertEqual(L812.score_leg(leg(lead_min=800), sig_with("NBA", "total", 17.7))["verdict"], "HOLD")
        self.assertEqual(L812.score_leg(leg(lead_min=5), sig_with("NBA", "total", 17.7))["verdict"], "BLOCK")

    def test_caps(self):
        w = sig_with("NBA", "total", 17.7)
        p = dict(leg_type="player_prop", side="yes", protected=True, family=None, ask_now=0.97, bid_now=0.96, best_p_now=0.97)
        legs = [leg(**p, player="A", ticker="a1"), leg(**p, player="A", ticker="a2"), leg(**p, player="B", ticker="b"),
                leg(**p, player="C", ticker="c"), leg(**p, player="D", ticker="d"), leg(ticker="bo1"), leg(ticker="bo2")]
        rows = L812.apply_caps([L812.score_leg(l, w) for l in legs], legs)
        v = [r["verdict"] for r in rows]
        self.assertEqual(v.count("PASS"), 3)
        self.assertIn("CAP_PLAYER_SWITCH_PLAYER_NOT_RUNG", rows[1]["tags"])


class Parity788(unittest.TestCase):
    """Run CLA-788's prototype for the first time and compare with bl788 (jq)."""

    def test_total_parity_and_defects(self):
        gl = {}
        for l in open(os.path.join(HERE, "..", "CLA-754_scripts", "gl754.jsonl")):
            r = json.loads(l)
            gl[(r["sp"], str(r["ev"]))] = r
        n = bad = 0
        maxdiff = 0.0
        for l in open(os.path.join(HERE, "..", "CLA-788_scripts", "bl788.jsonl")):
            b = json.loads(l)
            if b["k"] != 1.5 or not b["typ"].startswith("tot_"):
                continue
            g = gl.get((b["sp"], str(b["ev"])))
            if g is None or g.get("tc") is None:
                continue
            w = L788.WalkForwardSigma()
            for _ in range(40):
                w.update(b["sp"], b["sig"])
            over = b["typ"] == "tot_over_no"
            p, _ = L788.booster_p(b["S"], g["tc"], w.sigma(b["sp"]), over)
            d = abs(p - b["pn"])
            maxdiff = max(maxdiff, d)
            n += 1
            bad += d > 1e-6
        print("parity788 totals n", n, "mismatch", bad, "maxdiff", maxdiff)
        self.assertGreater(n, 7000)
        self.assertEqual(bad, 0)

    def test_788_defect_tighter_swap(self):
        w = L788.WalkForwardSigma()
        for _ in range(50):
            w.update("NBA", 17.7)
        r = L788.score_leg({"ticker": "T", "side": "no", "sport": "NBA", "leg_type": "tail_total_no",
                            "ask_now": 0.89, "bid_now": 0.87, "strike": 260.5, "line_now": 225.0,
                            "line_build": 225.0, "over_no": True}, w)
        self.assertEqual(r["verdict"], "SWAP")
        self.assertLess(r["swap_to"]["same_game_strike"], 260.5)   # defect D4: tighter strike

    def test_788_defect_prot_not_checked(self):
        w = L788.WalkForwardSigma()
        r = L788.score_leg({"ticker": "P", "side": "yes", "sport": "NBA", "leg_type": "player_prop",
                            "ask_now": 0.93, "bid_now": 0.92}, w)
        self.assertEqual(r["verdict"], "KEEP")   # defect D5: *PROT under 96c passes


if __name__ == "__main__":
    unittest.main(verbosity=1)
