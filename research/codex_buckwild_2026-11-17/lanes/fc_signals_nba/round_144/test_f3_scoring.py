import itertools
import math
import unittest

import numpy as np
from f3_scoring import by_adjust, fee, score, sign_flip_p


class ScorerTests(unittest.TestCase):
    def setUp(self):
        # Fabricated games, including a low-price loss and a high-price win.
        self.rows = [
            {"game_id": "synthetic-a", "outcome": 0, "bid": .10, "ask": .20, "opposite_ask": .90},
            {"game_id": "synthetic-b", "outcome": 1, "bid": .70, "ask": .80, "opposite_ask": .30},
        ]

    def test_hand_computed_direction_and_scores(self):
        out = score(self.rows)
        follow, fade = out["directions"]["follow"], out["directions"]["fade"]
        # Cost-weighted, not an average of contract returns.
        self.assertAlmostEqual(follow["net_per_contract"], -.0112)
        self.assertAlmostEqual(follow["roi_on_ask"], -.0224)
        self.assertAlmostEqual(fade["net_per_contract"], -.1105)
        self.assertAlmostEqual(fade["roi_on_ask"], -.221 / 1.20)
        expected_mid_ll = (-math.log(1 - .15) - math.log(.75)) / 2
        expected_follow_ll = (-math.log(1 - .18) - math.log(.78)) / 2
        self.assertAlmostEqual(follow["ll_mid"], expected_mid_ll)
        self.assertAlmostEqual(follow["ll_model"], expected_follow_ll)
        self.assertEqual(out["tests_run"], 4)
        self.assertEqual(out["global_family_size"], None)

    def test_ratio_interval_resamples_cost_with_net(self):
        # Exhaustively enumerate the 2^2 ordered game-resamples independently.
        net = [-.2 - .07 * .2 * .8, 1 - .8 - .07 * .8 * .2]
        cost = [.2, .8]
        enumerated = [sum(net[i] for i in draw) / sum(cost[i] for i in draw)
                      for draw in itertools.product(range(2), repeat=2)]
        # Replicate each equally likely draw 500 times to match the 2,000-draw
        # empirical percentile convention; four-point interpolation is different.
        want = np.percentile(np.repeat(enumerated, 500), [2.5, 97.5])
        got = score(self.rows, bootstrap_draws=2000)["directions"]["follow"]["roi_ci"]
        np.testing.assert_allclose(got, want, atol=1e-12)
        stress_net = [-.21 - .07 * .21 * .79, 1 - .81 - .07 * .81 * .19]
        stress_cost = [.21, .81]
        enumerated_stress = [sum(stress_net[i] for i in draw) / sum(stress_cost[i] for i in draw)
                             for draw in itertools.product(range(2), repeat=2)]
        np.testing.assert_allclose(score(self.rows)["directions"]["follow"]["stress_roi_ci"],
                                   np.percentile(np.repeat(enumerated_stress, 500), [2.5, 97.5]), atol=1e-12)

    def test_by_including_monotonic_adjustment(self):
        np.testing.assert_allclose(by_adjust([.01, .04, .03, .002]),
                                   [1/24, 1/12, 1/12, 1/60])

    def test_sign_flips_enumerated_and_plus_one(self):
        class FixedSigns:
            def integers(self, low, high, size):
                self.assertion = size
                return np.array([[0, 0], [0, 1], [1, 0], [1, 1]])
        rng = FixedSigns()
        # Four sign patterns, two as extreme as the observed sum, plus-one correction.
        self.assertAlmostEqual(sign_flip_p([1, 2], rng, 4), 3/5)
        self.assertEqual(rng.assertion, (4, 2))

    def test_stress_exclusion_and_invalid_inputs(self):
        rows = [dict(r) for r in self.rows]
        rows[0]["ask"] = .995
        result = score(rows)["directions"]["follow"]
        self.assertEqual((result["stress_n"], result["stress_excluded"]), (1, 1))
        self.assertAlmostEqual(result["stress_roi"], (1 - .81 - fee(.81)) / .81)
        rows[1]["game_id"] = rows[0]["game_id"]
        with self.assertRaises(ValueError):
            score(rows)
        with self.assertRaises(ValueError):
            score([self.rows[0]])
        bad = [dict(r) for r in self.rows]
        bad[0]["outcome"] = .5
        with self.assertRaises(ValueError):
            score(bad)


if __name__ == "__main__":
    unittest.main()
