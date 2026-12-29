"""Unit tests for the CLA-800 T800 translator refit (not executed in the research runner).

Run:  python3 -m unittest /workspace/master-betting/research/claude_architect/reports/CLA-800_scripts/test_t800.py
"""
import json
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import t800_translator as T  # noqa: E402


def load(name):
    with open(os.path.join(HERE, name)) as f:
        return json.load(f)


class TestT800(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fx = load("t800_fixtures.json")
        cls.gold = load("t800_fixture_out.json")
        cls.out = T.t800(cls.fx["legs"], prod=cls.fx["prod"], fit=cls.fx["fit"],
                         floors=tuple(cls.fx["floors"]), fit_version=cls.fx["fit_version"])
        cls.by = {r["ticker"]: r for r in cls.out["rows"]}

    def test_parity_with_jq_golden(self):
        """Every row equals the executed jq output (t800_fixture_out.json) field by field."""
        self.assertEqual(len(self.out["rows"]), len(self.gold["rows"]))
        for got, exp in zip(self.out["rows"], self.gold["rows"]):
            for k, v in exp.items():
                if isinstance(v, float):
                    self.assertAlmostEqual(got[k], v, places=4, msg="%s %s" % (exp["ticker"], k))
                else:
                    self.assertEqual(got[k], v, msg="%s %s" % (exp["ticker"], k))

    def test_identity_when_fit_equals_production(self):
        """With fitted SDs set to production values, sharp_p_fit reproduces sharp_p (jq: max diff 2e-10)."""
        fit = {"nba": {"sp": 12.0, "tt": 18.0 / math.sqrt(2), "to": 18.0}}
        out = T.t800(self.fx["legs"], prod=self.fx["prod"], fit=fit)
        for r in out["rows"]:
            if r["sport"] == "NBA" and r["translator_status"] == "REFIT":
                self.assertAlmostEqual(r["sharp_p_fit"], r["sharp_p"], places=4, msg=r["ticker"])

    def test_nba_spread_moves_down_team_total_moves_up(self):
        self.assertAlmostEqual(self.by["FX01-NBASPREAD-MIN23"]["sharp_p_fit"], 0.9784, places=4)
        self.assertLess(self.by["FX01-NBASPREAD-MIN23"]["shift"], 0)
        self.assertAlmostEqual(self.by["FX02-NBATT-GSW86"]["sharp_p_fit"], 0.9605, places=4)
        self.assertAlmostEqual(self.by["FX02-NBATT-GSW86"]["implied_mean"], 105.6943, places=3)
        self.assertGreater(self.by["FX03-NBATT-DEN138"]["shift"], 0)

    def test_total_normal_shift(self):
        r = self.by["FX04-NBATOTAL-241"]
        self.assertEqual(r["method"], "NORMAL_SHIFT")
        self.assertAlmostEqual(r["implied_mean"], 230.5916, places=3)
        self.assertAlmostEqual(r["sharp_p_fit"], 0.7172, places=4)

    def test_unfitted_sport_keeps_production_and_flags(self):
        r = self.by["FX05-NHLTT-VGK6"]
        self.assertEqual(r["translator_status"], "FIT_UNAVAILABLE")
        self.assertIsNone(r["sharp_p_fit"])
        self.assertIn("SHARP_SD_UNFITTED", r["flags"])
        self.assertEqual(r["p_floor"], r["mid"])

    def test_inplay_model_leg_invalid(self):
        r = self.by["FX06-NCAAFSPREAD-VT15"]
        self.assertEqual(r["translator_status"], "INPLAY_INVALID")
        self.assertIn("SHARP_INPLAY_FULLGAME_SD", r["flags"])

    def test_exact_and_no_sharp(self):
        self.assertEqual(self.by["FX07-NCAAFGAME-SCAR"]["translator_status"], "EXACT_PASS")
        self.assertEqual(self.by["FX07-NCAAFGAME-SCAR"]["shift"], 0)
        self.assertEqual(self.by["FX10-NBASPREAD-EXACT"]["translator_status"], "EXACT_PASS")
        r = self.by["FX08-NBAPTSPROT-P1-25"]
        self.assertEqual(r["translator_status"], "NO_SHARP")
        self.assertEqual(r["flags"], [])

    def test_floor_flip_and_shift_flag(self):
        r = self.by["FX09-NBATT-LOW"]
        self.assertIn("FLOOR_FLIP_90", r["flags"])
        self.assertIn("TRANSLATOR_SHIFT_2C", r["flags"])
        self.assertAlmostEqual(r["p_floor"], 0.908, places=4)

    def test_no_bid_mid_is_ask(self):
        r = self.by["FX11-NBASPREAD-NOBID"]
        self.assertEqual(r["mid"], 0.93)
        self.assertAlmostEqual(r["p_floor"], 0.9279, places=4)

    def test_summary_counts(self):
        s = self.out["summary"]
        self.assertEqual(s["status_counts"], self.gold["summary"]["status_counts"])
        self.assertEqual(s["flag_counts"], self.gold["summary"]["flag_counts"])


if __name__ == "__main__":
    unittest.main()
