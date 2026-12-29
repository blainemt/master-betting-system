import unittest
from decimal import Decimal as D
from fixture_drill import pair, fee, adjust_two


class ArithmeticFixtureTests(unittest.TestCase):
    def test_three_nested_states(self):
        for winner, spread, a, b in [(0, 0, 1, 1), (1, 0, 2, 0), (1, 1, 1, 1)]:
            self.assertEqual(pair(winner, spread, ['.4', '.5'], 'A')[0], D(a))
            self.assertEqual(pair(winner, spread, ['.4', '.5'], 'B')[0], D(b))

    def test_cost_stress_and_rounding(self):
        _, cost, profit, roi = pair(1, 0, ['.4', '.5'], 'A')
        self.assertEqual(cost, D('.9343'))
        self.assertEqual(profit, D('1.0657'))
        self.assertEqual(roi, D('1.0657')/D('.9343'))
        self.assertEqual(pair(1, 0, ['.4', '.5'], 'A', '.01')[1], D('.954426'))
        self.assertEqual(pair(1, 0, ['.4', '.5'], 'A', rounded=True)[1], D('.94'))
        self.assertEqual(fee(1), D('0'))

    def test_rejects_and_boundary(self):
        self.assertIsNone(pair(None, 0, ['.4', '.5'], 'A'))
        with self.assertRaises(ValueError): pair(0, 1, ['.4', '.5'], 'A')
        with self.assertRaises(ValueError): pair(1, 0, ['.4', '.995'], 'A', '.01')
        with self.assertRaises(ValueError): pair(True, 0, ['.4', '.5'], 'A')
        self.assertEqual(pair(1, 0, ['.4', '.99'], 'A', '.01')[1], D('1.426933'))

    def test_two_slot_adjustment(self):
        bh, by = adjust_two([.01, 1.0])
        self.assertEqual(bh, [.02, 1.0])
        self.assertEqual(by, [.03, 1.0])
        bh, by = adjust_two([.04, .01])
        self.assertEqual(bh, [.04, .02])
        self.assertEqual(by, [.06, .03])


if __name__ == '__main__':
    unittest.main()
