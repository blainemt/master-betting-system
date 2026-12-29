#!/usr/bin/env python3
"""Focused checks for the synthetic tail engine and side-flip gates."""

import unittest

from lane3_nba_ceiling_risk import (
    Shock,
    negative_binomial_tail,
    scenario_tail_probability,
)
from lane3_side_flip_rule import YesAlternative, classify_leg


class TailModelTests(unittest.TestCase):
    def test_nb_tail_matches_closed_form_at_first_count_and_decreases(self):
        mean, dispersion = 4.0, 0.5
        expected = 1.0 - (1.0 + dispersion * mean) ** (-1.0 / dispersion)
        self.assertAlmostEqual(negative_binomial_tail(1, mean, dispersion), expected)
        self.assertGreater(negative_binomial_tail(8, mean, dispersion), 0.0)
        self.assertLess(
            negative_binomial_tail(8, mean, dispersion),
            negative_binomial_tail(4, mean, dispersion),
        )

    def test_overtime_shock_increases_upper_tail(self):
        baseline = scenario_tail_probability(
            12, 30, 0.2, 1.0, 0.5, shocks=()
        )
        overtime = scenario_tail_probability(
            12, 30, 0.2, 1.0, 0.5, shocks=(Shock("overtime", 1.0, minutes_add=5),)
        )
        self.assertGreater(overtime, baseline)


class SideFlipTests(unittest.TestCase):
    def test_mid_rung_flips_to_eligible_lower_yes(self):
        decision = classify_leg(
            active_rotation_scorer_or_shooter=True,
            expected_mean=8,
            no_threshold=10,
            no_price=0.4,
            no_bust_probability=0.4,
            yes_alternatives=(YesAlternative(5, 0.84, 0.90),),
        )
        self.assertEqual(decision.action, "flip_to_lower_yes_alt")
        self.assertEqual(decision.yes_alternative.threshold, 5)

    def test_no_is_retained_only_inside_extreme_risk_and_edge_gates(self):
        decision = classify_leg(
            active_rotation_scorer_or_shooter=True,
            expected_mean=8,
            no_threshold=24,
            no_price=0.94,
            no_bust_probability=0.01,
        )
        self.assertEqual(decision.action, "retain_extreme_no")

        rejected = classify_leg(
            active_rotation_scorer_or_shooter=True,
            expected_mean=8,
            no_threshold=24,
            no_price=0.98,
            no_bust_probability=0.01,
        )
        self.assertEqual(rejected.action, "pass")


if __name__ == "__main__":
    unittest.main()
