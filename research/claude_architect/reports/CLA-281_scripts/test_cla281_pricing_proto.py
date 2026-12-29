"""Unit tests for cla281_pricing_proto.py.

Golden values were produced by the inline jq programs in README.md (the same
arithmetic) and by rows of out/stage_a_panel.jsonl and
out/shadow_price_legs_2026-12-27.jsonl. Not executed in the research runner.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla281_pricing_proto as P  # noqa: E402


class Devig(unittest.TestCase):
    def test_power_and_proportional_match_panel_rows(self):
        # (ask, bid) -> (p_prop, p_power) as stored in the panel / jq golden pass
        cases = [((0.91, 0.90), (0.9010, 0.9072)),
                 ((0.94, 0.91), (0.9126, 0.9329)),
                 ((0.92, 0.89), (0.8932, 0.9122))]
        for (a, b), (pp, pw) in cases:
            self.assertAlmostEqual(P.devig_proportional(a, b), pp, places=4)
            self.assertAlmostEqual(P.devig_power(a, b), pw, places=4)

    def test_mid_sits_between_proportional_and_power(self):
        a, b = 0.94, 0.91
        self.assertLess(P.devig_proportional(a, b), P.tight_mid(a, b))
        self.assertLess(P.tight_mid(a, b), P.devig_power(a, b))

    def test_tight_rule(self):
        self.assertAlmostEqual(P.tight_mid(0.95, 0.90), 0.925)
        self.assertIsNone(P.tight_mid(0.96, 0.90))
        self.assertIsNone(P.tight_mid(0.95, None))


class LegPricing(unittest.TestCase):
    def test_yes_floor_needs_prot_twin(self):
        r = P.price_leg({"ticker": "KXNBA3PT-26DEC03CLECHI-CHIBHIELD8-1", "sport": "nba",
                         "side": "yes", "leg_class": "floor_yes", "ask": 0.91, "bid": 0.90,
                         "cal_p": 0.9102, "slate": "2026-12-03"})
        self.assertEqual(r["p_leg"], 0.905)
        self.assertEqual(r["tier"], "T90")
        self.assertEqual(r["worst_ask"], 0.93)
        self.assertAlmostEqual(r["ln_ask_over_mid"], 0.0055, places=4)
        self.assertAlmostEqual(r["model_gap_pp"], 0.52, places=2)
        self.assertIn("PLACE_PROT_TWIN", r["flags"])
        self.assertTrue(r["prot_required"])
        self.assertEqual(r["action"], "shadow_only")

    def test_prot_ticker_clears_flag(self):
        r = P.price_leg({"ticker": "KXNBAPTSPROT-26DEC27X-Y-20", "sport": "nba", "side": "yes",
                         "leg_class": "floor_yes", "ask": 0.97, "bid": 0.95})
        self.assertNotIn("PLACE_PROT_TWIN", r["flags"])
        self.assertEqual(r["tier"], "T96")

    def test_no_ceiling_from_dec27_shadow(self):
        r = P.price_leg({"ticker": "KXNBAPTS-26DEC27MINGSW-MINADOSUNMU13-30", "sport": "nba",
                         "side": "no", "leg_class": "ceiling_no", "ask": 0.94, "bid": 0.91,
                         "cal_p": 0.9387, "model_p": 0.9296, "slate": "2026-12-27"})
        self.assertEqual(r["p_leg"], 0.925)
        self.assertEqual(r["worst_ask"], 0.95)
        self.assertAlmostEqual(r["model_gap_pp"], 1.37, places=2)
        self.assertEqual(r["flags"], [])

    def test_wide_quote_is_not_a_probability(self):
        r = P.price_leg({"ticker": "T", "sport": "nhl", "side": "no", "leg_class": "ceiling_no",
                         "ask": 0.95, "bid": 0.80})
        self.assertIsNone(r["p_leg"])
        self.assertEqual(r["tier"], "WIDE")
        self.assertIn("WIDE_QUOTE", r["flags"])

    def test_model_gap_flag(self):
        r = P.price_leg({"ticker": "T", "sport": "nhl", "side": "no", "leg_class": "ceiling_no",
                         "ask": 0.90, "bid": 0.88, "cal_p": 0.93})
        self.assertIn("MODEL_ABOVE_MID_3PP", r["flags"])

    def test_ncaab_not_kalshi_ok(self):
        r = P.price_leg({"ticker": "T", "sport": "ncaab", "side": "no", "ask": 0.95, "bid": 0.94})
        self.assertFalse(r["kalshi_ok"])

    def test_non_core_sport(self):
        r = P.price_leg({"ticker": "T", "sport": "soccer", "side": "no", "ask": 0.95, "bid": 0.94})
        self.assertIn("SPORT_NOT_CORE", r["flags"])


class Tail(unittest.TestCase):
    def setUp(self):
        self.t = P.LineTable([-3, -1, 0, 0, 2, 5])

    def test_table_ties_half(self):
        self.assertAlmostEqual(self.t.p_le(0), 0.5)
        self.assertAlmostEqual(self.t.p_ge(0), 0.5)
        self.assertAlmostEqual(self.t.p_le(1), 4 / 6)
        self.assertAlmostEqual(self.t.p_ge(2.5), 1 / 6)

    def test_thin_table_uses_lower_and_is_not_90_eligible(self):
        r = P.tail_leg("nhl", "T_CEIL", 6.0, 9.5, P.LineTable([-2, -1, 0, 1, 2, 4]), 2.4,
                       "2026-12-27", "g1")
        self.assertIn("THIN_TABLE", r["flags"])
        self.assertFalse(r["eligible_90"])
        self.assertEqual(r["p_tail"], min(r["p_table"], r["p_normal"]))

    def test_normal_above_table_flag(self):
        res = [x * 0.5 for x in range(-12, 13)] * 20 + [8.0] * 60  # fat right tail
        r = P.tail_leg("mlb", "T_CEIL", 8.5, 14.5, P.LineTable(res), 4.3, "2027-04-01", "g")
        self.assertGreaterEqual(r["table_n"], 300)
        self.assertIn("NORMAL_ABOVE_TABLE_2PP", r["flags"])
        self.assertEqual(r["p_tail"], r["p_table"])


class Ticket(unittest.TestCase):
    def legs(self, sport="nba", prot=True):
        out = []
        for i, (a, b) in enumerate([(0.93, 0.92), (0.95, 0.93), (0.92, 0.90)]):
            r = P.price_leg({"ticker": f"KXNBAPTS-X-{i}", "sport": sport, "side": "no",
                             "leg_class": "ceiling_no", "ask": a, "bid": b})
            out.append(r)
        return out

    def test_spread_retention_and_cost(self):
        t = P.ticket_audit(self.legs(), 10.0, protected_picks=True)
        self.assertAlmostEqual(t["prod_ask"], 0.81282, places=6)
        self.assertAlmostEqual(t["prod_mid"], 0.791245, places=6)
        self.assertAlmostEqual(t["spread_retention"], 0.97346, places=4)
        self.assertAlmostEqual(t["spread_retention_16"], 0.86634, places=4)
        self.assertAlmostEqual(t["spread_cost_usd"], 0.3355, places=3)
        self.assertAlmostEqual(t["exp_miss"], 0.225, places=3)
        self.assertEqual(t["verdict"], "PASS")

    def test_protected_picks_required(self):
        self.assertEqual(P.ticket_audit(self.legs(), 10.0, protected_picks=None)["verdict"], "BLOCK")
        self.assertEqual(P.ticket_audit(self.legs(), 10.0, protected_picks=False)["verdict"], "BLOCK")

    def test_yes_prop_without_prot_blocks(self):
        leg = P.price_leg({"ticker": "KXNBAPTS-X-9", "sport": "nba", "side": "yes",
                           "leg_class": "floor_yes", "ask": 0.93, "bid": 0.92})
        t = P.ticket_audit(self.legs() + [leg], 10.0, protected_picks=True)
        self.assertIn("YES_PROP_NOT_PROT", t["flags"])
        self.assertEqual(t["verdict"], "BLOCK")

    def test_ncaab_blocks_on_kalshi(self):
        t = P.ticket_audit(self.legs(sport="ncaab"), 10.0, protected_picks=True)
        self.assertIn("NCAAB_ON_KALSHI_TICKET", t["flags"])


class Rules(unittest.TestCase):
    def test_capped_safer_rung_switches_player(self):
        rungs = [{"ticker": "P-30", "p_leg": 0.95}, {"ticker": "P-25", "p_leg": 0.90}]
        self.assertIsNone(P.pick_ceiling_rung(rungs, {"P-30": 3}, cap=3))
        self.assertEqual(P.pick_ceiling_rung(rungs, {"P-30": 2}, cap=3)["ticker"], "P-30")

    def test_dabble_exactly_16(self):
        legs = [{"sport": "nba", "p": 0.9}] * 16
        s = P.dabble_slip(legs)
        self.assertEqual(s["verdict"], "PASS")
        self.assertAlmostEqual(s["exp_miss"], 1.6, places=3)
        self.assertEqual(P.dabble_slip(legs[:15])["verdict"], "BLOCK")


if __name__ == "__main__":
    unittest.main()
