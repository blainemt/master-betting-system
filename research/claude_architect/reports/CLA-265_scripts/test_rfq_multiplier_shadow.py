#!/usr/bin/env python3
"""Unit tests for rfq_multiplier_shadow.py (CLA-265).

NEVER EXECUTED in the worker session. Expected values are the jq goldens in
tests/ (26 of 26 assertions passed there) and hand arithmetic.

    python3 -I -m unittest test_rfq_multiplier_shadow -v
"""
import json
import math
import os
import unittest

import rfq_multiplier_shadow as m

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")


def rows(name):
    with open(os.path.join(T, name)) as fh:
        return [json.loads(x) for x in fh if x.strip()]


BASE = {"logged_at": "2027-01-05T09:00:00-08:00", "tip": "2027-01-05T16:00:00-08:00",
        "teams": "X@Y", "g": "g1", "player": None, "market": "m", "thr": 1}


def leg(**kw):
    return m.leg_shadow(dict(BASE, **kw))


class LegTests(unittest.TestCase):
    def test_prot_with_twin_mid(self):
        r = leg(sport="nba", tk="KXNBAPTSPROT-27JAN05AAABBB-AAAJDOE1-10", side="yes",
                ask=0.94, bid=0.92, cal_p=0.95, twin_mid=0.90)
        self.assertEqual(r["p_hit"], 0.9)
        self.assertEqual(r["p_hit_src"], "mid+prot_twin_mid")
        self.assertEqual(r["flags"], [])
        self.assertEqual(r["kalshi_action"], "OK")

    def test_prot_without_twin_gets_class_haircut(self):
        r = leg(sport="nba", tk="KXNBAREBPROT-27JAN05CCCDDD-CCCRROE2-4", side="yes",
                ask=0.95, bid=0.93, cal_p=0.96)
        self.assertEqual(r["p_hit"], 0.91)
        self.assertEqual(r["flags"], ["PROT_NO_TWIN_MID"])

    def test_game_leg_mid_kappa_and_eff(self):
        r = leg(sport="nhl", tk="KXNHLTOTAL-27JAN05EEEFFF-10", side="no", ask=0.93, bid=0.91, cal_p=None)
        self.assertEqual(r["p_hit"], 0.92)
        self.assertAlmostEqual(r["kappa_mid"], 0.8703, places=4)
        self.assertAlmostEqual(r["eff"]["r1"], 0.8703, places=4)
        self.assertAlmostEqual(r["eff"]["r3"], 0.497, places=4)
        self.assertEqual(r["unit"], "KXNHLTOTAL-27JAN05EEEFFF")
        self.assertEqual(r["breakeven_p"]["r1"], 0.93)

    def test_model_below_mid_keeps_mid_as_probability(self):
        r = leg(sport="nba", tk="KXNBAPTS-27JAN05GGGHHH-GGGASMITH3-25", side="no",
                ask=0.92, bid=0.90, cal_p=0.87)
        self.assertEqual(r["p_hit"], 0.91)
        self.assertEqual(r["p_gate"], 0.87)
        self.assertEqual(r["flags"], ["MODEL_BELOW_MID"])
        self.assertEqual(r["unit"], "GGGASMITH3")
        self.assertEqual(r["ladder"], "KXNBAPTS-27JAN05GGGHHH-GGGASMITH3")

    def test_standard_yes_prop_must_swap_to_prot(self):
        r = leg(sport="nba", tk="KXNBAAST-27JAN05GGGHHH-GGGBLEE4-6", side="yes", ask=0.91, bid=0.89, cal_p=0.92)
        self.assertEqual(r["kalshi_action"], "SWAP_TO_PROT")
        self.assertEqual(r["flags"], ["YES_PROP_NEEDS_PROT"])

    def test_near_certain_leg(self):
        r = leg(sport="nfl", tk="KXNFLSPREAD-27JAN05IIIJJJ-III15", side="no", ask=0.99, bid=0.97, cal_p=None)
        self.assertEqual(r["flags"], ["NEAR_CERTAIN_ASK", "LOW_KAPPA"])
        self.assertEqual(r["label"], "L1_INEFF")
        self.assertEqual(r["kalshi_action"], "REQUOTE_CHECK")

    def test_empty_book(self):
        r = leg(sport="nhl", tk="KXNHLGOAL-27JAN05EEEFFF-EEEKPUCK9-2", side="no", ask=0.97, bid=0.20, cal_p=0.96)
        self.assertEqual(r["flags"], ["EMPTY_BOOK", "WIDE_QUOTE", "LOW_KAPPA", "P_BELOW_90"])
        self.assertEqual(r["p_hit"], 0.585)
        self.assertEqual(r["p_hit_src"], "mid_wide")
        self.assertEqual(r["kalshi_action"], "EXCLUDE")

    def test_ncaab_excluded_from_kalshi_but_usable_for_dabble(self):
        r = leg(sport="cbb", tk="KXNCAAMBTOTAL-27JAN05KKKLLL-160", side="no", ask=0.93, bid=0.91, cal_p=None)
        self.assertEqual(r["sport"], "ncaab")
        self.assertEqual(r["kalshi_action"], "EXCLUDE")
        self.assertEqual(r["dabble_action"], "USE_P_HIT_ONLY")

    def test_out_of_scope_sport(self):
        r = leg(sport="soccer", tk="KXEPLTOTAL-27JAN05QQQRRR-6", side="no", ask=0.97, bid=0.96, cal_p=None)
        self.assertEqual(r["flags"], ["OUT_OF_SCOPE_SPORT"])
        self.assertEqual((r["kalshi_action"], r["dabble_action"]), ("EXCLUDE", "EXCLUDE"))

    def test_in_play(self):
        r = leg(sport="nba", tk="KXNBATOTAL-27JAN05SSSTTT-250", side="no", ask=0.95, bid=0.94, cal_p=None,
                logged_at="2027-01-05T16:05:00-08:00")
        self.assertEqual(r["flags"], ["IN_PLAY"])
        self.assertEqual((r["kalshi_action"], r["dabble_action"]), ("EXCLUDE", "EXCLUDE"))

    def test_wide_quote(self):
        r = leg(sport="mlb", tk="KXMLBTOTAL-27JAN05MMMNNN-12", side="no", ask=0.92, bid=0.86, cal_p=None)
        self.assertEqual(r["width"], 0.06)
        self.assertEqual(r["label"], "L1_INEFF")

    def test_breakeven_region_three(self):
        r = leg(sport="cfb", tk="KXNCAAFTOTAL-27JAN05OOOPPP-64", side="no", ask=0.96, bid=0.95, cal_p=None)
        self.assertEqual(r["sport"], "ncaaf")
        self.assertAlmostEqual(r["breakeven_p"]["r3"], 0.977, places=4)

    def test_parity_with_jq_goldens(self):
        got = [m.leg_shadow(r) for r in rows("fixture_legs.jsonl")]
        want = rows("out_stage_c.jsonl")
        self.assertEqual(len(got), 13)
        for g, w in zip(got, want):
            self.assertEqual(len(g), 36)
            self.assertTrue(m._same(g, w), w["ticker"])


