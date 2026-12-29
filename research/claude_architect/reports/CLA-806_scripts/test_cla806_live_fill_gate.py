"""Unit tests for cla806_live_fill_gate.py (CLA-806, research only).

The expected files were produced by the executed jq stages
(stage_a_leg_tagger.jq, stage_b_ticket_gate.jq) on the fixtures. The port must
reproduce them field by field in replay mode. Not executed in the CLA-806 runner
(python3 refused); run with:  python3 -m unittest test_cla806_live_fill_gate -v
from inside this folder, or pass the folder on PYTHONPATH.
"""
import json
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import cla806_live_fill_gate as g  # noqa: E402


def _load(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


FIX_LEGS_ALL = _load("fixtures806_legs.jsonl")
FIX_LEGS = [r for r in FIX_LEGS_ALL if "ncand" not in r]
FIX_S1 = [r for r in FIX_LEGS_ALL if "ncand" in r]
FIX_TICKETS = _load("fixtures806_tickets.jsonl")
EXP_LEGS = _load("fixtures806_legs_expected.jsonl")
EXP_SHADOW = _load("fixtures806_shadow_expected.jsonl")


def _eq(a, b, tol=1e-9):
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b or a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(a, b, rel_tol=0, abs_tol=tol)
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(_eq(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_eq(x, y, tol) for x, y in zip(a, b))
    return a == b


class ParityWithJq(unittest.TestCase):
    def setUp(self):
        self.tagged = g.tag_legs(FIX_LEGS, FIX_S1)
        self.shadow = g.gate_tickets(FIX_TICKETS, self.tagged)

    def test_leg_rows_match_jq(self):
        self.assertEqual(len(self.tagged), len(EXP_LEGS))
        for got, exp in zip(self.tagged, EXP_LEGS):
            for k in exp:
                self.assertTrue(_eq(got[k], exp[k]), f"{exp['leg']} field {k}: {got[k]!r} != {exp[k]!r}")
            self.assertEqual(set(got), set(exp))

    def test_ticket_rows_match_jq(self):
        self.assertEqual(len(self.shadow), len(EXP_SHADOW))
        for got, exp in zip(self.shadow, EXP_SHADOW):
            for k in exp:
                self.assertTrue(_eq(got[k], exp[k]), f"{exp['ticket']} field {k}: {got[k]!r} != {exp[k]!r}")
            self.assertEqual(set(got), set(exp))


class NamedCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tagged = g.tag_legs(FIX_LEGS, FIX_S1)
        cls.shadow = {t["ticket"]: t for t in g.gate_tickets(FIX_TICKETS, cls.tagged)}
        cls.live = g.tag_legs(FIX_LEGS, FIX_S1, mode="live")

    def leg(self, ticket, needle, rows=None):
        rows = rows if rows is not None else self.tagged
        hits = [r for r in rows if r["ticket"] == ticket and needle in r["leg"]]
        self.assertEqual(len(hits), 1, f"{ticket} {needle}")
        return hits[0]

    def test_protas_yes_is_not_prot(self):
        r = self.leg("FX1", "PROTAS")
        self.assertFalse(r["prot_yes"])
        self.assertNotIn("R1_SWAP", r["actions"])

    def test_tatum_955_mid_swaps_at_95c(self):
        r = self.leg("FX1", "TATUM")
        self.assertTrue(r["prot_yes"])
        self.assertEqual(r["p_leg_c"], 95)
        self.assertIsInstance(r["p_leg_c"], int)
        self.assertIn("R1_SWAP", r["actions"])

    def test_brown_96c_no_swap(self):
        r = self.leg("FX2", "BROWN")
        self.assertEqual(r["p_leg_c"], 96)
        self.assertNotIn("R1_SWAP", r["actions"])

    def test_ncaab_by_prefix_with_blank_sport(self):
        r = self.leg("FX3", "KXNCAAMBTOTAL")
        self.assertEqual(r["sport"], "")
        self.assertTrue(r["ncaab"])
        self.assertIn("R2_REMOVE_NCAAB", r["actions"])

    def test_brunson_null_start(self):
        r = self.leg("FX3", "BRUNSON")
        self.assertIn("START_UNKNOWN", r["labels"])
        self.assertIn("L3_UNVERIFIED", r["labels"])
        self.assertEqual(r["actions"], [])
        rl = self.leg("FX3", "BRUNSON", self.live)
        self.assertIn("HOLD_START_UNKNOWN", rl["actions"])

    def test_james_live_minute_10(self):
        r = self.leg("FX3", "LJAMES")
        self.assertEqual(r["actions"], ["L3_BLOCK", "F4_BLOCK_STARTED"])
        self.assertEqual(self.shadow["FX3"]["verdict"], "BLOCK")

    def test_live_ticket_requested_skips_f4_not_l3(self):
        rows = g.tag_legs(FIX_LEGS, FIX_S1, mode="live", live_ticket_requested=True)
        r = self.leg("FX3", "LJAMES", rows)
        self.assertIn("L3_BLOCK", r["actions"])
        self.assertNotIn("F4_BLOCK_STARTED", r["actions"])
        self.assertEqual(self.leg("FX3", "GSW12", rows)["actions"], [])

    def test_gsw_alt_spread_live_30_f4_only(self):
        r = self.leg("FX3", "GSW12")
        self.assertEqual(r["actions"], ["F4_BLOCK_STARTED"])

    def test_nhl_total_steam_repriced(self):
        r = self.leg("FX2", "KXNHLTOTAL")
        self.assertEqual(r["steam_c"], -3)
        self.assertEqual(r["p_c"], 92)
        self.assertEqual(r["p_leg_c"], 90)
        self.assertIn("REPRICED_DOWN", r["labels"])

    def test_towns_ceiling_steam_label_only(self):
        r = self.leg("FX1", "TOWNS")
        self.assertEqual(r["steam_c"], -3)
        self.assertEqual(r["p_leg_c"], r["p_c"])
        self.assertIn("STEAM_AGAINST", r["labels"])
        self.assertNotIn("REPRICED_DOWN", r["labels"])

    def test_mcdavid_null_price(self):
        r = self.leg("FX3", "MCDAVID")
        self.assertIsNone(r["p_leg_c"])
        self.assertIn("NO_PRICE_REMOVE", r["actions"])
        self.assertIsNone(self.shadow["FX3"]["p_ticket_mid"])

    def test_draisaitl_5c_wide(self):
        r = self.leg("FX3", "DRAISAITL")
        self.assertIn("R7_REMOVE_WIDE", r["actions"])

    def test_cook_price_rose(self):
        r = self.leg("FX2", "COOK")
        self.assertEqual(r["first_wave_c"], 88)
        self.assertEqual(r["p_c"], 91)
        self.assertIn("PRICE_ROSE", r["labels"])

    def test_fx5_duplicate_of_fx1_r5(self):
        t = self.shadow["FX5"]
        self.assertEqual(t["jaccard_max"], 1)
        self.assertIn("R5_REBUILD_OVERLAP", t["ticket_actions"])
        self.assertEqual(self.shadow["FX1"]["jaccard_max"], 0)  # earlier tickets only

    def test_fx4_alone_on_slate(self):
        t = self.shadow["FX4"]
        self.assertEqual(t["wave_rank"], 0)
        self.assertEqual(t["jaccard_max"], 0)
        self.assertEqual(t["r_hat_f1"], 1)
        self.assertEqual(t["r_hat_f2"], 1)
        self.assertEqual(t["verdict"], "OK")

    def test_single_ticket_no_leg_on_small_slate_not_s1(self):
        r = self.leg("FX2", "KXNHLTOTAL")
        self.assertEqual(r["share"], 0.25)
        self.assertNotIn("S1_SWAP_SHADOW", r["labels"])
        r2 = self.leg("FX3", "DRAISAITL")
        self.assertNotIn("S1_SWAP_SHADOW", r2["labels"])

    def test_s1_on_shared_ceiling_with_swap(self):
        r = self.leg("FX1", "TOWNS")
        self.assertIn("S1_SWAP_SHADOW", r["labels"])
        self.assertEqual(r["s1_swap"], "KXNHLTOTAL-26DEC30WSHEDM-9")
        self.assertEqual(r["s1_ncand"], 2)

    def test_labels_never_change_verdict(self):
        t = self.shadow["FX2"]
        self.assertIn("EXPECT_SHORT_FILL", t["ticket_labels"])
        self.assertIn("F2P_OVER_TARGET", t["ticket_labels"])
        self.assertEqual(t["verdict"], "OK")


class Helpers(unittest.TestCase):
    def test_jround_half_away(self):
        self.assertEqual(g.jround(2.5), 3)
        self.assertEqual(g.jround(-2.5), -3)
        self.assertEqual(g.jround(-3.0000000000000027), -3)

    def test_cents_epsilon(self):
        self.assertEqual(g.cents(0.96), 96)
        self.assertEqual(g.cents(0.955), 95)
        self.assertEqual(g.cents(0.29), 29)

    def test_fill_model_values(self):
        self.assertAlmostEqual(g.r_hat_f2(250, 4), 0.332, places=3)
        self.assertAlmostEqual(g.r_hat_f1(500), 0.376, places=3)
        self.assertEqual(g.r_hat_f2(1.06, 1), 1.0)


if __name__ == "__main__":
    unittest.main()
