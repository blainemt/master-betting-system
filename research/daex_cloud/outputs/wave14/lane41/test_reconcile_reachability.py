import itertools
import json
import math
import sys
import unittest

sys.dont_write_bytecode = True
import reconcile_reachability as r

RESULTS = r.build_results()
CELLS = RESULTS["cells"]


def tiny_pool():
    return [x for x in r.build_pool("NHL") if x["game"] < 3]


def brute(pool, ladder, c):
    routes = []
    for n in range(1, len(pool) + 1):
        for sub in itertools.combinations(pool, n):
            if not r.validate_route(list(sub), ladder):
                routes.append(r.evaluate(sub, c))
    return routes


class Method(unittest.TestCase):
    def test_max_gross_matches_brute_force(self):
        pool = tiny_pool()
        best = max(x["gross"] for x in brute(pool, 1, 0.04))
        self.assertAlmostEqual(r.max_gross(pool)[0], best)

    def test_upper_bound_covers_every_route(self):
        pool = tiny_pool()
        for c in (0.0, 0.04):
            routes = brute(pool, 10, c)
            limit = r.bound(r.game_options(pool, c), 10)[0]
            self.assertLessEqual(max(x["ev"] for x in routes), r.ev_upper(limit, 10) + 1e-12)
            self.assertLessEqual(max(x["fill_fair"] for x in routes), math.exp(limit) + 1e-12)

    def test_search_is_near_brute_force_optimum(self):
        pool = tiny_pool()
        best = max(x["ev"] for x in brute(pool, 10, 0.04))
        found = r.evaluate(r.search(pool, 10, 0.04), 0.04)["ev"]
        self.assertLessEqual(found, best + 1e-12)
        self.assertAlmostEqual(found, best, places=3)

    def test_search_returns_none_when_unreachable(self):
        self.assertIsNone(r.search(r.build_pool("NBA"), 1000, 0.03))


class Claims(unittest.TestCase):
    def test_nba_500x_and_nhl_1000x_are_reachable(self):
        for name, ladder in (("NBA_500x", 500), ("NHL_1000x", 1000)):
            self.assertFalse(CELLS[name]["lane33_feasible"])
            self.assertEqual(CELLS[name]["witness"]["violations"], [])
            self.assertGreaterEqual(CELLS[name]["witness"]["gross"], ladder)
            self.assertTrue(CELLS[name]["reachable_net"])

    def test_nba_1000x_is_unreachable(self):
        self.assertEqual(RESULTS["summary"]["unreachable"], ["NBA_1000x"])
        self.assertLess(CELLS["NBA_1000x"]["max_gross"], 1000)

    def test_all_21_lane33_cells_improve(self):
        self.assertEqual(RESULTS["summary"]["lane33_cells"], 21)
        self.assertEqual(RESULTS["summary"]["witness_beats_lane33"], 21)

    def test_no_legal_route_has_positive_ev(self):
        self.assertLess(RESULTS["summary"]["max_ev_upper_bound"], 0)

    def test_lane37_values_respect_bound_and_match_witnesses(self):
        self.assertEqual(RESULTS["summary"]["lane37_above_bound"], 0)
        low, high = RESULTS["summary"]["witness_minus_lane37_min_max"]
        self.assertLess(max(abs(low), abs(high)), 2e-4)

    def test_recovered_cells_cannot_meet_fill_floor(self):
        for name in ("NBA_500x", "NHL_1000x"):
            self.assertLess(CELLS[name]["fill_fair_upper_bound"], r.FLOOR)

    def test_every_witness_is_legal(self):
        for row in CELLS.values():
            self.assertEqual(row.get("witness", {}).get("violations", []), [])


class Guards(unittest.TestCase):
    def setUp(self):
        self.legs = r.max_gross(r.build_pool("NFL"))[1][:10]

    def test_non_core_sport_rejected(self):
        for sport in ("SOCCER", "TENNIS", "UFC"):
            with self.assertRaises(ValueError):
                r.build_pool(sport)

    def test_holdout_dates_flagged(self):
        for day in ("2026-12-28", "2027-02-25"):
            legs = [dict(self.legs[0], date=day)] + self.legs[1:]
            self.assertIn("date", r.validate_route(legs, 1))

    def test_prot_stake_and_protected_picks(self):
        self.assertEqual(r.validate_route(self.legs, 1), [])
        self.assertIn("prot", r.validate_route([dict(self.legs[0], market="x")], 1))
        self.assertIn("prot", r.validate_route([dict(self.legs[0], side="yes")], 1))
        self.assertIn("protected_picks", r.validate_route(self.legs, 1, protected_picks=False))
        for stake in (0, float("nan"), float("inf"), True, "1u"):
            self.assertIn("stake", r.validate_route(self.legs, 1, stake_usd=stake))

    def test_route_structure_rules(self):
        self.assertIn("duplicate_player", r.validate_route([self.legs[0]] * 2, 1))
        same = [x for x in r.build_pool("NFL") if x["game"] == 0]
        self.assertIn("per_game", r.validate_route(same, 1))
        self.assertIn("rung", r.validate_route([dict(self.legs[0], rung="tight")], 1))


class Saved(unittest.TestCase):
    def test_saved_results_are_current_and_synthetic(self):
        saved = json.loads((r.HERE / "reconcile_results.json").read_text())
        self.assertEqual(saved, json.loads(json.dumps(RESULTS)))
        self.assertTrue(saved["label"].startswith("SYNTHETIC"))

    def test_inputs_match_lane33(self):
        lane33 = r.load("lane33", "results_summary.json")
        for sport, (games, high, low, penalty) in r.PROFILES.items():
            self.assertEqual(lane33["sports"][sport]["profile"],
                             {"games": games, "p_high": high, "p_low": low, "penalty": penalty})


if __name__ == "__main__":
    unittest.main()
