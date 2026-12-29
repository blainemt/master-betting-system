"""Synthetic-only R136 arithmetic reference. No file/network/argument inputs.

Not a real-data grader: it does not verify chronology, settlement rules,
independence, cohort release, valid tests or eligibility for promotion.
"""
import math
import random
import unittest


def fee(ask):
    if not 0 <= ask <= 1:
        raise ValueError('price outside [0,1]')
    return 0.07 * ask * (1 - ask)


def forecast(ticker1, bid1, ask1, ticker2, bid2, ask2):
    if ticker1 == ticker2:
        raise ValueError('duplicate ticker')
    if not (0 < bid1 <= ask1 < 1 and 0 < bid2 <= ask2 < 1):
        raise ValueError('invalid quotes')
    ordered = sorted([(ticker1, bid1, ask1), (ticker2, bid2, ask2)],
                     key=lambda x: (-x[2], x[0]))
    favorite, underdog = ordered
    a, b = favorite[2], underdog[2]
    m = a + b - 1
    if not (0.40 <= a <= 0.95 and 0.05 <= b <= 0.95 and -1e-12 <= m <= 0.20 + 1e-12):
        raise ValueError('outside fixed R136 filter')
    # Tiny tolerance above is purely to represent exact cent boundaries in binary floats.
    if abs(m) < 1e-12:
        m = 0.0
    p0 = a / (a + b)
    logit = math.log(p0 / (1 - p0))
    logistic = lambda x: 1 / (1 + math.exp(-x))
    return favorite[0], underdog[0], a, b, p0, logistic(logit + 0.5*m), logistic(logit - 0.5*m)


def selection(p, a, b, stress=0.0):
    if stress < 0:
        raise ValueError('negative stress')
    choices = []
    for name, probability, price in [('favorite', p, a), ('underdog', 1-p, b)]:
        price += stress
        if price <= 1:
            surplus = probability - price - fee(price)
            if surplus > 0:
                choices.append((surplus, name == 'favorite', name, price))
    return max(choices)[2:] if choices else None


def losses(p, y):
    if type(y) is not int or y not in (0, 1):
        raise ValueError('binary settlement required; voids need native rules')
    if not 0 < p < 1:
        raise ValueError('invalid forecast')
    return -(y * math.log(p) + (1-y) * math.log1p(-p)), (p-y)**2


def roi(settlements_and_costs):
    if not settlements_and_costs:
        return None
    return sum(y-c for y, c in settlements_and_costs) / sum(c for _, c in settlements_and_costs)


def resample_indices(dates, seed, mode):
    """Draw same count of games or same count of date blocks with replacement."""
    rng = random.Random(seed)
    if not dates:
        raise ValueError('empty sample')
    if mode == 'game':
        return [rng.randrange(len(dates)) for _ in dates]
    if mode == 'date':
        blocks = {}
        for i, d in enumerate(dates):
            blocks.setdefault(d, []).append(i)
        keys = list(blocks)
        return [i for _ in keys for i in blocks[rng.choice(keys)]]
    raise ValueError('unknown cluster mode')


class SyntheticTests(unittest.TestCase):
    def test_identity_ties_and_prices(self):
        self.assertEqual(forecast('Z', .49, .5, 'A', .48, .5)[:2], ('A', 'Z'))
        self.assertEqual(forecast('X', .59, .6, 'Y', .44, .45)[:2], ('X', 'Y'))
        for args in [('X', .6, .5, 'Y', .4, .5), ('X', .4, .5, 'X', .4, .5),
                     ('X', .4, .49, 'Y', .4, .49)]:
            with self.assertRaises(ValueError): forecast(*args)

    def test_challengers_fees_and_selection(self):
        _, _, a, b, p0, plus, minus = forecast('A', .59, .6, 'B', .44, .45)
        self.assertAlmostEqual(p0, .6/1.05)
        self.assertGreater(plus, p0)
        self.assertLess(minus, p0)
        self.assertAlmostEqual(fee(.5), .0175)
        self.assertAlmostEqual(fee(.51), .017493)
        for p in (plus, minus):
            self.assertIsNone(selection(p, a, b))
            self.assertIsNone(selection(p, a, b, .01))
        self.assertIsNone(roi([]))

    def test_complement_and_contrast_orientation(self):
        for p, y in ((.6, 1), (.6, 0), (.2, 1), (.9, 0)):
            for a, b in zip(losses(p, y), losses(1-p, 1-y)):
                self.assertAlmostEqual(a, b)
        ask_loss = losses(.6, 1)[0]
        challenger_loss = losses(.7, 1)[0]
        self.assertGreater(ask_loss - challenger_loss, 0)
        for y in (None, 'void', 0.0, True, 2):
            with self.assertRaises(ValueError): losses(.5, y)

    def test_clusters(self):
        dates = ['a', 'a', 'b', 'c', 'c', 'c']
        for mode in ('game', 'date'):
            self.assertEqual(resample_indices(dates, 45, mode), resample_indices(dates, 45, mode))
        self.assertEqual(len(resample_indices(dates, 45, 'game')), 6)
        for seed in range(100):
            sample = resample_indices(dates, seed, 'date')
            self.assertEqual(sample.count(0), sample.count(1))
            self.assertEqual(sample.count(3), sample.count(4))
            self.assertEqual(sample.count(4), sample.count(5))
        with self.assertRaises(ValueError): resample_indices([], 45, 'game')

    def test_every_cent_grid_pair(self):
        n = 0
        for ai in range(40, 96):
            for bi in range(5, 96):
                a, b = ai/100, bi/100
                if a < b or not 0 <= ai + bi - 100 <= 20:
                    continue
                _, _, a, b, _, plus, minus = forecast('A', a, a, 'B', b, b)
                for p in (plus, minus):
                    self.assertIsNone(selection(p, a, b))
                    self.assertIsNone(selection(p, a, b, .01))
                    n += 1
        self.assertEqual(n, 1712)


if __name__ == '__main__':
    unittest.main(verbosity=2)
