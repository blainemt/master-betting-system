#!/usr/bin/env python3
"""Unit tests for cla277_verdict.py.

STATUS: written with the port, NOT executed in the runner that produced it
(python3 was refused there). The goldens under tests/ and the shadow files in
this folder were produced by the jq reference programs, so a failure here means
the port differs from the jq, not that the jq is wrong.

Run from this folder:  python3 -m unittest test_cla277_verdict -v
"""
import json
import math
import os
import unittest

import cla277_verdict as V

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = os.path.join(HERE, "tests")


def load_jsonl(path):
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def load_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


class JsonCloseMixin:
    """Field-by-field equality: same keys in the same order, floats within 1e-9."""

    def assertJsonClose(self, got, want, path="$"):
        if isinstance(want, bool) or isinstance(got, bool):
            self.assertIs(type(got), bool, path)
            self.assertIs(type(want), bool, path)
            self.assertEqual(got, want, path)
            return
        if isinstance(want, (int, float)) and isinstance(got, (int, float)):
            self.assertTrue(math.isclose(got, want, rel_tol=0.0, abs_tol=1e-9),
                            "%s: got %r want %r" % (path, got, want))
            return
        if isinstance(want, dict):
            self.assertIsInstance(got, dict, path)
            self.assertEqual(list(got.keys()), list(want.keys()), path + " (key order)")
            for k in want:
                self.assertJsonClose(got[k], want[k], path + "." + k)
            return
        if isinstance(want, list):
            self.assertIsInstance(got, list, path)
            self.assertEqual(len(got), len(want), path + " (length)")
            for i, (g, w) in enumerate(zip(got, want)):
                self.assertJsonClose(g, w, "%s[%d]" % (path, i))
            return
        self.assertEqual(got, want, path)


def leg(**kw):
    base = {"leg": "X:no", "ticker": "X", "sport": "nba", "market": "player_points",
            "side": "no", "game_id": "G", "slate": "2027-01-05", "venue": "kalshi",
            "prot": False, "lead_min": 45, "ask": 0.94, "bid": 0.92, "cal_p": 0.93,
            "quote_age_min": 5, "sel_ask": None, "sel_bid": None, "sel_lead_min": None}
    base.update(kw)
    return base


def ticket(n=8, venue="kalshi", pp=True, ask=0.95, p=0.94, **kw):
    legs = [{"leg": "L%d" % i, "sport": "nba", "game": "G%d" % i, "cls": "NO_CEIL",
             "ask": ask, "p_leg": p, "lead_min": 120, "y": None} for i in range(n)]
    base = {"ticket_id": "T", "venue": venue, "slate": "2027-01-05", "stake_usd": 5,
            "contracts": None, "posted_multiple": None, "protected_picks": pp,
            "n_games": n, "legs": legs}
    base.update(kw)
    return base


