"""Unit tests for bum_shadow.py (CLA-289). NEVER EXECUTED in the runner that wrote them.

Run from this folder:  python3 -m unittest test_bum_shadow -v

Parity tests compare the Python port with the outputs the jq stage programs actually produced.
Expected numbers in the hand examples were computed with jq (`echo '{}' | jq ...`), not by hand.
"""
import math
import os
import unittest

import bum_shadow as B

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")
R95 = os.path.join(HERE, "..", "CLA-095_scripts")
TOL = 1e-4


def P(*parts):
    return os.path.join(*parts)


def rows(*paths):
    return [r for r in B.read_stream(paths) if isinstance(r, dict)]


class Approx:
    def assertDeep(self, got, exp, path="", keys=None):
        if isinstance(exp, dict):
            self.assertIsInstance(got, dict, path)
            for k in (keys if keys is not None else exp.keys()):
                self.assertIn(k, got, path + "." + k)
                self.assertDeep(got[k], exp[k], path + "." + k)
        elif isinstance(exp, list):
            self.assertIsInstance(got, list, path)
            self.assertEqual(len(got), len(exp), path)
            for i, (g, e) in enumerate(zip(got, exp)):
                self.assertDeep(g, e, "%s[%d]" % (path, i))
        elif isinstance(exp, bool) or exp is None or isinstance(exp, str):
            self.assertEqual(got, exp, path)
        elif isinstance(exp, (int, float)):
            self.assertIsInstance(got, (int, float), path)
            self.assertFalse(isinstance(got, bool), path)
            self.assertLessEqual(abs(got - exp), TOL, "%s: %r vs %r" % (path, got, exp))
        else:
            self.assertEqual(got, exp, path)

    def assertRows(self, got, exp, skip=()):
        self.assertEqual(len(got), len(exp))
        for i, (g, e) in enumerate(zip(got, exp)):
            keys = [k for k in e.keys() if k not in skip]
            self.assertDeep(g, e, "row%d" % i, keys=keys)


class TestParity(unittest.TestCase, Approx):
    def test_stage_a_prior_season_real_day(self):
        got = B.stage_a(rows(P(HERE, "curves_2023_2026.jsonl"), P(R95, "ump_games_20250704.jsonl"),
                             P(R95, "takes_20250704.jsonl")))
        exp = rows(P(HERE, "stage_a_out_20250704.jsonl"))
        # that file was written by an earlier version of stage A without the curve_rule field
        self.assertRows(got, exp, skip=("curve_rule",))
        self.assertTrue(all(g["curve_rule"] == "prior_season" for g in got))
        self.assertTrue(all(g["curve_season"] == 2024 for g in got))

    def test_stage_a_same_season_real_day(self):
        got = B.stage_a(rows(P(HERE, "cfg_same_season.json"), P(HERE, "curves_2023_2026.jsonl"),
                             P(R95, "ump_games_20250704.jsonl"), P(R95, "takes_20250704.jsonl")))
        self.assertRows(got, rows(P(HERE, "stage_a_out_20250704_same_season.jsonl")))

    def test_stage_b_fixture(self):
        got = B.stage_b(rows(P(T, "fixture_b_games.jsonl")))
        self.assertRows(got, rows(P(T, "expected_b.jsonl")))

    def test_stage_c_fixture(self):
        got = B.stage_c(rows(P(T, "fixture_c_ustate.jsonl"), P(T, "fixture_c_clock.json"),
                             P(T, "fixture_c_assign.jsonl")))
        self.assertRows(got, rows(P(T, "expected_c.jsonl")))

    def test_stage_d_fixture(self):
        got = B.stage_d(rows(P(T, "expected_c.jsonl"), P(T, "fixture_d_legs.jsonl")))
        exp = rows(P(T, "expected_d.jsonl"))
        self.assertRows(got, exp)
        for g, e in zip(got, exp):
            self.assertEqual(g["audit_line"], e["audit_line"])


