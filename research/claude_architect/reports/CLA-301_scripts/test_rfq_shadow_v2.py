#!/usr/bin/env python3
"""Unit tests for rfq_shadow_v2.py (CLA-301). EXECUTED 2026-12-27.

    python3 -B -I test_rfq_shadow_v2.py
"""
import importlib.util
import json
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPORTS = os.path.dirname(HERE)
V1 = os.path.join(REPORTS, "CLA-265_scripts")
REPO = os.path.dirname(os.path.dirname(os.path.dirname(REPORTS)))
sys.path.insert(0, HERE)
import rfq_shadow_v2 as m  # noqa: E402


def load_v1():
    spec = importlib.util.spec_from_file_location("v1_port", os.path.join(V1, "rfq_multiplier_shadow.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


BASE = {"logged_at": "2027-01-05T09:00:00-08:00", "tip": "2027-01-05T16:00:00-08:00",
        "teams": "X@Y", "g": "g1", "player": None, "market": "m", "thr": 1}


def leg(**kw):
    return m.leg_shadow(dict(BASE, **kw))


class V1Parity(unittest.TestCase):
    def test_leg_fixtures_match_jq_goldens_on_all_v1_keys(self):
        rows = m.read_jsonl(os.path.join(V1, "tests", "fixture_legs.jsonl"))
        want = m.read_jsonl(os.path.join(V1, "tests", "out_stage_c.jsonl"))
        self.assertEqual(len(rows), 13)
        for r, w in zip(rows, want):
            g = m.leg_shadow(r)
            self.assertEqual(len(g), 41)
            for k in w:
                if k in ("schema", "unit"):
                    continue
                self.assertTrue(m.same(g[k], w[k]), (w["ticker"], k))

    def test_ticket_fixtures_match_jq_goldens_when_curve_is_primary(self):
        tickets = m.read_jsonl(os.path.join(V1, "tests", "fixture_tickets.jsonl"))
        want = {w["ticket_id"]: w for w in m.read_jsonl(os.path.join(V1, "tests", "out_stage_d.jsonl"))}
        for t in tickets:
            g = m.ticket_shadow(t, primary="curve")
            w = want[t["ticket_id"]]
            for k in w:
                if k == "schema":
                    continue
                gv = g[k]
                if k == "legs":
                    gv = [{kk: vv for kk, vv in l.items() if kk != "breakeven_p_floor"} for l in gv]
                if k == "flags":
                    gv = [f for f in gv if f not in ("PRICE_FLOOR_BINDING", "FIRST_START_WITHIN_30M")]
                self.assertTrue(m.same(gv, w[k]), (t["ticket_id"], k))


class TimeHandling(unittest.TestCase):
    TK = "KXNBATOTAL-27JAN05SSSTTT-250"

    def test_in_play_is_detected_across_utc_offsets_where_v1_misses_it(self):
        row = dict(BASE, sport="nba", tk=self.TK, side="no", ask=0.95, bid=0.94, cal_p=None,
                   logged_at="2027-01-05T17:00:00-08:00", tip="2027-01-06T00:30:00+00:00")   # tip = 16:30 PT
        self.assertIn("IN_PLAY", m.leg_shadow(row)["flags"])
        self.assertNotIn("IN_PLAY", load_v1().leg_shadow(row)["flags"])       # the v1 defect

    def test_pregame_utc_tip_and_pacific_slate(self):
        r = leg(sport="nba", tk=self.TK, side="no", ask=0.95, bid=0.94, cal_p=None,
                logged_at="2027-01-05T15:00:00-08:00", tip="2027-01-06T03:00:00+00:00")       # 19:00 PT
        self.assertEqual(r["flags"], [])
        self.assertEqual(r["mins_to_start"], 240)
        self.assertEqual(r["slate"], "2027-01-05")

    def test_start_within_30_minutes_is_flagged_not_excluded(self):
        r = leg(sport="nba", tk=self.TK, side="no", ask=0.95, bid=0.94, cal_p=None,
                logged_at="2027-01-05T15:45:00-08:00")
        self.assertEqual(r["flags"], ["STARTS_WITHIN_30M"])
        self.assertEqual(r["kalshi_action"], "OK")

    def test_unknown_start_is_flagged(self):
        r = leg(sport="nba", tk=self.TK, side="no", ask=0.95, bid=0.94, cal_p=None, tip=None)
        self.assertEqual(r["flags"], ["START_UNKNOWN"])
        self.assertIsNone(r["slate"])


class ProtTwins(unittest.TestCase):
    PROT = "KXNBAASTPROT-26DEC27MEMLAL-MEMCBOOZER27-2"

    def test_twin_ticker(self):
        self.assertEqual(m.twin_ticker(self.PROT), "KXNBAAST-26DEC27MEMLAL-MEMCBOOZER27-2")
        self.assertIsNone(m.twin_ticker("KXNBAAST-26DEC27MEMLAL-MEMCBOOZER27-2"))
        self.assertTrue(m.is_prot_ticker(self.PROT))

    def test_lookup_prefers_yes_row_and_converts_no_row(self):
        rows = [{"tk": "T1", "side": "no", "ask": 0.12, "bid": 0.10, "logged_at": "x"},
                {"tk": "T2", "side": "no", "ask": 0.12, "bid": 0.10, "logged_at": "x"},
                {"tk": "T2", "side": "yes", "ask": 0.91, "bid": 0.89, "logged_at": "x"},
                {"tk": "T3", "side": "yes", "ask": 0.91, "bid": 0, "logged_at": "x"}]
        tw = m.build_twin_lookup(rows)
        self.assertAlmostEqual(tw["T1"]["yes_mid"], 0.89)
        self.assertAlmostEqual(tw["T2"]["yes_mid"], 0.90)
        self.assertNotIn("T3", tw)

    def test_adapter_applies_twin_mid_to_prot_yes_floor(self):
        pool_leg = {"ticker": self.PROT, "side": "yes", "sport": "NBA", "side_ask": 0.85, "side_bid": 0.82,
                    "start_utc": "2026-12-28T02:10:00+00:00", "model_p": 0.8959, "protected": True,
                    "game_key": "26DEC27MEMLAL", "player": "Cameron Boozer", "leg_type": "prot_yes_floor", "rung": 2.0}
        tw = {"KXNBAAST-26DEC27MEMLAL-MEMCBOOZER27-2": {"yes_mid": 0.81, "as_of": "t"}}
        r = m.leg_shadow(m.leg_from_pool(pool_leg, "2026-12-27T12:21:02-08:00", tw))
        self.assertEqual((r["sport"], r["leg_class"]), ("nba", "PROT_YES_FLOOR"))
        self.assertEqual((r["p_hit"], r["p_hit_src"]), (0.81, "mid+prot_twin_mid"))
        self.assertEqual(r["prot_premium"], 0.025)
        self.assertEqual(r["mins_to_start"], 349)
        self.assertEqual(r["flags"], ["MODEL_BELOW_MID"] if 0.8959 < 0.835 - 0.03 else ["P_BELOW_90"])
        r2 = m.leg_shadow(m.leg_from_pool(pool_leg, "2026-12-27T12:21:02-08:00", {}))
        self.assertEqual((r2["p_hit"], r2["p_hit_src"]), (0.81, "mid+prot_class_haircut"))   # 0.85 - 0.04
        self.assertIn("PROT_NO_TWIN_MID", r2["flags"])

    def test_prot_no_leg_takes_no_haircut_and_needs_no_swap(self):
        r = leg(sport="nba", tk="KXNBASTLPROT-27JAN05AAABBB-AAAJDOE1-3", side="no", ask=0.93, bid=0.91, cal_p=None)
        self.assertEqual((r["p_hit"], r["leg_class"], r["kalshi_action"]), (0.92, "PROT_NO", "OK"))


class Units(unittest.TestCase):
    def test_units(self):
        self.assertEqual(m.leg_unit("KXNBAPTS-27JAN05GGGHHH-GGGASMITH3-25"), "GGGASMITH3")
        a = m.leg_unit("KXNBA1HSPREAD-26DEC27MINGSW-GSW15")
        b = m.leg_unit("KXNBA1HSPREAD-26DEC27MINGSW-MIN16")
        c = m.leg_unit("KXNBA1HSPREAD-26DEC27MINGSW-MIN20")
        self.assertNotEqual(a, b)
        self.assertEqual(b, c)
        self.assertEqual(m.leg_unit("KXNHLTOTAL-27JAN05EEEFFF-10"), "KXNHLTOTAL-27JAN05EEEFFF")


class Pricing(unittest.TestCase):
    def test_floor_rule_and_credit(self):
        self.assertAlmostEqual(m.price_floor(0.10), 0.1002)                       # below 20x posted: product
        self.assertAlmostEqual(m.price_floor(0.001), 0.001 + m.FLOOR_F)
        self.assertAlmostEqual(m.floor_credit(m.FLOOR_F), 0.5)                    # half credit at posted = 1/f = 692x
        self.assertEqual(m.floor_credit(0.2), 1.0)
        self.assertAlmostEqual(m.price_floor(1 / 38301.22), 1 / 679.8, delta=2e-6)  # D27_PROT_A_1000X prediction

    def test_floor_anchor_shrinks_to_prior(self):
        self.assertEqual(m.floor_anchor([]), m.FLOOR_F)
        self.assertAlmostEqual(m.floor_anchor([0.0027, 0.0014], prior=0.0014, k=1), 0.0055 / 3)

    def test_cost_and_regions(self):
        self.assertEqual(m.contract_cost(0.798867), 0.8102)
        self.assertEqual(m.contract_cost(0.003165), 0.0034)
        self.assertEqual([m.region(x) for x in (19.9, 20, 299.9, 300, 2999, 3000)],
                         ["r1", "r2", "r2", "r3", "r3", "r4"])

    def test_ticket_flags_floor_binding_and_breakeven(self):
        legs = [leg(sport="nba", tk="KXNBAPTSPROT-27JAN05G%02dH-P%02d-10" % (i, i), side="yes",
                    ask=0.90, bid=0.88, cal_p=None, twin_mid=0.89) for i in range(80)]
        t = m.ticket_shadow({"ticket_id": "T80", "stake_usd": 2.5, "legs": legs})
        self.assertEqual(t["price_primary"], "floor")
        self.assertAlmostEqual(t["posted_mult"], 0.9 ** -80, delta=0.01)          # 4,570x
        self.assertLess(t["floor_credit"], 0.5)
        self.assertIn("PRICE_FLOOR_BINDING", t["flags"])
        self.assertEqual(t["audit_verdict"], "REVIEW")
        self.assertAlmostEqual(t["legs"][0]["breakeven_p_floor"], 0.9 ** t["floor_credit"], places=3)
        self.assertEqual((t["n_yes"], t["n_prot_yes"], t["yes_share"]), (80, 80, 1.0))
        self.assertLess(t["price_models"]["floor"]["gross_mult"], 700)             # the floor caps the payout
        self.assertAlmostEqual(t["p_survive"], 0.89 ** 80, places=6)
        self.assertAlmostEqual(t["p_survive_at_ask"], 0.9 ** 80, places=6)


class Goldens(unittest.TestCase):
    def test_stage_b_walk_forward_reproduces_cla265(self):
        wf = m.curve_walk_forward(m.read_jsonl(os.path.join(REPORTS, "CLA-079_scripts", "obs.jsonl")))
        s = wf["summary"][0]
        self.assertEqual((wf["n_rows"], wf["n_days"], wf["test_rows"], wf["test_days"]), (409, 21, 255, 16))
        self.assertEqual((s["rule"], s["fit"], s["addf"], s["fit_anchor"], s["addf_anchor"]),
                         (0.547, 0.286, 0.279, 0.219, 0.22))
        self.assertAlmostEqual(wf["final"]["f"], m.FLOOR_F, places=12)
        self.assertAlmostEqual(wf["final"]["F"]["r3"]["b"], 0.571, places=3)

    def test_stage_a_replay_of_the_saved_rfqs(self):
        d = os.path.join(REPO, "research", "discovery", "gb145_rfq_experiments")
        rfqs = []
        for name in ("rfq_round1_results.json", "rfq_round2_results.json"):
            with open(os.path.join(d, name)) as fh:
                rfqs.extend(json.load(fh))
        obs = m.rfq_observations(rfqs)
        self.assertEqual((len(obs), sum(o["is_base"] for o in obs), sum(o["n_quotes"] for o in obs)), (40, 6, 206))
        base = [round(next(q["ln_rho"] for q in o["makers"] if q["m"] == "3bfc7aa4"), 4) for o in obs if o["is_base"]]
        self.assertEqual(base, [0.0019, -0.0515, -0.0513, -0.0194, 0.0014, 0.002])

    def test_dec27_forward_errors(self):
        rows = [t for t in m.read_jsonl(os.path.join(HERE, "receipts_placement.jsonl"))
                if t["file"].startswith("2026-12-27") and t.get("fill_price")]
        self.assertEqual(len(rows), 23)
        err = {"product": [], "curve": [], "floor": []}
        for t in rows:
            A = math.prod(l["side_ask"] for l in t["legs"])
            q = -math.log(t["fill_price"])
            err["product"].append(abs(q + math.log(m.price_product(A))))
            err["curve"].append(abs(q + math.log(m.price_curve(A))))
            err["floor"].append(abs(q + math.log(m.price_floor(A))))
        mae = {k: round(sum(v) / len(v), 3) for k, v in err.items()}
        self.assertEqual(mae, {"product": 1.166, "curve": 0.305, "floor": 0.25})


if __name__ == "__main__":
    unittest.main(verbosity=1)
