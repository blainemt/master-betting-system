import unittest
import study
class StudyTest(unittest.TestCase):
    def q(self,b,a): return {'bid':b,'ask':a,'no_ask':1-b}
    def test_tie_and_both_signs(self):
        q=self.q(.4,.5)
        self.assertEqual(study.scenario(q,q)[0],0)
        self.assertEqual(study.scenario(q,self.q(.42,.48))[0],1)
        self.assertEqual(study.scenario(q,self.q(.38,.52))[0],-1)
    def test_scenarios_and_fees(self):
        x=study.market_selection(self.q(.4,.5),self.q(.42,.48))
        self.assertAlmostEqual(x['pplus_yes'],.47)
        self.assertAlmostEqual(x['pminus_yes'],.43)
        self.assertFalse(x['signals'])
        self.assertAlmostEqual(study.fee(.5),.0175)
    def test_quote_rejects_fractional_and_crossed(self):
        m={'ticker':'A','status':'active','yes_ask_dollars':'.51','yes_bid_dollars':'.49','no_ask_dollars':'.51','yes_ask_size_fp':'1','yes_bid_size_fp':'1'}
        self.assertIsNotNone(study.quote(m))
        m['yes_ask_size_fp']='.99'; self.assertIsNone(study.quote(m))
        m['yes_ask_size_fp']='1';m['yes_bid_dollars']='.52';self.assertIsNone(study.quote(m))
if __name__=='__main__': unittest.main()
