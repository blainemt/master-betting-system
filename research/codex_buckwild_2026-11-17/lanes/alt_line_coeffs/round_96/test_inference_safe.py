import sys
import unittest
from pathlib import Path

import numpy as np
from inference_safe import bootstrap, guarded_pvalues

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'round_94'))
from test_interactions import example


class GuardTests(unittest.TestCase):
    def test_existing_false_certainty_is_rejected(self):
        point = np.full((2, 2), .01)
        sample = np.broadcast_to(point, (100, 2, 2)).copy()
        old_raw = (1 + (np.abs(sample-point) >= np.abs(point)).sum(axis=0)) / 101
        np.testing.assert_allclose(old_raw, 1/101)
        with self.assertRaisesRegex(ValueError, 'nonvarying'):
            guarded_pvalues(point, sample)

    def test_zero_and_partial_degeneracy_rejected(self):
        with self.assertRaisesRegex(ValueError, 'nonvarying'):
            guarded_pvalues(np.zeros((2, 2)), np.zeros((100, 2, 2)))
        sample = np.random.default_rng(4).normal(size=(100, 2, 2))
        sample[:, 0, 0] = 4.
        with self.assertRaisesRegex(ValueError, 'nonvarying'):
            guarded_pvalues(np.ones((2, 2)), sample)

    def test_positive_negative_and_zero_points_and_holm(self):
        point = np.array([[.1, -.1], [0., .2]])
        sample = np.tile(point, (100, 1, 1))
        # Known centered magnitudes: 10, 10, 100, and 20 exceedances.
        for i in range(100):
            sample[i] += np.array([[.2 if i < 10 else .001,
                                   .2 if i < 10 else .001],
                                  [.001 * (i + 1), .3 if i < 20 else .001]])
        out = guarded_pvalues(point, sample)
        np.testing.assert_allclose(out, [[44/101, 44/101], [1., 44/101]])
        self.assertTrue(np.all((out >= 0) & (out <= 1)))
        np.testing.assert_array_equal(out, guarded_pvalues(point.copy(), sample.copy()))

    def test_invalid_inputs_rejected(self):
        point = np.ones((2, 2))
        sample = np.random.default_rng(4).normal(size=(100, 2, 2))
        for bad in (np.nan, np.inf, -np.inf):
            bad_sample = sample.copy()
            bad_sample[0, 0, 0] = bad
            with self.assertRaises(ValueError):
                guarded_pvalues(point, bad_sample)
        with self.assertRaises(ValueError):
            guarded_pvalues(point, sample[:1])
        with self.assertRaises(ValueError):
            guarded_pvalues(np.zeros(4), sample)

    def test_integrated_synthetic_bootstrap(self):
        result = bootstrap(example(), draws=100, seed=19)
        self.assertEqual(result['attempted'], 100)
        self.assertEqual(result['p_holm_primary'].shape, (2, 2))
        self.assertTrue(np.isfinite(result['ci95']).all())


if __name__ == '__main__':
    unittest.main()
