import unittest
from decimal import Decimal as D
from price_hurdle import calc, analyze


class HurdleTests(unittest.TestCase):
    def test_fee_and_cent_stress(self):
        h, gap, stress = calc(45, 55, 49)
        self.assertEqual(h, D('0.507493'))
        self.assertEqual(gap, D('0.042507'))
        self.assertEqual(stress, D('0.5175'))

    def test_midpoint_and_ask_restriction(self):
        self.assertIsNone(calc(49, 51, 50)[2])
        self.assertIsNone(calc(49, 50, 49)[2])
        with self.assertRaises(ValueError):
            calc(49, 50, 50)

    def test_duplicate_price_labels_are_not_unique_orders(self):
        base = {'game':'g', 'ticker':'t', 'side':'yes', 'depth_bucket':'large', 'own_size':100,
                'bid_cents':45, 'ask_cents':49, 'paper_bid_cents':46, 'mid_cents':47}
        x = dict(base, rule='mid-1')
        y = dict(base, rule='bid+1')
        result = analyze([x, y])
        self.assertEqual(result['repeated_same_price_labels'], 1)
        self.assertEqual(result['distinct_game_ids'], 1)
        with self.assertRaises(ValueError):
            analyze([x, x])

if __name__ == '__main__':
    unittest.main()
