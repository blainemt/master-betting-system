import unittest

from clock_ignore import p_ignore, _prior


class ClockIgnoreTests(unittest.TestCase):
    def test_prior_rejects_impossible_achieved_fixture(self):
        with self.assertRaises(ValueError):
            _prior.p_ignore([1.0], 1, 1)
        self.assertEqual(p_ignore([1.0], 1, 1), 1.0)
        self.assertEqual(p_ignore([0.1, 0.2, 0.3, 0.4], 4, 2), 1.0)

    def test_achieved_with_nonzero_support(self):
        self.assertEqual(p_ignore([0.1, 0.2, 0.3, 0.4], 2, 2), 1.0)
        self.assertEqual(p_ignore([0.1, 0.2, 0.3, 0.4], 3, 2), 1.0)

    def test_unachieved_retains_frozen_formula(self):
        pmf = [0.1, 0.2, 0.3, 0.4]
        self.assertAlmostEqual(p_ignore(pmf, 1, 2), 0.7 / 0.9)
        self.assertAlmostEqual(p_ignore(pmf, 0, 2), 0.7)
        self.assertEqual(p_ignore(pmf, 1, 8), 0.0)

    def test_unachieved_zero_denominator_still_rejected(self):
        with self.assertRaises(ValueError):
            p_ignore([1.0], 1, 2)

    def test_achieved_branch_rejects_invalid_pmf(self):
        for pmf in ([], [0.2, 0.2], [-0.1, 1.1], [float('nan')], [True], 'bad'):
            with self.subTest(pmf=pmf), self.assertRaises(ValueError):
                p_ignore(pmf, 2, 1)

    def test_bad_counts_rejected_on_both_paths(self):
        for current, threshold in ((True, 1), (-1, 1), (1, 0), (1, True), (1.0, 1)):
            with self.subTest(current=current, threshold=threshold), self.assertRaises(ValueError):
                p_ignore([1.0], current, threshold)

    def test_input_unchanged(self):
        pmf = [0.1, 0.2, 0.3, 0.4]
        before = pmf[:]
        p_ignore(pmf, 4, 2)
        p_ignore(pmf, 1, 2)
        self.assertEqual(pmf, before)


if __name__ == '__main__':
    unittest.main()
