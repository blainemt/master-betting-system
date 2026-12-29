import unittest
from scoring import score, summarize, by_adjust

def case(game='g1',ticker='t1',y=1):
    return dict(game=game,ticker=ticker,y=y,consensus_bid=.46,consensus_ask=.54,consensus_size=2,opposite_bid=.46,opposite_ask=.54,opposite_size=2)

class ScoringTests(unittest.TestCase):
    def test_prices_predictions_and_fees(self):
        a=score(case())
        self.assertAlmostEqual(a['follow']['prediction'],.53)
        self.assertAlmostEqual(a['fade']['prediction'],.47)
        self.assertAlmostEqual(a['follow']['net'],1-.54-.07*.54*.46)
        self.assertAlmostEqual(a['fade']['net'],-.54-.07*.54*.46)
        self.assertAlmostEqual(a['follow']['stressed_net'],1-.55-.07*.55*.45)
        self.assertGreater(a['follow']['log_gain'],0)
        self.assertLess(a['fade']['log_gain'],0)
    def test_rejections(self):
        for change in ({'consensus_size':0},{'opposite_ask':.8},{'y':None},{'consensus_ask':float('nan')},{'ticker':''}):
            r=case(); r.update(change)
            with self.subTest(change=change), self.assertRaises(ValueError): score(r)
        with self.assertRaises(ValueError): summarize([case()])
        with self.assertRaises(ValueError): summarize([case(),case(),case('g2','t2')])
    def test_by(self):
        self.assertEqual(by_adjust([]),[])
        for a,b in zip(by_adjust([.01,.04,.03]),[.055,.07333333333333333,.07333333333333333]): self.assertAlmostEqual(a,b)
    def test_cluster_and_determinism(self):
        rows=[case('g1','t1',1),case('g1','t2',0),case('g2','t3',1)]
        a=summarize(rows)
        self.assertEqual(a,summarize(rows))
        self.assertEqual((a['games'],a['contracts'],a['primary_m']),(2,3,4))
        self.assertAlmostEqual(a['directions']['follow']['mean_outcome'],2/3)
        for d in ('follow','fade'):
            for k in ('log_gain','net'): self.assertTrue(0<=a['directions'][d][k]['by_q']<=1)

if __name__=='__main__': unittest.main()
