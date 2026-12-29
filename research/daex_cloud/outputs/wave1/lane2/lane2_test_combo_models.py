#!/usr/bin/env python3
"""Focused checks for the Lane 2 illustrative probability and ranking tools."""

import unittest

from lane2_combo_insurance import combo_probabilities
from lane2_weakest_leg import SAMPLE_LEGS, build_rows, weakness_score


class ComboProbabilityTests(unittest.TestCase):
    def test_no_protection_matches_product_probability(self):
        p_all, p_insured = combo_probabilities(4, 0.8, 0)
        self.assertAlmostEqual(p_all, 0.8**4)
        self.assertAlmostEqual(p_insured, p_all)

    def test_independent_protection_adds_exactly_one_protected_miss(self):
        p_all, p_insured = combo_probabilities(4, 0.8, 2)
        self.assertAlmostEqual(p_insured - p_all, 2 * (0.8**3) * 0.2)

    def test_correlation_is_positive_and_insurance_does_not_reduce_survival(self):
        p_all, p_insured = combo_probabilities(
            5, 0.8, 2, rho=0.1, correlated_legs=4, correlated_protected=2
        )
        independent_all, independent_insured = combo_probabilities(5, 0.8, 2)
        self.assertGreater(p_all, independent_all)
        self.assertGreaterEqual(p_insured, p_all)
        self.assertGreaterEqual(p_insured, independent_insured)

    def test_invalid_protection_count_is_rejected(self):
        with self.assertRaises(ValueError):
            combo_probabilities(3, 0.8, 4)


class WeakestLegTests(unittest.TestCase):
    def test_synthetic_low_probability_leg_ranks_weakest(self):
        weakest = max(SAMPLE_LEGS, key=weakness_score)
        self.assertEqual(weakest["leg"], "E")

    def test_removal_and_replacement_raise_independent_model_survival(self):
        rows = build_rows()
        baseline = float(rows[0]["model_survival_independence"])
        removed = float(rows[3]["model_survival_independence"])
        replaced = float(rows[6]["model_survival_independence"])
        self.assertGreater(removed, baseline)
        self.assertGreater(replaced, baseline)

    def test_observed_median_fails_fill_floor(self):
        rows = build_rows()
        self.assertEqual(rows[0]["haircut_scenario"], "dec26_observed_median")
        self.assertEqual(rows[0]["passes_60pct_fill_floor"], "false")


if __name__ == "__main__":
    unittest.main()
