import math
import unittest
from joint_bounds import evaluate


class BoundsTests(unittest.TestCase):
    def test_identical_and_disjoint_failures(self):
        # Ten equally likely states, 40 legs; each fails in exactly one state.
        # Aligned failures yield 90% all-win; cyclic disjoint failures yield 0%.
        for failures, expected in [([0] * 40, .9), ([i % 10 for i in range(40)], 0)]:
            marginal = [sum(state != failed for state in range(10))/10 for failed in failures]
            actual = sum(all(state != failed for failed in failures) for state in range(10))/10
            out = evaluate(marginal, 1000)
            self.assertAlmostEqual(actual, expected)
            self.assertGreaterEqual(actual, out['lower_joint'])
            self.assertLessEqual(actual, out['upper_joint'])
            self.assertAlmostEqual(out['independent_joint_scenario'], .9**40)

    def test_strict_threshold_and_added_fee(self):
        self.assertEqual(evaluate([.5], 2)['classification'], 'positive impossible from marginals')
        self.assertEqual(evaluate([.6], 2)['classification'], 'positive for all joint distributions')
        self.assertEqual(evaluate([.6], 2, 1.2)['classification'], 'positive impossible from marginals')
        self.assertAlmostEqual(evaluate([.6], 2, 1.2)['independent_net_scenario'], 0)

    def test_bounds_with_dependence_uncertainty(self):
        d = evaluate([.8, .8], 2)
        self.assertAlmostEqual(d['lower_joint'], .6)
        self.assertAlmostEqual(d['upper_joint'], .8)
        self.assertEqual(d['classification'], 'positive for all joint distributions')
        d = evaluate([.8, .8], 1.5)
        self.assertEqual(d['classification'], 'possible but not assured from marginals')

    def test_zero_and_one(self):
        self.assertEqual(evaluate([1, 1], 1000)['lower_joint'], 1)
        self.assertEqual(evaluate([1, 0], 1000)['upper_joint'], 0)

    def test_invalid_inputs(self):
        for p, r, c in [([], 2, 1), ([1.01], 2, 1), ([-.1], 2, 1),
                        ([float('nan')], 2, 1), ([True], 2, 1), ([.5], math.inf, 1),
                        ([.5], 0, 1), ([.5], 2, 0)]:
            with self.subTest(p=p, r=r, c=c), self.assertRaises(ValueError):
                evaluate(p, r, c)


if __name__ == '__main__':
    unittest.main()