# --------------------------------------------------------------------------
# Golden parity with the jq reference
# --------------------------------------------------------------------------
class GoldenParity(JsonCloseMixin, unittest.TestCase):

    def test_leg_fixtures_match_jq_golden(self):
        fx = load_jsonl(os.path.join(TESTS, "leg_fixtures.jsonl"))
        gd = load_jsonl(os.path.join(TESTS, "leg_golden.jsonl"))
        self.assertEqual(len(fx), 24)
        self.assertEqual(len(fx), len(gd))
        for f, g in zip(fx, gd):
            self.assertJsonClose(V.leg_verdict(f), g, "leg[%s]" % f["case"])

    def test_ticket_fixtures_match_jq_golden(self):
        fx = load_jsonl(os.path.join(TESTS, "ticket_fixtures.jsonl"))
        gd = load_jsonl(os.path.join(TESTS, "ticket_golden.jsonl"))
        self.assertEqual(len(fx), 20)
        self.assertEqual(len(fx), len(gd))
        for f, g in zip(fx, gd):
            self.assertJsonClose(V.ticket_verdict(f), g, "ticket[%s]" % f["case"])

    def test_decide_fixtures_match_jq_golden(self):
        fx = load_jsonl(os.path.join(TESTS, "decide_fixtures.jsonl"))
        gd = load_json(os.path.join(TESTS, "decide_golden.json"))
        self.assertEqual(len(fx), 8)
        self.assertJsonClose(V.experiment_rollup(fx), gd, "decide")

    def _pair(self, inp, out):
        a, b = os.path.join(HERE, inp), os.path.join(HERE, out)
        if not (os.path.exists(a) and os.path.exists(b)):
            self.skipTest("shadow file not present: %s / %s" % (inp, out))
        return a, b

    def test_today_leg_feed_matches_jq(self):
        a, b = self._pair("decisions_2026-12-27.jsonl", "shadow_verdict_legs_2026-12-27.jsonl")
        fx, gd = load_jsonl(a), load_jsonl(b)
        self.assertEqual(len(fx), 1310)
        self.assertEqual(len(gd), 1310)
        for i, (f, g) in enumerate(zip(fx, gd)):
            self.assertJsonClose(V.leg_verdict(f), g, "feed[%d]" % i)

    def test_today_example_tickets_match_jq(self):
        a, b = self._pair("ticket_inputs_2026-12-27.jsonl", "shadow_verdict_tickets_2026-12-27.jsonl")
        fx, gd = load_jsonl(a), load_jsonl(b)
        self.assertEqual(len(fx), 4)
        for f, g in zip(fx, gd):
            self.assertJsonClose(V.ticket_verdict(f), g, "ticket[%s]" % f["ticket_id"])

    def test_replay_tickets_match_jq(self):
        a, b = self._pair("ticket_inputs_replay.jsonl", "shadow_verdict_tickets_replay.jsonl")
        fx, gd = load_jsonl(a), load_jsonl(b)
        self.assertEqual(len(fx), 339)
        for f, g in zip(fx, gd):
            self.assertJsonClose(V.ticket_verdict(f), g, "replay[%s]" % f["ticket_id"])

    def test_real_experiment_rollup_matches_jq(self):
        paths = [os.path.join(HERE, "exp_tests_%d.jsonl" % i) for i in (1, 2, 3)]
        want = os.path.join(HERE, "shadow_verdict_discovery.json")
        if not all(os.path.exists(p) for p in paths + [want]):
            self.skipTest("experiment files not present")
        tests = [r for p in paths for r in load_jsonl(p)]
        self.assertEqual(len(tests), 10)
        got = V.experiment_rollup(tests)
        self.assertJsonClose(got, load_json(want), "discovery")
        self.assertEqual(got["discovery_verdict"], "NO_NEW_EDGE")
        self.assertEqual([e["decision"] for e in got["experiments"]], ["REJECT"] * 3)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
class Helpers(unittest.TestCase):

    def test_jq_round_is_half_away_from_zero(self):
        self.assertEqual(V.jq_round(0.5), 1.0)
        self.assertEqual(V.jq_round(1.5), 2.0)
        self.assertEqual(V.jq_round(2.5), 3.0)       # Python round() gives 2
        self.assertEqual(V.jq_round(-0.5), -1.0)
        self.assertEqual(V.jq_round(-2.5), -3.0)
        self.assertEqual(V.jq_round(0.49999999999999994), 0.0)
        self.assertEqual(V.jq_round(9199.999999999998), 9200.0)

    def test_rk(self):
        self.assertIsNone(V.rk(None, 4))
        self.assertEqual(V.rk(0.97 - 0.06, 4), 0.91)
        self.assertEqual(V.rk(0.123456, 2), 0.12)
        self.assertEqual(V.rk(-0.039999999999999925, 4), -0.04)

    def test_alt_matches_jq_alternative_operator(self):
        self.assertEqual(V.alt(None, 1), 1)
        self.assertEqual(V.alt(False, 1), 1)      # jq: false // 1 == 1
        self.assertEqual(V.alt(0, 1), 0)          # jq: 0 // 1 == 0
        self.assertEqual(V.alt("", "x"), "")      # jq: "" // "x" == ""
        self.assertIs(V.alt(True, False), True)

    def test_add_is_null_on_empty(self):
        self.assertIsNone(V._add([]))
        self.assertEqual(V._add([1, 2, 3]), 6)

    def test_sport_normalisation(self):
        self.assertEqual(V.norm_sport("cbb"), "ncaab")
        self.assertEqual(V.norm_sport("cfb"), "ncaaf")
        self.assertEqual(V.norm_sport("nba"), "nba")
        for s in ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"):
            self.assertTrue(V.is_core(s))
        for s in ("soccer", "tennis", "ufc", "cwbb", None):
            self.assertFalse(V.is_core(s))


