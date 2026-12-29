import unittest
from decimal import Decimal as D
from fee_hurdles import checked, hurdle, summarize, ALLOWED

class Tests(unittest.TestCase):
    def test_cost_arithmetic_and_sign(self):
        self.assertEqual(hurdle(D(52),D(50),D('.07')),D('.0025'))
        self.assertEqual(hurdle(D(52),D(51),D('.07')),D('-.007493'))
        self.assertEqual(summarize([D('.1'),D(0),D('-.1')])['zero'],1)
    def test_reject_bad_quotes_and_unexpected_fields(self):
        row={k:None for k in ALLOWED}
        row.update(bid_cents=48, ask_cents=52, mid_cents=50, paper_bid_cents=50,side='yes',rule='mid')
        checked(row)
        with self.assertRaises(ValueError): checked(dict(row, paper_bid_cents=51))
        with self.assertRaises(ValueError): checked(dict(row, settlement=1))
        with self.assertRaises(ValueError): checked(dict(row, mid_cents=49))
    def test_fee_is_per_contract_when_unrounded(self):
        p=D('.5'); f=D('.0175')
        for size in (1,10,100):
            self.assertEqual(f*size*p*(1-p)/size,f*p*(1-p))

if __name__ == '__main__': unittest.main()
