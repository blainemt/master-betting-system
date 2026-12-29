import math
import unittest
from sign_resolution import exact_two_sided, improvement


class SyntheticResolutionTests(unittest.TestCase):
    def test_exact_resolution(self):
        self.assertEqual(exact_two_sided([1]), 1)
        self.assertEqual(exact_two_sided([1, 2, 3, 4, 5]), 0.0625)
        self.assertEqual(exact_two_sided([1, 2, 3, 4, 5, 6]), 0.03125)

    def test_ties_and_zeros_make_floor_larger(self):
        self.assertEqual(exact_two_sided([1, 0, 0, 0, 0]), 1)
        self.assertEqual(exact_two_sided([1, -1]), 1)

    def test_yes_no_midpoint_log_loss_is_identical(self):
        for p in (.12, .42, .63, .87):
            for mid in (.2, .5, .8):
                for y in (0, 1):
                    self.assertAlmostEqual(improvement(p, mid, y),
                                           improvement(1-p, 1-mid, 1-y))

    def test_noncomplementary_asks_break_identity(self):
        yes = improvement(.6, .55, 1)
        no = improvement(.4, .48, 0)
        self.assertNotAlmostEqual(yes, no)

    def test_invalid(self):
        for values in ([], [math.nan], [math.inf], [1]*21):
            with self.assertRaises(ValueError):
                exact_two_sided(values)


if __name__ == '__main__':
    unittest.main()
