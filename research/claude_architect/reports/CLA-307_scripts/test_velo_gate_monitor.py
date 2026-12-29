#!/usr/bin/env python3
"""Unit tests for velo_gate_monitor.py (CLA-307).

STATE: never executed (python3 is refused in the runner that wrote this).
Every expected number comes from a jq run of stage_e_gate_monitor.jq or
stage_f_legview.jq saved under tests/ on 2026-12-27, or from simple counts
of the hand-built rows in tests/fixture_tiny.jsonl.

Run:  python3 -m unittest test_velo_gate_monitor -v   (from this folder)
"""

import copy
import json
import os
import tempfile
import unittest

import velo_gate_monitor as vgm

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")
TOL = 2e-5


def jl(name):
    return vgm.load_jsonl(os.path.join(T, name))


def js(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def statuses(g):
    return {"P1": [v["status"] for v in g["P1_tilt_ladder"]["variants"]],
            "P2": g["P2_ceiling_risk"]["status"], "P3": g["P3_floor_risk"]["status"],
            "P6": [v["status"] for v in g["P6_lock_zone"]["variants"]]}


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fix = jl("fixture_graded_shadow.jsonl")
        cls.tiny = jl("fixture_tiny.jsonl")
        cls.p_small = vgm.load_params(os.path.join(T, "params_fixture_small_thresholds.json"))
        cls.p_2027 = vgm.load_params(os.path.join(HERE, "gate_params_2027.json"))
        cls.p_tiny = vgm.load_params(os.path.join(T, "params_tiny_forward.json"))

    def close(self, got, exp, path="$"):
        if isinstance(exp, dict):
            self.assertIsInstance(got, dict, path)
            self.assertEqual(sorted(got.keys()), sorted(exp.keys()), path)
            for k in exp:
                self.close(got[k], exp[k], path + "." + k)
        elif isinstance(exp, list):
            self.assertIsInstance(got, list, path)
            self.assertEqual(len(got), len(exp), path)
            for i, (g, e) in enumerate(zip(got, exp)):
                self.close(g, e, "%s[%d]" % (path, i))
        elif isinstance(exp, bool) or exp is None or isinstance(exp, str):
            self.assertEqual(got, exp, path)
        else:
            self.assertFalse(isinstance(got, bool) or got is None, path)
            self.assertAlmostEqual(got, exp, delta=TOL, msg=path)

    def tiny_view(self):
        return vgm.leg_view(self.tiny, self.p_tiny)

    def leg(self, view, game_pk, rung, side, venue="kalshi", market="K"):
        hits = [x for x in view if x["game_pk"] == game_pk and x["rung"] == rung
                and x["side"] == side and x["venue"] == venue and x["market"] == market]
        self.assertEqual(len(hits), 1)
        return hits[0]


class TestGoldenParity(Base):
    def test_gate_small_thresholds(self):
        self.close(vgm.gate_status(self.fix, self.p_small),
                   js(os.path.join(T, "golden_gate_status_small.json")))

    def test_gate_default_thresholds(self):
        self.close(vgm.gate_status(self.fix, self.p_2027),
                   js(os.path.join(T, "golden_gate_status_default.json")))

    def test_gate_tiny_forward(self):
        self.close(vgm.gate_status(self.tiny, self.p_tiny),
                   js(os.path.join(T, "golden_tiny_gate_forward.json")))

    def test_legview_first24(self):
        self.close(vgm.leg_view(self.fix[:24], self.p_2027), jl("golden_legview_first24.jsonl"))

    def test_legview_tiny(self):
        self.close(self.tiny_view(), jl("golden_tiny_legview.jsonl"))


class TestStatuses(Base):
    def test_pass_and_kill(self):
        s = statuses(vgm.gate_status(self.fix, self.p_small))
        self.assertEqual(s["P1"], ["PASS", "PASS", "KILL"])
        self.assertEqual(s["P2"], "PENDING")
        self.assertEqual(s["P3"], "PASS")
        self.assertEqual(s["P6"], ["PASS", "PASS", "KILL"])

    def test_pending_under_frozen_thresholds(self):
        g = vgm.gate_status(self.fix, self.p_2027)
        s = statuses(g)
        self.assertEqual(set(s["P1"] + s["P6"] + [s["P2"], s["P3"]]), {"PENDING"})
        self.assertTrue(g["valid_for_promotion"])

    def test_replay_only(self):
        p = copy.deepcopy(self.p_tiny)
        p["mode"] = "replay"
        g = vgm.gate_status(self.tiny, p)
        s = statuses(g)
        self.assertEqual(set(s["P1"] + s["P6"] + [s["P2"], s["P3"]]), {"REPLAY_ONLY"})
        self.assertFalse(g["valid_for_promotion"])

    def test_tiny_forward_statuses(self):
        g = vgm.gate_status(self.tiny, self.p_tiny)
        self.assertEqual(g["P2_ceiling_risk"]["status"], "KILL")
        self.assertEqual(g["P3_floor_risk"]["status"], "PASS")
        self.assertEqual(g["P1_tilt_ladder"]["slope_refit"]["b"], None)
        self.assertEqual([v["status"] for v in g["P1_tilt_ladder"]["variants"]], ["PENDING"] * 3)

    def test_empty_cells_never_pass(self):
        p = copy.deepcopy(self.p_tiny)
        for k in ("p1_n", "p1_kill_n", "p2_n", "p2_pg", "p3_n", "p6_n"):
            p["thr"][k] = 0
        g = vgm.gate_status([self.tiny[1]], p)  # the late-capture row only
        self.assertEqual(g["P0"]["k_legs_graded"], 0)
        s = statuses(g)
        for x in s["P1"] + s["P6"] + [s["P2"], s["P3"]]:
            self.assertNotEqual(x, "PASS")
        for v in g["P1_tilt_ladder"]["variants"] + g["P6_lock_zone"]["variants"]:
            self.assertEqual(v["n"], 0)
            self.assertFalse(v["criteria_met"])

    def test_action_is_shadow_only(self):
        g = vgm.gate_status(self.tiny, self.p_tiny)
        self.assertEqual(g["action"], "none_shadow_only")
        self.assertEqual(g["stake_usd"], 0)


class TestCaptureAndQuotes(Base):
    def test_forward_excludes_late_and_unknown_capture(self):
        g = vgm.gate_status(self.tiny, self.p_tiny)
        self.assertEqual(g["P0"], {"rows_total": 8, "rows_scored": 6, "rows_excluded_capture": 2,
                                   "k_legs_graded": 18, "yes_quotes_scored": 13})

    def test_replay_accepts_null_capture(self):
        p = copy.deepcopy(self.p_tiny)
        p["mode"] = "replay"
        g = vgm.gate_status(self.tiny, p)
        self.assertEqual(g["P0"]["rows_scored"], 7)
        self.assertEqual(g["P0"]["rows_excluded_capture"], 1)
        self.assertEqual(g["P0"]["k_legs_graded"], 21)
        self.assertEqual(g["P0"]["yes_quotes_scored"], 15)

    def test_wide_quote_is_not_scored(self):
        rows = copy.deepcopy(self.tiny)
        base = vgm.gate_status(rows, self.p_tiny)
        rows[3]["legs"] = [l for l in rows[3]["legs"] if l["quote_ok"] is not False]
        cut = vgm.gate_status(rows, self.p_tiny)
        self.assertEqual(base["P1_tilt_ladder"], cut["P1_tilt_ladder"])
        self.assertEqual(base["P6_lock_zone"], cut["P6_lock_zone"])
        self.assertEqual(base["P0"]["yes_quotes_scored"], cut["P0"]["yes_quotes_scored"])

    def test_lock_zone_definition(self):
        g = vgm.gate_status(self.tiny, self.p_tiny)
        z = g["P6_lock_zone"]
        self.assertEqual([v["n"] for v in z["variants"]], [8, 8, 8])
        self.assertEqual((z["yes_floor"]["n_down"], z["yes_floor"]["n_rest"]), (2, 4))
        self.assertEqual((z["no_ceiling"]["n_up"], z["no_ceiling"]["n_rest"]), (0, 2))
        self.assertEqual([v["n"] for v in g["P1_tilt_ladder"]["variants"]], [9, 9, 9])

    def test_lock_zone_boundaries(self):
        def one(bid, ask):
            row = copy.deepcopy(self.tiny[5])
            row["legs"][0].update({"yes_bid": bid, "yes_ask": ask, "p_base": 0.5})
            return vgm.gate_status([row], self.p_tiny)["P6_lock_zone"]["variants"][0]["n"]
        self.assertEqual(one(0.83, 0.85), 1)   # ask at 0.85
        self.assertEqual(one(0.82, 0.84), 0)   # ask under 0.85
        self.assertEqual(one(0.15, 0.17), 1)   # one minus bid at 0.85
        self.assertEqual(one(0.16, 0.18), 0)   # one minus bid under 0.85

    def test_no_ceiling_value_is_hit_minus_no_ask(self):
        g = vgm.gate_status(self.tiny, self.p_tiny)["P2_ceiling_risk"]
        self.assertEqual((g["n_tagged"], g["pg_tagged"], g["n_untagged"]), (1, 1, 2))
        self.assertAlmostEqual(g["tagged"]["m"], 0.05, delta=TOL)      # hit, NO ask 0.95
        self.assertAlmostEqual(g["untagged"]["m"], 0.045, delta=TOL)   # 0.05 and 0.04
        self.assertEqual(g["tagged"]["z"], None)                       # one cluster
        p = copy.deepcopy(self.p_tiny)
        p["mode"] = "replay"
        r = vgm.gate_status(self.tiny, p)["P2_ceiling_risk"]
        self.assertEqual(r["n_tagged"], 2)
        self.assertAlmostEqual(r["tagged"]["m"], -0.445, delta=TOL)    # (0 - 0.94 + 0.05) / 2

    def test_floor_risk_cell(self):
        g = vgm.gate_status(self.tiny, self.p_tiny)["P3_floor_risk"]
        self.assertEqual(g["n"], 1)
        self.assertAlmostEqual(g["hit_minus_ask"]["m"], -0.92, delta=TOL)


class TestLegView(Base):
    def test_no_leg_takes_minus_tilt_and_cap(self):
        v = self.tiny_view()
        self.assertAlmostEqual(self.leg(v, 7, 9, "NO")["p_frozen"], 0.9192, delta=TOL)
        self.assertAlmostEqual(self.leg(v, 7, 2, "YES")["p_frozen"], 0.9557, delta=TOL)
        self.assertAlmostEqual(self.leg(v, 7, 5, "YES")["p_frozen"], 0.5793, delta=TOL)  # 3.0 capped at 2.0
        self.assertAlmostEqual(self.leg(v, 7, 9, "NO")["leg_ask"], 0.95, delta=TOL)

    def test_outs_leg_keeps_base(self):
        x = self.leg(self.tiny_view(), 1, 15, "YES", market="OUTS")
        self.assertEqual(x["p_frozen"], x["p_mid"])
        self.assertEqual(x["watch"], [])

    def test_dabble_leg_band_from_p_base(self):
        x = self.leg(self.tiny_view(), 1, 4, "YES", venue="dabble")
        self.assertEqual((x["leg_ask"], x["band"], x["band_basis"], x["lock_zone"]),
                         (None, "90_95", "p_base", True))
        self.assertAlmostEqual(x["dabble_rank_p"], 0.8926, delta=TOL)
        self.assertEqual(self.leg(self.tiny_view(), 1, 3, "YES")["dabble_rank_p"], None)

    def test_lock_floor_fires_at_exactly_minus_half(self):
        v = self.tiny_view()
        self.assertEqual(self.leg(v, 1, 3, "YES")["watch"], ["LOCK_FLOOR_VELO_DOWN"])
        self.assertEqual(self.leg(v, 1, 3, "YES")["d_bucket"], "DOWN_05")
        self.assertEqual(self.leg(v, 6, 3, "YES")["watch"], [])       # d_l3 -0.49
        self.assertEqual(self.leg(v, 6, 3, "YES")["d_bucket"], "FLAT")
        self.assertEqual(self.leg(v, 1, 5, "YES")["watch"], [])       # ask under 0.85

    def test_watch_codes(self):
        v = self.tiny_view()
        self.assertEqual(self.leg(v, 4, 2, "YES")["watch"], ["PROT_MISSING_ON_YES_PROP"])
        self.assertEqual(self.leg(v, 4, 5, "YES")["watch"], ["WIDE_QUOTE"])
        self.assertEqual(self.leg(v, 5, 2, "YES")["watch"], ["NO_VELO_READ"])
        self.assertEqual(self.leg(v, 2, 2, "YES")["watch"],
                         ["LOCK_FLOOR_VELO_DOWN", "FLOOR_RISK", "LATE_CAPTURE"])
        self.assertEqual(self.leg(v, 3, 9, "NO")["watch"], ["LOCK_CEILING_VELO_UP", "CEILING_RISK"])
        self.assertTrue(self.leg(v, 3, 9, "NO")["would_swap_if_promoted"])
        self.assertFalse(self.leg(v, 4, 2, "YES")["would_swap_if_promoted"])
        self.assertEqual(self.leg(v, 5, 2, "YES")["p_frozen"], 0.91)  # no read: no tilt

    def test_lock_boundary_in_view(self):
        v = self.tiny_view()
        self.assertTrue(self.leg(v, 4, 3, "YES")["lock_zone"])    # ask 0.85
        self.assertFalse(self.leg(v, 4, 4, "YES")["lock_zone"])   # ask 0.84
        self.assertEqual(self.leg(v, 4, 3, "YES")["band"], "85_90")

    def test_every_row_is_shadow_only(self):
        for x in self.tiny_view() + vgm.leg_view(self.fix, self.p_2027):
            self.assertEqual(x["action"], "none_shadow_only")
            self.assertEqual(x["stake_usd"], 0)
            self.assertEqual(x["rating_today"], x["p_mid"])
            self.assertEqual(x["rating_source"], "market_mid")
            self.assertEqual(x["swap_rule"], "different_player_never_tighter_rung")
            self.assertEqual(x["rules"]["dabble_slip_legs"], 16)
            self.assertTrue(x["rules"]["protected_picks"] and x["rules"]["prot_on_every_yes_prop"])

    def test_row_counts(self):
        self.assertEqual(len(self.tiny_view()), 24)
        self.assertEqual(len(vgm.leg_view(self.fix[:24], self.p_2027)), 288)


class TestHelpers(unittest.TestCase):
    def test_round_half_away_from_zero(self):
        self.assertEqual([vgm.jround(x) for x in (0.5, 1.5, 2.5, -0.5, -2.5, 0.49, -0.49)],
                         [1, 2, 3, -1, -3, 0, 0])

    def test_add_is_left_to_right(self):
        self.assertEqual(vgm.jadd([0.1, 0.2, 0.3]), (0.1 + 0.2) + 0.3)
        self.assertEqual(vgm.jadd([]), None)
        self.assertEqual(vgm.mean([]), None)

    def test_null_orders_below_numbers(self):
        self.assertTrue(vgm.jlt(None, 0))
        self.assertFalse(vgm.jge(None, 0))
        self.assertTrue(vgm.jge(0, None))

    def test_truthiness(self):
        self.assertEqual([vgm.jtruthy(x) for x in (None, False, True, 0, 1, "")],
                         [False, False, True, True, True, True])

    def test_zero_spread_cell_has_null_z(self):
        c = vgm.cz([{"v": 0.05, "p": 1}, {"v": 0.05, "p": 2}], lambda r: r["v"], lambda r: r["p"])
        self.assertEqual(c["z"], None)
        self.assertEqual(vgm.dz(c, c), {"diff": 0, "z": None})
        self.assertEqual(vgm.dz({"m": None, "se": None, "z": None}, c), {"diff": None, "z": None})

    def test_slope_needs_minimum_rows(self):
        self.assertEqual(vgm.slope([], 200), {"n": 0, "b": None, "se_p": None, "lo95": None})


class TestCli(Base):
    def test_gate_and_legview_commands(self):
        with tempfile.TemporaryDirectory() as d:
            out1, out2 = os.path.join(d, "g.json"), os.path.join(d, "v.jsonl")
            a = [os.path.join(T, "params_tiny_forward.json"), os.path.join(T, "fixture_tiny.jsonl")]
            self.assertEqual(vgm.main(["gate"] + a + ["--out", out1]), 0)
            self.assertEqual(vgm.main(["legview"] + a + ["--out", out2]), 0)
            self.close(js(out1), js(os.path.join(T, "golden_tiny_gate_forward.json")))
            self.assertEqual(len(vgm.load_jsonl(out2)), 24)


if __name__ == "__main__":
    unittest.main()
