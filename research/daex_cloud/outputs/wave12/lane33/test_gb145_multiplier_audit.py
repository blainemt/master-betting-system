import itertools
import json
import math
import unittest
from pathlib import Path

import gb145_multiplier_audit as a


class Math(unittest.TestCase):
    def test_gross_is_product_of_inverse_quotes(self):
        self.assertAlmostEqual(a.gross_multiplier([0.5, 0.25]), 8.0)

    def test_fee_applies_to_profit_only(self):
        self.assertAlmostEqual(a.net_return(100, 0.07), 93.07)
        self.assertEqual(a.net_return(1, 0.07), 1)
        self.assertEqual(a.net_return(100, 0), 100)

    def test_gross_needed_inverts_net(self):
        for target in a.LADDERS:
            self.assertAlmostEqual(a.net_return(a.gross_needed_for_net(target)), target)

    def test_independent_joint_matches_enumeration(self):
        probs = [0.7, 0.8, 0.9]
        total = 0.0
        for outcome in itertools.product((0, 1), repeat=3):
            weight = math.prod(p if hit else 1 - p for p, hit in zip(probs, outcome))
            total += weight if all(outcome) else 0
        self.assertAlmostEqual(a.joint_independent(probs), total)

    def test_penalty_counts_same_game_pairs(self):
        self.assertEqual(a.same_game_pairs(["x", "x", "x", "y", "y", "z"]), 4)
        self.assertAlmostEqual(a.joint_penalised([0.5] * 3, ["g", "g", "g"], 0.1),
                               0.125 * 0.9 ** 3)
        self.assertAlmostEqual(a.joint_penalised([0.5] * 2, ["g", "h"], 0.1), 0.25)

    def test_fair_quote_ev_identity(self):
        for n in (5, 20, 30):
            probs = [0.77] * n
            p = a.joint_independent(probs)
            ev = a.expected_value(p, a.gross_multiplier(probs), 0.07)
            self.assertAlmostEqual(ev, -0.07 * (1 - p))

    def test_invalid_inputs_rejected(self):
        for quotes in ([], [0], [1], [float("nan")], [True]):
            with self.assertRaises(a.AuditError):
                a.gross_multiplier(quotes)
        with self.assertRaises(a.AuditError):
            a.net_return(10, 1.0)

    def test_poisson_sample_size(self):
        self.assertAlmostEqual(a.expected_hits_needed(0.5), 22.87, places=2)


class Routing(unittest.TestCase):
    def test_non_core_sport_rejected(self):
        for sport in ("SOCCER", "TENNIS", "UFC"):
            leg = dict(a.make_pool("NBA")[0], sport=sport)
            with self.assertRaises(a.AuditError):
                a.check_leg(leg)

    def test_dates_after_cutoff_rejected(self):
        leg = a.make_pool("NBA")[0]
        a.check_leg(leg)
        for day in ("2026-12-27", "2026-12-28", "2027-02-25"):
            with self.assertRaises(a.AuditError):
                a.check_leg(dict(leg, date=day))

    def test_prot_and_protected_picks_mandatory(self):
        pool = a.make_pool("NFL")
        with self.assertRaises(a.AuditError):
            a.check_leg(dict(pool[0], market="SYN-x"))
        with self.assertRaises(a.AuditError):
            a.route(pool, ladder=100, protected_picks=False)

    def test_dollar_stake_must_be_positive_number(self):
        for stake in (0, -1, True, "1u"):
            with self.assertRaises(a.AuditError):
                a.route(a.make_pool("NFL"), ladder=100, stake=stake)

    def test_dabble_is_exactly_16(self):
        pool = a.make_pool("MLB")
        self.assertEqual(len(a.route(pool, n_legs=16, platform="dabble")["legs"]), 16)
        for n in (15, 17):
            with self.assertRaises(a.AuditError):
                a.route(pool, n_legs=n, platform="dabble")

    def test_cap_switches_player_and_never_tightens(self):
        pool = a.make_pool("NFL")
        base = a.route(pool, ladder=250)
        top = base["legs"][0]["player"]
        swapped = a.route(pool, ladder=250, ledger={top: a.CAP_USD})
        self.assertNotIn(top, [x["player"] for x in swapped["legs"]])
        self.assertEqual({x["rung"] for x in swapped["legs"]}, {"safe"})
        self.assertEqual(swapped["skipped_capped"], [top])
        self.assertGreaterEqual(a.gross_multiplier([x["quote"] for x in swapped["legs"]]), 250)

    def test_all_capped_places_nothing(self):
        pool = a.make_pool("NFL")
        ledger = {x["player"]: a.CAP_USD for x in pool}
        self.assertIsNone(a.route(pool, ladder=100, ledger=ledger))

    def test_ladder_reached_minimally_within_game_limit(self):
        for sport in a.SPORTS:
            result = a.route(a.make_pool(sport), ladder=100)
            quotes = [x["quote"] for x in result["legs"]]
            self.assertGreaterEqual(a.gross_multiplier(quotes), 100)
            self.assertLess(a.gross_multiplier(quotes[:-1]), 100)
            games = [x["game"] for x in result["legs"]]
            self.assertLessEqual(max(games.count(g) for g in games), a.MAX_PER_GAME)


class Summary(unittest.TestCase):
    def test_identical_inputs_give_identical_results_across_sports(self):
        self.assertTrue(a.build_summary()["identical_input_control_all_equal"])

    def test_saved_summary_matches_and_is_labelled_synthetic(self):
        saved = json.loads(Path(a.__file__).with_name("results_summary.json").read_text())
        self.assertEqual(saved, json.loads(json.dumps(a.build_summary())))
        self.assertTrue(saved["label"].startswith("SYNTHETIC"))
        self.assertEqual(set(saved["sports"]), set(a.SPORTS))


if __name__ == "__main__":
    unittest.main()
