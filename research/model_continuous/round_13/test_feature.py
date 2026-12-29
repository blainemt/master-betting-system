import copy
import unittest
from feature import calculate

ASOF = '2026-11-28T20:00:00+00:00'


def game(gid, offense, defense, n=20):
    return {'id': gid, 'offense': offense, 'defense': defense, 'complete': True,
            'ended_at': '2026-11-27T20:00:00+00:00',
            'received_at': '2026-11-27T20:10:00+00:00',
            'possessions': [{'id': str(i), 'defenders': ['p', 'a', 'b', 'c', 'd'],
                             'transition': i < 5} for i in range(n)]}


class TestFeature(unittest.TestCase):
    def setUp(self):
        self.prior = game('prior', 'old', 'mine')
        self.hist = [game(str(i), 'opponent', 'other') for i in range(10)]

    def calculate(self):
        return calculate(self.prior, self.hist, 'p', 'mine', 'opponent', ASOF)

    def test_pooled_shares(self):
        self.hist[0]['possessions'] += [{'id': 'extra', 'defenders': ['p','a','b','c','d'], 'transition': True}]
        r = self.calculate()
        self.assertEqual(r['player_transition_share'], .25)
        self.assertEqual(r['opponent_transition_share'], 51 / 201)
        self.assertAlmostEqual(r['uncentered_interaction'], .25 * 51 / 201)

    def test_excludes_player_off_court(self):
        self.prior['possessions'].append({'id':'off', 'defenders':['e','a','b','c','d'], 'transition':True})
        self.assertEqual(self.calculate()['player_transition_share'], .25)

    def test_minimum_exposure(self):
        self.prior['possessions'].pop()
        with self.assertRaises(ValueError): self.calculate()

    def test_duplicate_possession(self):
        self.hist[0]['possessions'].append(copy.deepcopy(self.hist[0]['possessions'][0]))
        with self.assertRaises(ValueError): self.calculate()

    def test_incomplete_or_invalid_lineup(self):
        self.prior['possessions'][0]['defenders'][0] = 'a'
        with self.assertRaises(ValueError): self.calculate()

    def test_unknown_transition(self):
        self.hist[0]['possessions'][0]['transition'] = None
        with self.assertRaises(ValueError): self.calculate()

    def test_late_or_naive_receipt(self):
        self.prior['received_at'] = '2026-11-28T20:00:01+00:00'
        with self.assertRaises(ValueError): self.calculate()
        self.prior['received_at'] = '2026-11-28T19:00:00'
        with self.assertRaises(ValueError): self.calculate()

    def test_history_and_identity(self):
        self.hist[-1]['id'] = self.hist[0]['id']
        with self.assertRaises(ValueError): self.calculate()
        self.hist[-1]['id'] = '9'
        self.hist[0]['offense'] = 'wrong'
        with self.assertRaises(ValueError): self.calculate()

    def test_previous_opponents_may_have_played_each_other(self):
        self.prior['offense'] = 'opponent'
        self.hist[0]['id'] = 'prior'
        self.hist[0]['defense'] = 'mine'
        self.assertEqual(self.calculate()['player_transition_share'], .25)

    def test_incomplete_game(self):
        self.prior['complete'] = False
        with self.assertRaises(ValueError): self.calculate()


if __name__ == '__main__': unittest.main()
