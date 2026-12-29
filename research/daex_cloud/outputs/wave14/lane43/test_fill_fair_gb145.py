import json
import math
import sys
import unittest

sys.dont_write_bytecode = True
import fill_fair_gb145 as f

R = f.build_results()
G = f.lane31()


def combo(n, p=0.8, quote=0.81):
    legs = [{"sport": "NFL", "player": "P%02d" % i, "game": i, "p": p, "q": quote} for i in range(n)]
    return f.gb145_combo(legs)


class FillFair(unittest.TestCase):
    def test_lane33_routes_rebuild_exactly(self):
        self.assertEqual(R["lane33_route_mismatches"], [])
        self.assertEqual(R["fill_fair"]["routed_cells"], 21)

    def test_eleven_below_floor_only_with_penalty(self):
        self.assertEqual(R["fill_fair"]["below_floor_penalised"], 11)
        self.assertEqual(R["fill_fair"]["below_floor_independent"], 0)

    def test_count_depends_on_definition(self):
        self.assertEqual(R["fill_fair"]["below_floor_penalised_net_basis"], 13)

    def test_ev_at_0405_reproduces_by_enumeration_free_identity(self):
        p = 0.77 ** 20
        self.assertAlmostEqual(R["fill_fair"]["ev_20_legs_at_0405"], 0.93 * 0.405 + 0.07 * p - 1)
        self.assertEqual(round(R["fill_fair"]["ev_20_legs_at_0405"], 3), -0.623)

    def test_floor_fill_is_still_negative_and_breakeven_exceeds_one(self):
        self.assertLess(R["fill_fair"]["ev_20_legs_at_floor"], 0)
        ratio = R["fill_fair"]["breakeven_fill_fair_20_legs"]
        self.assertGreater(ratio, 1)
        self.assertAlmostEqual(f.ev_at_fill_fair(ratio, 0.77 ** 20), 0)

    def test_lane31_leg_gate_floor_boundaries(self):
        self.assertEqual(f.probe_leg_gate(0.599), "veto")
        self.assertEqual(f.probe_leg_gate(0.600), "pass")
        self.assertEqual(f.probe_leg_gate(0.601), "pass")

    def test_lane31_leg_gate_skips_missing_fill_fair(self):
        self.assertEqual(f.probe_leg_gate(None), "pass")
        self.assertEqual(f.probe_leg_gate(0.405), "veto")


class GB145(unittest.TestCase):
    def test_sixteen_passes_seventeen_vetoes(self):
        self.assertEqual(G.evaluate_gb145(combo(16))["decision"], "pass")
        self.assertEqual(G.evaluate_gb145(combo(17))["decision"], "veto")

    def test_every_lane33_route_vetoed_for_leg_cap_alone(self):
        self.assertEqual(R["gb145"]["routes_over_16_legs"], 21)
        self.assertEqual(R["gb145"]["vetoed_only_for_leg_cap"], 21)
        self.assertEqual(R["gb145"]["min_legs"], 19)

    def test_cla304_gate_does_not_check_joint_floor(self):
        result = G.evaluate_gb145(combo(16, p=0.1, quote=0.5))
        self.assertEqual(result["decision"], "pass")
        self.assertFalse(any("joint" in c["id"] for c in result["checks"]))

    def test_joint_floors_match_lane31_ladders(self):
        for ladder, floor in f.JOINT_FLOORS.items():
            self.assertEqual(G.LADDERS["%dx" % ladder]["min_joint_hit"], floor)

    def test_joint_floor_impossible_above_100x_when_quote_exceeds_p(self):
        for ladder in (250, 500, 1000):
            self.assertAlmostEqual(f.JOINT_FLOORS[ladder] * ladder, 1.0)
        for row in R["within_16"].values():
            self.assertLess(row["independent"]["fill_fair"], 1)
        self.assertFalse(R["within_16"]["NCAAF_250x"]["independent"]["meets_joint_floor"])
        self.assertEqual(R["gb145"]["meet_joint_floor_independent"], [])

    def test_within_16_reachable_cells_and_legality(self):
        self.assertEqual(len(R["within_16"]), 6)
        for name, row in R["within_16"].items():
            ladder = int(name.split("_")[1][:-1])
            for label in ("independent", "penalised"):
                self.assertLessEqual(row[label]["n_legs"], 16)
                self.assertGreaterEqual(row[label]["gross"], ladder)
                self.assertEqual(row[label]["gb145"]["decision"], "pass")

    def test_cutting_to_16_legs_loses_the_ladder(self):
        for name, row in R["routes"].items():
            self.assertEqual(row["gb145_if_cut_to_16_legs"]["decision"], "pass")
            self.assertLess(row["gross_after_cut_to_16"], int(name.split("_")[1][:-1]))


class Saved(unittest.TestCase):
    def test_saved_results_current_and_synthetic(self):
        saved = json.loads((f.HERE / "conflict_results.json").read_text())
        self.assertEqual(saved, json.loads(json.dumps(R)))
        self.assertTrue(saved["label"].startswith("SYNTHETIC"))


if __name__ == "__main__":
    unittest.main()
