import json
import math
import sys
import unittest
from itertools import combinations
from pathlib import Path

sys.dont_write_bytecode = True
import audit_lane33 as a

SAVED = json.loads((a.TARGET / "results_summary.json").read_text())
RESULTS = json.loads((a.HERE / "audit_results.json").read_text())


def pool_of(sport):
    return a.build_pool(sport, SAVED["sports"][sport]["profile"])


class Math(unittest.TestCase):
    def test_gross_needed_for_net(self):
        for t in a.LADDERS:
            self.assertAlmostEqual(a.solve_gross(t, a.net_profit_fee), 1 + (t - 1) / 0.93, places=6)

    def test_assumed_price_fee_needs_slightly_less_gross(self):
        for t in a.LADDERS:
            alt = a.solve_gross(t, a.net_price_fee)
            self.assertTrue(t < alt < a.solve_gross(t, a.net_profit_fee))

    def test_fair_quote_identity_by_enumeration(self):
        probs = [0.6, 0.7, 0.9]
        ev = 0.0
        for mask in range(8):
            w = math.prod(p if mask >> i & 1 else 1 - p for i, p in enumerate(probs))
            ev += w * ((a.net_profit_fee(1 / math.prod(probs)) if mask == 7 else 0) - 1)
        self.assertAlmostEqual(ev, -0.07 * (1 - math.prod(probs)))

    def test_every_saved_number_reproduces(self):
        r = a.reproduce(SAVED)
        self.assertGreater(r["values_checked"], 350)
        self.assertEqual(r["mismatches"], [])

    def test_report_tables_match_recomputation(self):
        self.assertEqual(RESULTS["report_table_rows_parsed"], 6)
        self.assertEqual(RESULTS["report_table_mismatches"], [])
        self.assertTrue(a.substitution_claim(SAVED)["dabble_table_matches"])


class Disputes(unittest.TestCase):
    def test_nba_500x_is_reachable_with_safe_rungs(self):
        pool = pool_of("NBA")
        self.assertIsNone(a.greedy(pool, 500))
        gross, legs = a.max_gross(pool)
        self.assertGreaterEqual(gross, 500)
        self.assertEqual(len({x[2] for x in legs}), len(legs))
        self.assertLessEqual(max(sum(x[3] == g for x in legs) for g in range(8)), 3)

    def test_nhl_1000x_is_reachable_gross_and_net(self):
        pool = pool_of("NHL")
        self.assertIsNone(a.greedy(pool, 1000))
        self.assertGreaterEqual(a.net_profit_fee(a.max_gross(pool)[0]), 1000)

    def test_nba_1000x_is_truly_unreachable(self):
        self.assertLess(a.max_gross(pool_of("NBA"))[0], 1000)

    def test_capping_top_players_creates_feasibility(self):
        pool = pool_of("NHL")
        self.assertIsNotNone(a.greedy(pool, 1000, capped=set(range(4))))

    def test_search_beats_greedy_route(self):
        pool = pool_of("NFL")
        best = a.metrics(a.best_route(pool, 250, 0.05), 0.05)
        base = a.metrics(a.greedy(pool, 250), 0.05)
        self.assertGreaterEqual(best["gross"], 250)
        self.assertGreater(best["ev_pen"], base["ev_pen"] + 0.1)
        self.assertLess(best["n_legs"], base["n_legs"])

    def test_search_matches_brute_force(self):
        pool = a.build_pool("X", {"games": 3, "p_high": 0.8, "p_low": 0.6})
        ok = []
        for n in range(1, 10):
            for sub in combinations(pool, n):
                if max(sum(x[3] == g for x in sub) for g in range(3)) <= 3:
                    m = a.metrics(sub, 0.05)
                    if m["gross"] >= 8:
                        ok.append(m["ev_pen"])
        found = a.metrics(a.best_route(pool, 8, 0.05, width=0.0001), 0.05)
        self.assertAlmostEqual(found["ev_pen"], max(ok), places=9)

    def test_penalised_routes_breach_fill_floor(self):
        pool = pool_of("NHL")
        m = a.metrics(a.greedy(pool, 500), 0.04)
        self.assertLess(m["fill_fair_pen"], a.FILL_FLOOR)
        self.assertEqual(RESULTS["summary"]["cells_below_fill_floor_penalised"], 11)

    def test_penalty_sign_flips_conclusion(self):
        ev = a.penalty_sign(SAVED)
        self.assertGreater(ev["-0.05"], 0)
        self.assertLess(ev["0.05"], ev["0.0"])

    def test_nan_stake_and_side_case_bypass_guards(self):
        probes = a.probe_guards()
        self.assertTrue(probes["nan_stake_puts_capped_player_on_slip"])
        self.assertTrue(probes["lowercase_yes_without_PROT_accepted"])
        self.assertFalse(probes["uppercase_yes_without_PROT_accepted"])

    def test_exact_power_is_below_nominal_for_half(self):
        power = a.poisson_power((2.801585 / (2 * (1 - 0.5 ** 0.5))) ** 2, 0.5)
        self.assertTrue(0.70 < power < 0.78)

    def test_saved_results_are_current_and_deterministic(self):
        for name, digest in RESULTS["target_sha256"].items():
            self.assertEqual(a.hashlib.sha256((a.TARGET / name).read_bytes()).hexdigest(), digest)
        pool = pool_of("NBA")
        self.assertEqual(a.best_route(pool, 100, 0.03), a.best_route(pool, 100, 0.03))


if __name__ == "__main__":
    unittest.main()
