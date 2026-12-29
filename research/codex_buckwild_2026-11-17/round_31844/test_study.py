import unittest
import sys
from pathlib import Path
from scipy.special import ndtr

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from study import (
    bivariate_normal_cdf,
    bootstrap_delta,
    binary_losses,
    fit_parameters,
    holm,
    probabilities,
    season_positions,
)


class StudyTests(unittest.TestCase):
    def test_fit_recovers_synthetic_covariance(self):
        train = pd.DataFrame({
            "home_score": [11, 12, 13, 14, 15, 17],
            "away_score": [8, 10, 9, 12, 11, 13],
            "implied_home": [10, 10, 10, 10, 10, 10],
            "implied_away": [8, 8, 8, 8, 8, 8],
        })
        p = fit_parameters(train)
        self.assertAlmostEqual(p["bias_home"], 22.0 / 6.0)
        self.assertAlmostEqual(p["bias_away"], 2.5)
        self.assertGreater(p["cov_home_away"], 0)

    def test_zero_correlation_cdf_is_product(self):
        a = np.array([-1.0, 0.0, 1.0])
        b = np.array([0.5, -0.2, 0.9])
        got = bivariate_normal_cdf(a, b, 0.0)
        expected = ndtr(a) * ndtr(b)
        np.testing.assert_allclose(got, expected, atol=2e-8)

    def test_centered_bivariate_cdf_matches_closed_form(self):
        rho = 0.6
        got = bivariate_normal_cdf(np.array([0.0]), np.array([0.0]), rho)[0]
        expected = 0.25 + np.arcsin(rho) / (2 * np.pi)
        self.assertAlmostEqual(got, expected, places=8)

    def test_zero_covariance_candidate_equals_independent(self):
        params = {"bias_home": 0.0, "bias_away": 0.0, "var_home": 100.0, "var_away": 144.0, "cov_home_away": 0.0, "corr_home_away": 0.0}
        frame = pd.DataFrame({"implied_home": [70.0, 72.5], "implied_away": [68.5, 70.0]})
        independent, candidate = probabilities(frame, params)
        np.testing.assert_allclose(candidate, independent, atol=2e-8)

    def test_binary_losses_and_bootstrap_are_finite(self):
        p = np.array([0.2, 0.8, 0.5, 0.9])
        y = np.array([0.0, 1.0, 0.0, 0.0])
        brier, ll = binary_losses(p, y)
        self.assertTrue(np.isfinite(brier).all())
        self.assertTrue(np.isfinite(ll).all())
        result = bootstrap_delta(brier - 0.1, seed=3, draws=500)
        self.assertEqual(len(result["ci95"]), 2)
        self.assertGreaterEqual(result["p_unadjusted"], 0)
        self.assertLessEqual(result["p_unadjusted"], 1)

    def test_holm_is_monotone_in_sorted_order(self):
        adjusted = holm([0.01, 0.04, 0.02])
        self.assertEqual(adjusted, [0.03, 0.04, 0.04])

    def test_season_positions_ignore_dataframe_index_labels(self):
        frame = pd.DataFrame({"season": [2025, 2026, 2025]}, index=[100, 200, 300])
        positions = season_positions(frame)
        self.assertEqual([season for season, _ in positions], [2025, 2026])
        np.testing.assert_array_equal(positions[0][1], [0, 2])
        np.testing.assert_array_equal(positions[1][1], [1])

    def test_probability_rejects_singular_correlation(self):
        params = {"bias_home": 0.0, "bias_away": 0.0, "var_home": 100.0, "var_away": 100.0, "cov_home_away": 100.0, "corr_home_away": 1.0}
        frame = pd.DataFrame({"implied_home": [70.0], "implied_away": [70.0]})
        with self.assertRaises(ValueError):
            probabilities(frame, params)


if __name__ == "__main__":
    unittest.main()
