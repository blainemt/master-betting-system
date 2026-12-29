import copy
import unittest
from finality_guard import validate

class GuardTests(unittest.TestCase):
    def setUp(self):
        self.game = {'id':'g1','competitions':[{'status':{'type':{'name':'STATUS_FINAL','state':'post','completed':True}},'competitors':[{'homeAway':'home','score':'112'},{'homeAway':'away','score':'105'}]}]}
        self.market = {'ticker':'T','status':'settled','result':'yes','settlement_value_dollars':'1.00'}
    def go(self, game=None, market=None):
        return validate(['g1'], ['T'], [game or self.game], {'T':market or self.market})
    def test_valid_final(self):
        self.assertEqual(self.go()['nonbinary_or_ambiguous'], [])
    def test_abnormal_even_if_completed(self):
        for name in ['STATUS_CANCELED','STATUS_POSTPONED','STATUS_IN_PROGRESS']:
            game=copy.deepcopy(self.game); game['competitions'][0]['status']['type']['name']=name
            with self.subTest(name=name), self.assertRaises(ValueError): self.go(game=game)
    def test_missing_or_zero_score(self):
        for score in [None, '0', 'NaN']:
            game=copy.deepcopy(self.game); game['competitions'][0]['competitors'][0]['score']=score
            with self.subTest(score=score), self.assertRaises((ValueError, TypeError)): self.go(game=game)
    def test_inconsistent_or_missing_value_is_ambiguous(self):
        for value in ['0.00', None]:
            market=copy.deepcopy(self.market); market['settlement_value_dollars']=value
            with self.subTest(value=value): self.assertEqual(self.go(market=market)['nonbinary_or_ambiguous'], ['T'])
    def test_nonfinal_market_rejected(self):
        market=copy.deepcopy(self.market); market['status']='open'
        with self.assertRaises(ValueError): self.go(market=market)
    def test_missing_games_and_markets_rejected(self):
        with self.assertRaises(ValueError): validate(['g1'], ['T'], [], {'T':self.market})
        with self.assertRaises(ValueError): validate(['g1'], ['T'], [self.game], {})

if __name__=='__main__': unittest.main()