# --------------------------------------------------------------------------
# Leg verdict
# --------------------------------------------------------------------------
class LegVerdict(unittest.TestCase):

    def test_hz_bucket_edges(self):
        want = {-1: "live", 0: "u60", 59: "u60", 60: "h1_3", 179: "h1_3", 180: "h3_6",
                359: "h3_6", 360: "h6_12", 719: "h6_12", 720: "h12_24", 1439: "h12_24",
                1440: "h24p"}
        for lead, bucket in want.items():
            self.assertEqual(V.hz_bucket(lead), bucket, lead)
        self.assertEqual(V.hz_bucket(None), "live")

    def test_schema_and_key_count(self):
        r = V.leg_verdict(leg())
        self.assertEqual(r["schema"], "cla277.verdict.leg.v1")
        self.assertEqual(len(r), 35)
        self.assertIs(r["shadow_only"], True)
        self.assertEqual(r["hz_adjust"], 0)

    def test_allow_no_ceiling_uses_mid(self):
        r = V.leg_verdict(leg())
        self.assertEqual(r["cls"], "NO_CEIL")
        self.assertEqual(r["kalshi_action"], "ALLOW")
        self.assertEqual(r["dabble_action"], "USE_P_LEG")
        self.assertAlmostEqual(r["p_leg"], 0.93, places=9)
        self.assertEqual(r["p_leg_src"], "mid")
        self.assertTrue(r["counts_as_90"])
        self.assertEqual(r["flags"], [])

    def test_width_boundary_5c_is_tight_6c_is_not(self):
        r5 = V.leg_verdict(leg(ask=0.90, bid=0.85))
        self.assertTrue(r5["tight"])
        self.assertEqual(r5["kalshi_action"], "ALLOW")
        self.assertAlmostEqual(r5["p_leg"], 0.875, places=9)
        r6 = V.leg_verdict(leg(ask=0.90, bid=0.84))
        self.assertFalse(r6["tight"])
        self.assertIsNone(r6["p_leg"])
        self.assertEqual(r6["kalshi_action"], "NO_PROB")
        self.assertEqual(r6["dabble_action"], "NO_PROB")

    def test_unprotected_yes_prop_swaps_to_prot_at_any_price(self):
        for ask, bid in ((0.93, 0.91), (0.85, 0.83)):
            r = V.leg_verdict(leg(side="yes", ask=ask, bid=bid))
            self.assertEqual(r["cls"], "YES_PROP_UNPROT")
            self.assertEqual(r["kalshi_action"], "SWAP_TO_PROT")
            self.assertEqual(r["dabble_action"], "USE_P_LEG")

    def test_protected_yes_ask_only(self):
        hi = V.leg_verdict(leg(side="yes", prot=True, ask=0.97, bid=None))
        self.assertEqual(hi["cls"], "PROT_YES")
        self.assertEqual(hi["p_leg_src"], "prot_ask_minus_6c")
        self.assertAlmostEqual(hi["p_leg"], 0.91, places=9)
        self.assertTrue(hi["counts_as_90"])
        self.assertEqual(hi["kalshi_action"], "ALLOW")
        lo = V.leg_verdict(leg(side="yes", prot=True, ask=0.93, bid=None))
        self.assertAlmostEqual(lo["p_leg"], 0.87, places=9)
        self.assertFalse(lo["counts_as_90"])
        self.assertEqual(lo["kalshi_action"], "PROT_BELOW_96")

    def test_null_bid_on_unprotected_leg_has_no_probability(self):
        r = V.leg_verdict(leg(bid=None))
        self.assertIsNone(r["mid"])
        self.assertIsNone(r["p_leg"])
        self.assertEqual(r["kalshi_action"], "NO_PROB")

    def test_live_and_null_lead_fail_closed(self):
        self.assertEqual(V.leg_verdict(leg(lead_min=-5))["kalshi_action"], "BLOCK_LIVE")
        r = V.leg_verdict(leg(lead_min=None))
        self.assertEqual(r["kalshi_action"], "BLOCK_LIVE")
        self.assertEqual(r["dabble_action"], "BLOCK_LIVE")
        self.assertEqual(r["hz_bucket"], "live")
        self.assertEqual(r["flags"], [])

    def test_non_core_sport_blocks_both_venues(self):
        r = V.leg_verdict(leg(sport="soccer", market="moneyline", side="yes"))
        self.assertEqual(r["kalshi_action"], "BLOCK_SPORT")
        self.assertEqual(r["dabble_action"], "BLOCK_SPORT")

    def test_class_mapping(self):
        self.assertEqual(V.leg_verdict(leg(sport="cbb", market="total"))["cls"], "TAIL")
        self.assertEqual(V.leg_verdict(leg(sport="cbb", market="total"))["sport"], "ncaab")
        self.assertEqual(V.leg_verdict(leg(sport="cfb", market="moneyline", side="yes"))["cls"], "ML")
        self.assertEqual(V.leg_verdict(leg(sport="nfl", market="spread"))["cls"], "TAIL")

    def test_shadow_flags_never_change_the_action(self):
        r = V.leg_verdict(leg(lead_min=800))
        self.assertEqual(r["flags"], ["HZ_12H_PLUS", "EARLY_60"])
        self.assertEqual(r["kalshi_action"], "ALLOW")
        r = V.leg_verdict(leg(lead_min=10, ask=0.93, bid=0.91, sel_ask=0.91, sel_bid=0.89))
        self.assertEqual(r["flags"], ["ROSE_1C"])
        self.assertAlmostEqual(r["mid_drift"], 0.02, places=9)
        r = V.leg_verdict(leg(lead_min=10, ask=0.92, bid=0.90, sel_ask=0.96, sel_bid=0.94))
        self.assertEqual(r["flags"], ["FELL_3C", "RECHECK_FAIL"])
        self.assertEqual(r["kalshi_action"], "ALLOW")
        r = V.leg_verdict(leg(lead_min=10, ask=0.89, bid=0.88, sel_ask=0.91, sel_bid=0.90))
        self.assertEqual(r["flags"], ["RECHECK_FAIL"])
        self.assertEqual(r["kalshi_action"], "BELOW_90")
        r = V.leg_verdict(leg(lead_min=10, ask=0.92, bid=0.91, cal_p=0.85))
        self.assertEqual(r["flags"], ["MODEL_BELOW_90"])
        self.assertAlmostEqual(r["p_leg"], 0.915, places=9)   # the mid, not min(model, mid)
        r = V.leg_verdict(leg(lead_min=10, quote_age_min=400))
        self.assertEqual(r["flags"], ["QUOTE_AGE_6H"])

    def test_recheck_fail_when_quote_went_wide(self):
        r = V.leg_verdict(leg(lead_min=10, ask=0.95, bid=0.80, sel_ask=0.93, sel_bid=0.91))
        self.assertEqual(r["kalshi_action"], "NO_PROB")
        self.assertIn("RECHECK_FAIL", r["flags"])

    def test_defaults_and_outcome_passthrough(self):
        row = leg()
        del row["venue"]
        del row["prot"]
        r = V.leg_verdict(row)
        self.assertEqual(r["venue"], "kalshi")
        self.assertIs(r["prot"], False)
        self.assertIsNone(r["y"])
        self.assertEqual(V.leg_verdict(leg(y=0))["y"], 0)    # 0 is kept; only null/false drop
        self.assertEqual(V.leg_verdict(leg(y=1))["y"], 1)