class TicketTests(unittest.TestCase):
    def setUp(self):
        self.t = {t["ticket_id"]: m.ticket_shadow(t) for t in rows("fixture_tickets.jsonl")}

    def test_short_ticket_dollars(self):
        t = self.t["FX_SHORT"]
        self.assertAlmostEqual(t["posted_product"], 0.79727, places=6)   # 0.94*0.95*0.93*0.96
        self.assertEqual(t["region"], "r1")
        self.assertEqual(t["cost_per_contract"], 0.8102)
        self.assertEqual(t["contracts"], 6.17)
        self.assertEqual(t["payout_usd"], 6.17)
        self.assertEqual(t["allin_mult"], 1.23)
        self.assertAlmostEqual(t["p_survive"], 0.719573, places=6)       # 0.90*0.91*0.92*0.955
        self.assertAlmostEqual(t["exp_misses"], 0.315, places=4)
        self.assertEqual(t["audit_verdict"], "PASS")

    def test_long_ticket_stops_adding(self):
        t = self.t["FX_LONG"]
        self.assertEqual((t["n_legs"], t["region"]), (90, "r3"))
        self.assertAlmostEqual(t["posted_mult"], 686.33, places=2)
        self.assertAlmostEqual(t["pred_price"], 0.003165, places=6)
        self.assertEqual(t["cost_per_contract"], 0.0034)
        self.assertEqual(t["contracts"], 1470.58)
        self.assertEqual(t["allin_mult"], 294.12)
        self.assertAlmostEqual(t["p_survive"], 0.000551, places=6)
        self.assertAlmostEqual(t["exp_misses"], 7.2, places=4)
        self.assertAlmostEqual(t["legs"][0]["breakeven_p"], 0.9594, places=4)
        self.assertEqual(t["legs"][0]["shortfall_pp"], 3.9)
        self.assertEqual(t["flags"], ["STOP_ADDING_LEGS"])
        self.assertEqual(t["audit_verdict"], "REVIEW")

    def test_bad_ticket_fails_audit(self):
        t = self.t["FX_BAD"]
        self.assertEqual(t["flags"], ["SAME_UNIT_PAIR", "HAS_EXCLUDED_LEG", "NEEDS_PROT_SWAP",
                                      "HAS_NEAR_CERTAIN_LEG", "HAS_L1_LEG"])
        self.assertEqual(t["same_units"], ["GGGASMITH3"])
        self.assertEqual((t["n_units"], t["n_games"]), (4, 3))
        self.assertAlmostEqual(t["p_survive"], 0.453099, places=6)
        self.assertEqual(t["weakest_leg"]["p_hit"], 0.585)
        self.assertEqual(t["audit_verdict"], "FAIL")

    def test_parity_with_jq_goldens(self):
        for w in rows("out_stage_d.jsonl"):
            g = self.t[w["ticket_id"]]
            self.assertEqual(len(g), 29)
            self.assertTrue(m._same(g, w), w["ticket_id"])