class TestHandExamples(unittest.TestCase):
    K2024_TOP_STRIKE = [[0.1, 0.3717], [1, 0.7161], [2, 0.8269], [3, 0.8942]]

    def test_a_interp(self):
        k = self.K2024_TOP_STRIKE
        for a, exp in [(0.05, 0.3717), (0.1, 0.3717), (0.55, 0.5438999999999999), (3.0, 0.8942),
                       (4.0, 0.9610783551240614)]:
            self.assertAlmostEqual(B.interp(k, a), exp, places=12)
        self.assertEqual(B.gcap(0.9999), 0.995)
        self.assertEqual(B.gcap(0.001), 0.005)

    def test_b_miss_weight(self):
        self.assertAlmostEqual(B.miss_weight(0.5), 0.6931471805599453, places=12)
        self.assertAlmostEqual(B.miss_weight(0.99), 4.605170185988091, places=12)
        self.assertAlmostEqual(B.miss_weight(0.99) / B.miss_weight(0.5), 6.643856189774724, places=9)

    def test_c_csae_identity_toy_game(self):
        knots = self.K2024_TOP_STRIKE
        curves = [{"kind": "curve", "season": 2024, "key": e + s, "knots": knots}
                  for e in ("top", "bot", "inside", "outside") for s in ("_strike", "_ball")]
        ump = {"pk": 1, "d": "2025-05-01", "hp_id": 5, "hp": "Toy", "dn": "day"}
        takes = [{"gp": "1", "cs": 1, "d": 0.5, "edge": "out"},    # true strike called strike: right
                 {"gp": "1", "cs": 1, "d": -0.3, "edge": "out"},   # close ball called strike: miss, extra strike
                 {"gp": "1", "cs": 0, "d": -2.5, "edge": "top"},   # routine-ish ball called ball: right
                 {"gp": "1", "cs": 0, "d": 1.2, "edge": "in"}]     # true strike called ball: miss, squeezed
        (g,) = B.stage_a(curves + [ump] + takes)
        self.assertEqual(g["n_take"], 4)
        self.assertEqual(g["misses"], 2)
        self.assertEqual(g["extra_strikes"], 1)
        self.assertEqual(g["squeezed"], 1)
        self.assertEqual(g["curve_season"], 2024)
        self.assertLessEqual(abs(g["csae"] - (g["call"] + 2 * (g["sell"] + g["rb"]))), 3e-4)
        self.assertEqual(g["identity_resid"], 0)

    def test_d_grade_mapping(self):
        season = [(-40, 50), (-14, 60), (-9.5, 65), (0, 75), (14, 90), (22, 95), (40, 99)]
        for x, exp in season:
            self.assertEqual(B.jq_round(B.pl(B.SEASON_KNOTS, x)), exp)
        self.assertEqual(B.pl(B.SEASON_KNOTS, 22), 94.5)   # rounds half away from zero to 95
        game = [(-100, 50), (-36, 60), (0, 75), (36, 90), (54, 95), (100, 99)]
        for x, exp in game:
            self.assertEqual(B.jq_round(B.pl(B.GAME_KNOTS, x)), exp)
        self.assertEqual([B.letter(v) for v in (95, 85, 75, 65, 55)], ["A", "B", "C", "D", "F"])

    def test_rounding_and_tostring(self):
        self.assertEqual(B.r4(0.00005), 0.0001)
        self.assertEqual(B.r4(-0.00005), -0.0001)
        self.assertEqual(B.r4(1.23456), 1.2346)
        self.assertEqual([B.jq_tostring(v) for v in (5.3282, 0.0, -0.8961, 1.0, 0.1)],
                         ["5.3282", "0", "-0.8961", "1", "0.1"])
        self.assertEqual(B.jq_tostring(-0.0), "-0")

    def test_e_no_clock_blocks_every_row(self):
        got = B.stage_c(rows(P(T, "fixture_c_ustate.jsonl"), P(T, "fixture_c_assign.jsonl")))
        self.assertEqual(len(got), 11)
        for g in got:
            self.assertIn("NO_CLOCK", g["flags"])
            self.assertFalse(g["usable_prebet"])
            self.assertIsNone(g["generated_at_utc"])

    def test_f_sign_table(self):
        game = {"kind": "shadow_game", "pk": 1, "hp": "Wide Ump", "bum_shrunk": -12.0, "bum_letter": "D",
                "bum_z": -1.0, "bum_third": "low", "csae_pg_shrunk": 2.0, "zone_lean": "pitcher",
                "info_d_k_per_starter": B.r4(0.21 * 2.0 * 0.5 * 0.62),
                "info_d_bb_per_starter": B.r4(-0.20 * 2.0 * 0.5 * 0.62),
                "info_d_runs_game": B.r4(-0.125 * 2.0), "flags": [], "usable_prebet": True}
        legs = [{"kind": "leg", "leg_id": "kyes", "pk": 1, "market": "K", "direction": "over", "side": "yes",
                 "line": 2, "mid": 0.90, "prot": True, "product": "kalshi_parlay"},
                {"kind": "leg", "leg_id": "kno", "pk": 1, "market": "K", "direction": "over", "side": "no",
                 "line": 9, "mid": 0.95, "product": "kalshi_parlay"},
                {"kind": "leg", "leg_id": "totno", "pk": 1, "market": "TOTAL", "direction": "over", "side": "no",
                 "line": 13.5, "mid": 0.94, "product": "kalshi_parlay"},
                {"kind": "leg", "leg_id": "bbyes", "pk": 1, "market": "BB", "direction": "over", "side": "yes",
                 "line": 3, "mid": 0.30, "prot": True, "product": "kalshi_parlay"}]
        out = {r["leg_id"]: r for r in B.stage_d([game] + legs)}
        self.assertEqual(out["kyes"]["mech_sign"], 1)
        self.assertGreater(out["kyes"]["info_shift_pp"], 0)
        self.assertEqual(out["kno"]["mech_sign"], -1)
        self.assertLess(out["kno"]["info_shift_pp"], 0)
        self.assertEqual(out["totno"]["mech_sign"], 1)
        self.assertGreater(out["totno"]["info_shift_pp"], 0)
        self.assertEqual(out["bbyes"]["mech_sign"], -1)
        self.assertLess(out["bbyes"]["info_shift_pp"], 0)
        for r in out.values():
            self.assertEqual(r["applied_shift_pp"], 0)
            self.assertTrue(r["never_gate"])
            self.assertTrue(r["usable_prebet"])

    def test_prot_missing_flag(self):
        game = {"kind": "shadow_game", "pk": 1, "csae_pg_shrunk": 0.0, "info_d_k_per_starter": 0.0,
                "flags": [], "usable_prebet": True}
        leg = {"kind": "leg", "leg_id": "x", "pk": 1, "market": "K", "direction": "over", "side": "yes",
               "line": 3, "mid": 0.85, "product": "kalshi_parlay"}
        (r,) = B.stage_d([game, leg])
        self.assertIn("PROT_REQUIRED_MISSING", r["flags"])
        self.assertFalse(r["usable_prebet"])

    def test_poisson_bisection_hits_target(self):
        lam = B.lamfor(2, 0.93)
        self.assertAlmostEqual(B.psf(2, lam), 0.93, places=6)
        self.assertAlmostEqual(B.bigphi(B.zinv(0.06)), 0.06, places=6)


if __name__ == "__main__":
    unittest.main()