# --------------------------------------------------------------------------
# Ticket verdict
# --------------------------------------------------------------------------
class TicketVerdict(unittest.TestCase):

    def test_schema_and_key_count(self):
        r = V.ticket_verdict(ticket())
        self.assertEqual(r["schema"], "cla277.verdict.ticket.v1")
        self.assertEqual(len(r), 42)

    def test_curve_value_at_1000x(self):
        self.assertAlmostEqual(V.curve_markup(math.log(1000)), 0.925, delta=0.001)
        self.assertEqual(V.curve_markup(math.log(10)), 0)
        self.assertEqual(V.curve_markup(math.log(20)), 0)
        self.assertAlmostEqual(V.curve_markup(math.log(300)),
                               0.149 * (math.log(300) - math.log(20)), places=12)

    def test_fee_round_trip(self):
        for price in (0.001, 0.0056, 0.05, 0.3, 0.77, 0.99):
            self.assertAlmostEqual(V.price_from_cost(V.cost_from_price(price)), price, places=10)
        self.assertAlmostEqual(V.cost_from_price(0.5), 0.5175, places=12)

    def test_pass_ticket_dollars(self):
        r = V.ticket_verdict(ticket())
        self.assertEqual(r["verdict"], "PASS")
        self.assertEqual(r["block_reasons"], [])
        self.assertEqual(r["warn_reasons"], [])
        self.assertAlmostEqual(r["posted_multiple"], 1.51, places=9)
        self.assertAlmostEqual(r["payout_usd"], 7.36, places=9)
        self.assertAlmostEqual(r["exp_miss"], 0.48, places=9)
        self.assertAlmostEqual(r["p_win"], 0.94 ** 8, places=12)
        self.assertIsNone(r["won"])
        self.assertIsNone(r["misses"])

    def test_protected_picks_false_blocks_none_warns_true_passes(self):
        self.assertEqual(V.ticket_verdict(ticket(pp=False))["block_reasons"], ["PROTECTED_PICKS_OFF"])
        self.assertEqual(V.ticket_verdict(ticket(pp=False))["verdict"], "BLOCK")
        r = V.ticket_verdict(ticket(pp=None))
        self.assertEqual(r["block_reasons"], [])
        self.assertEqual(r["warn_reasons"], ["PROTECTED_PICKS_NOT_ASSERTED"])
        self.assertEqual(r["verdict"], "WARN")
        self.assertIs(V.ticket_verdict(ticket(pp=False))["protected_picks"], False)
        self.assertEqual(V.ticket_verdict(ticket(pp=True))["verdict"], "PASS")

    def test_dabble_slip_must_have_exactly_16_legs(self):
        for n in (1, 15, 17, 20):
            r = V.ticket_verdict(ticket(n=n, venue="dabble", pp=None))
            self.assertEqual(r["block_reasons"], ["DABBLE_NOT_16_LEGS"], n)
            self.assertEqual(r["verdict"], "BLOCK")
        r = V.ticket_verdict(ticket(n=16, venue="dabble", pp=None, posted_multiple=3))
        self.assertEqual(r["verdict"], "PASS")
        self.assertEqual(r["block_reasons"], [])
        self.assertEqual(r["warn_reasons"], [])        # Protected Picks is a Kalshi check
        self.assertAlmostEqual(r["payout_usd"], 15.0, places=9)
        self.assertIsNone(r["prod_ask"])               # no ask product for a Dabble slip

    def test_yes_prop_rule_is_kalshi_only(self):
        t = ticket()
        t["legs"][0]["cls"] = "YES_PROP_UNPROT"
        self.assertEqual(V.ticket_verdict(t)["block_reasons"], ["YES_PROP_NOT_PROT"])
        t = ticket()
        t["legs"][0]["cls"] = "YES_PROP"
        self.assertEqual(V.ticket_verdict(t)["block_reasons"], ["YES_PROP_NOT_PROT"])
        d = ticket(n=16, venue="dabble", pp=None)
        d["legs"][0]["cls"] = "YES_PROP_UNPROT"
        self.assertEqual(V.ticket_verdict(d)["block_reasons"], [])

    def test_live_leg_and_non_core_sport_block(self):
        t = ticket()
        t["legs"][2]["lead_min"] = -3
        self.assertEqual(V.ticket_verdict(t)["block_reasons"], ["LIVE_LEG"])
        t = ticket()
        t["legs"][1]["sport"] = "soccer"
        self.assertEqual(V.ticket_verdict(t)["block_reasons"], ["NON_CORE_SPORT"])
        t = ticket()
        t["legs"][1]["lead_min"] = None            # unknown lead is not a live leg here
        self.assertEqual(V.ticket_verdict(t)["block_reasons"], [])

    def test_warns(self):
        r = V.ticket_verdict(ticket(n=40, ask=0.86, p=0.85, stake_usd=2))
        self.assertEqual(r["warn_reasons"], ["POSTED_300X_PLUS", "LEGS_31_PLUS", "EXP_MISS_2_PLUS"])
        self.assertEqual(r["verdict"], "WARN")
        r = V.ticket_verdict(ticket(n=30, ask=0.97, p=0.96))
        self.assertEqual(r["warn_reasons"], [])
        r = V.ticket_verdict(ticket(n=12, ask=0.84, p=0.82))
        self.assertEqual(r["warn_reasons"], ["EXP_MISS_2_PLUS"])
        t = ticket()
        t["legs"][0].update({"cls": "PROT_YES", "ask": 0.93, "p_leg": 0.87})
        r = V.ticket_verdict(t)
        self.assertEqual(r["warn_reasons"], ["PROT_YES_UNDER_96C"])
        self.assertEqual(r["n_prot_under_96"], 1)
        t = ticket()
        t["legs"][3]["p_leg"] = None
        r = V.ticket_verdict(t)
        self.assertEqual(r["warn_reasons"], ["UNPRICED_LEG"])
        self.assertIsNone(r["p_win"])
        self.assertIsNone(r["exp_miss"])
        t = ticket()
        t["legs"][0]["ask"] = None
        r = V.ticket_verdict(t)
        self.assertEqual(r["warn_reasons"], ["UNPRICED_LEG"])
        self.assertIsNone(r["posted_multiple"])
        self.assertIsNone(r["payout_usd"])

    def test_paid_ticket_markup_fields(self):
        r = V.ticket_verdict(ticket(n=28, ask=0.82, p=0.81, stake_usd=5.38, contracts=900, n_games=9))
        self.assertAlmostEqual(r["cost_paid"], 0.005978, places=9)
        self.assertAlmostEqual(r["ln_markup"], 0.3696, places=9)
        self.assertAlmostEqual(r["curve_markup"], 0.3816, places=9)
        self.assertAlmostEqual(r["resid"], -0.0119, places=9)
        self.assertAlmostEqual(r["payout_usd"], 900.0, places=9)
        self.assertAlmostEqual(r["legs_per_game"], 3.11, places=9)

    def test_graded_ticket(self):
        t = ticket(n=5, stake_usd=2, contracts=3)
        for l, y in zip(t["legs"], (1, 1, 0, 1, 0)):
            l["y"] = y
        r = V.ticket_verdict(t)
        self.assertEqual(r["misses"], 2)
        self.assertIs(r["won"], False)
        for l in t["legs"]:
            l["y"] = 1
        r = V.ticket_verdict(t)
        self.assertEqual(r["misses"], 0)
        self.assertIs(r["won"], True)

    def test_weakest_three_legs(self):
        t = ticket()
        t["legs"][5]["p_leg"] = 0.80
        t["legs"][2]["p_leg"] = 0.85
        r = V.ticket_verdict(t)
        self.assertEqual([w["leg"] for w in r["weakest"]], ["L5", "L2", "L0"])