class CurveTests(unittest.TestCase):
    def test_region_knots(self):
        self.assertEqual([m.region(x) for x in (19.9, 20, 299.9, 300, 2999, 3000)],
                         ["r1", "r2", "r2", "r3", "r3", "r4"])

    def test_cost_rounds_up(self):
        self.assertEqual(m.contract_cost(0.798867), 0.8102)
        self.assertEqual(m.contract_cost(0.003165), 0.0034)

    def test_leg_budget_matches_report_table(self):
        b = m.leg_budget(100, 0.92, 0.91)
        self.assertEqual((b["region"], b["posted_needed"], b["legs"]), ("r2", 136, 59))
        b = m.leg_budget(250, 0.95, 0.94)
        self.assertEqual((b["region"], b["posted_needed"], b["legs"]), ("r3", 455, 120))
        b = m.leg_budget(10, 0.97, 0.96)
        self.assertEqual((b["region"], b["posted_needed"], b["legs"]), ("r1", 10, 76))

    def test_day_anchor_shrinks_toward_zero(self):
        self.assertAlmostEqual(m.day_anchor([-0.3, -0.2]), -0.5 / 3)
        self.assertEqual(m.day_anchor([]), 0)

    def test_fit_line_needs_eight_rows(self):
        self.assertIsNone(m.fit_line([{"u": 1.0, "q": 1.0}] * 7))
        f = m.fit_line([{"u": float(i), "q": 0.5 + 0.9 * i} for i in range(8)])
        self.assertAlmostEqual(f["b"], 0.9)
        self.assertAlmostEqual(f["a"], 0.5)


class ReplayTests(unittest.TestCase):
    def rfq(self, name, ts, legs, quotes):
        return {"name": name, "ts_pt": "2026-12-26T" + ts, "quotes":
                [{"creator_id": c + "-pad", "no_bid_dollars": str(nb)} for c, nb in quotes],
                "legs": [{"ticker": "KXNBAPTS-26DEC26" + g + "-P" + str(i) + "-10",
                          "event_ticker": "KXNBAPTS-26DEC26" + g, "side": "yes",
                          "yes_ask": a, "no_ask": 1 - a, "yes_bid": a - 0.01, "no_bid": 0.0}
                         for i, (g, a) in enumerate(legs)]}

    def test_same_second_ratio_and_controls(self):
        base = [("AAABBB", 0.94), ("CCCDDD", 0.95), ("EEEFFF", 0.90), ("GGGHHH", 0.95)]
        obs = m.rfq_observations([
            self.rfq("BASE", "17:06:10", base, [("3bfc7aa4", 0.2350), ("1a8d2a90", 0.0010)]),
            self.rfq("BASE+indep", "17:06:29", base + [("IIIJJJ", 0.94)], [("3bfc7aa4", 0.2810)]),
            self.rfq("BASE+same", "17:06:48", base + [("AAABBB", 0.93)], [("<redacted>", 0.2000)]),
        ])
        b, v, s = obs
        self.assertTrue(b["is_base"])
        self.assertEqual(b["n_real_quotes"], 1)                       # placeholder dropped
        self.assertAlmostEqual(b["ln_rho_best"], math.log(0.765 / (0.94 * 0.95 * 0.90 * 0.95)))
        self.assertEqual(v["ref_maker_asof"], "3bfc7aa4")
        self.assertTrue(v["ref_present"])
        self.assertFalse(v["same_game"])
        self.assertAlmostEqual(v["d_ref"], v["ln_rho_ref"] - b["ln_rho_best"])
        self.assertTrue(s["same_game"])
        self.assertFalse(s["ref_present"])
        self.assertIsNone(s["d_ref"])


if __name__ == "__main__":
    unittest.main()
