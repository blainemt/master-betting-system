import unittest
from fractions import Fraction
from sign_resolution import adjusted, exact_two_sided


class ResolutionTests(unittest.TestCase):
    def test_all_positive_extremes(self):
        self.assertEqual(exact_two_sided([1] * 5), Fraction(1, 16))
        self.assertEqual(exact_two_sided([1]), 1)

    def test_zeros_and_cancelled_observed(self):
        self.assertEqual(exact_two_sided([1, 0, 0]), 1)
        self.assertEqual(exact_two_sided([1, -1]), 1)

    def test_ties_are_counted(self):
        self.assertEqual(exact_two_sided([1, 1, 2]), Fraction(1, 4))
        self.assertEqual(exact_two_sided([1, 1, -2]), 1)

    def test_correction_four_equal_and_unequal(self):
        bh, by = adjusted([Fraction(1, 16)] * 4)
        self.assertEqual(bh, [Fraction(1, 16)] * 4)
        self.assertEqual(by, [Fraction(25, 192)] * 4)
        bh, by = adjusted([Fraction(1, 16), 1, 1, 1])
        self.assertEqual(bh[0], Fraction(1, 4))
        self.assertEqual(by[0], Fraction(25, 48))

    def test_invalid_values(self):
        with self.assertRaises(ValueError): exact_two_sided([])
        with self.assertRaises(ValueError): adjusted([])
        with self.assertRaises(ValueError): adjusted([-1, 1])


if __name__ == '__main__':
    unittest.main()