# --------------------------------------------------------------------------
# Experiment verdict
# --------------------------------------------------------------------------
def comparison(exp="e", rule="ci_lower_above_zero", required=True, delta=0.01, se=0.004,
               folds=10, folds_won=8):
    return {"exp": exp, "unit": "Brier", "dmax": "2027-01-05", "cand": "c", "base": "b",
            "rule": rule, "required": required, "n": 1000, "folds": folds,
            "folds_won": folds_won, "cand_loss": 0.05, "base_loss": 0.06,
            "delta": delta, "se": se}


class ExperimentVerdict(unittest.TestCase):

    def test_decide_ci_rule(self):
        d = V.decide(comparison(delta=0.01, se=0.004))
        self.assertEqual(d["test"], "PASS")
        self.assertAlmostEqual(d["ci_lo"], 0.01 - 1.96 * 0.004, places=12)
        self.assertAlmostEqual(d["z"], 2.5, places=12)
        self.assertEqual(V.decide(comparison(delta=0.001, se=0.002))["test"], "FAIL_NO_GAIN")
        self.assertEqual(V.decide(comparison(delta=-0.01, se=0.003))["test"], "FAIL_WORSE")
        # A z of 1.9 is not a pass: the lower bound must clear zero.
        self.assertEqual(V.decide(comparison(delta=0.0019, se=0.001))["test"], "FAIL_NO_GAIN")

    def test_decide_every_fold_rule(self):
        self.assertEqual(V.decide(comparison(rule="every_fold", folds_won=10))["test"], "PASS")
        # Nine of ten folds fails even with a large positive z.
        d = V.decide(comparison(rule="every_fold", folds_won=9, delta=0.004, se=0.001))
        self.assertEqual(d["test"], "FAIL_NO_GAIN")
        d = V.decide(comparison(rule="every_fold", folds_won=2, delta=-0.005, se=0.001))
        self.assertEqual(d["test"], "FAIL_WORSE")

    def test_decide_zero_se_and_unknown_rule(self):
        d = V.decide(comparison(delta=0.003, se=0))
        self.assertIsNone(d["z"])
        self.assertEqual(d["test"], "PASS")
        self.assertEqual(V.decide(comparison(rule="not_a_rule", delta=0.02, se=0.001))["test"],
                         "FAIL_NO_GAIN")

    def test_rollup_no_new_edge_when_nothing_is_a_candidate(self):
        r = V.experiment_rollup([comparison(exp="a", delta=0.001, se=0.002),
                                 comparison(exp="b", delta=-0.01, se=0.003)])
        self.assertEqual(r["schema"], "cla277.verdict.discovery.v1")
        self.assertEqual(r["discovery_verdict"], "NO_NEW_EDGE")
        self.assertEqual(r["n_candidate"], 0)
        self.assertEqual([e["decision"] for e in r["experiments"]], ["REJECT", "REJECT"])
        self.assertEqual(r["horizon_adjustment"], 0)
        self.assertEqual(r["leg_count_price_term"], 0)

    def test_rollup_requires_every_required_comparison(self):
        r = V.experiment_rollup([comparison(exp="a", delta=0.01, se=0.004),
                                 comparison(exp="a", delta=0.001, se=0.002)])
        self.assertEqual(r["experiments"][0]["decision"], "REJECT")
        self.assertEqual(r["experiments"][0]["required_tests"], 2)
        self.assertEqual(r["experiments"][0]["required_passed"], 1)
        # A failing comparison that is not required does not reject.
        r = V.experiment_rollup([comparison(exp="a", delta=0.01, se=0.004),
                                 comparison(exp="a", required=False, delta=-0.01, se=0.003)])
        self.assertEqual(r["experiments"][0]["decision"], "CANDIDATE")
        self.assertEqual(r["discovery_verdict"], "CANDIDATE_FOUND")

    def test_rollup_groups_sorted_by_experiment_name(self):
        r = V.experiment_rollup([comparison(exp="zeta"), comparison(exp="alpha")])
        self.assertEqual([e["exp"] for e in r["experiments"]], ["alpha", "zeta"])


if __name__ == "__main__":
    unittest.main()
