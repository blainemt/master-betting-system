import os, tempfile, unittest, unittest.mock
import math
import time
import unittest
from unittest.mock import patch
import picks


def leg(i, p=.8, **kw):
    return dict(dict(id=str(i), league='NBA', event_id=str(i), game_label='A v B',
                     team='A', player=None, market='ML', selection='home', line=None,
                     book='Bovada', price_american=100, p_model=None, p_market=p, p=p,
                     model_status='testing', start_utc='2026-10-21T00:00:00Z'), **kw)


class PicksTests(unittest.TestCase):
    def test_cholesky(self):
        matrix = [[1., .4, .2], [.4, 1., -.1], [.2, -.1, 1.]]
        lower = picks.cholesky(matrix)
        for i in range(3):
            for j in range(3):
                self.assertAlmostEqual(sum(lower[i][k]*lower[j][k] for k in range(3)), matrix[i][j])
        self.assertTrue(picks.cholesky([[1., 1.], [1., 1.]])[1][1] > 0)

    # Pin the v1 default weights: the live data/iteration/registry.json changes when the daily loop promotes.
    @unittest.mock.patch.dict(os.environ, {'MB_ITERATION_DIR': tempfile.mkdtemp()})
    def test_pool_and_ranking(self):
        p, source = picks.true_prob(leg(1, p_model=.9, p_market=.6))
        self.assertAlmostEqual(p, 1/(1+math.exp(-(.15*math.log(9)+.85*math.log(.585/.415)))))
        self.assertEqual(source, 'blended')
        self.assertLess(picks.true_prob(leg(1, p_model=.9, p_market=None))[0], .9)
        ranked = picks.rank_legs([leg(1, .7), leg(2, .8)], 'value')
        self.assertEqual(ranked[0]['id'], '2')
        self.assertGreater(ranked[0]['kelly'], 0)
        self.assertEqual(picks.true_prob({}), (.5, 'unknown_neutral'))

    def test_independent(self):
        result = picks.joint_prob([leg(i, .8) for i in range(4)])
        self.assertAlmostEqual(result['p_joint'], .8**4, delta=.01)
        self.assertAlmostEqual(sum(result['miss_count_dist']), 1.)

    def test_correlation_and_sign(self):
        a = leg(1, .7, event_id='g', player='P', market='PROP:points', selection='over')
        b = leg(2, .7, event_id='g', player='P', market='PROP:threes', selection='over')
        positive = picks.joint_prob([a, b])
        self.assertGreater(positive['p_joint'], .7**2 + .03)
        b['selection'] = 'under'
        self.assertLess(picks.joint_prob([a, b])['p_joint'], .7**2)

    def test_non_pd(self):
        legs = [leg(i, .7) for i in range(3)]
        result = picks.joint_prob(legs, {('0','1'): .9, ('0','2'): .9, ('1','2'): -.9}, sims=1000)
        self.assertGreater(result['correlation_shrinkage'], 0)
        self.assertAlmostEqual(sum(result['miss_count_dist']), 1.)

    @patch('picks.load_dabble_payouts', return_value=picks.DABBLE_PAYOUTS)
    def test_dabble_ev(self, _load):
        legs = [leg(i, .8, book='Dabble', price_american=None, dabble_standard=True) for i in range(3)]
        joint = dict(p_joint=.512, p_independent=.512, miss_count_dist=[.512,.384,.096,.008], se=0)
        all_in = picks.entry_ev(legs, 'Dabble', 10, joint=joint)
        hedge = picks.entry_ev(legs, 'Dabble', 10, mode='hedge', joint=joint)
        self.assertAlmostEqual(all_in['expected_return'], 30.72)
        self.assertAlmostEqual(hedge['expected_return'], 17.6)
        self.assertAlmostEqual(hedge['p_profit'], .896)
        self.assertAlmostEqual(hedge['ev'], hedge['independent_ev'])

    def test_payout_override(self):
        from io import StringIO
        with patch('builtins.open', return_value=StringIO('{"all_in":{"2":4},"hedge":{"3":{"0":5,"1":1}}}')):
            tables = picks.load_dabble_payouts()
        self.assertEqual(tables['all_in'][2], 4)
        self.assertEqual(tables['hedge'][3][0], 5)
        self.assertEqual(picks.DABBLE_PAYOUTS['all_in'][2], 3)

    def test_prices(self):
        a, b = leg(1, event_id='g'), leg(2, event_id='g')
        result = picks.parlay_decimal([a,b], research_override_rules=True)
        self.assertEqual(result['decimal'], 4.)
        self.assertIn('sgp_price_unknown', result['flags'])
        self.assertAlmostEqual(picks.parlay_decimal([dict(book='Kalshi', ask=.5)], research_override_rules=True)['decimal'], 1/.5175)
        self.assertAlmostEqual(picks.parlay_decimal([a,b], combo_quote=.2, research_override_rules=True)['decimal'], 1/.2112)

    def test_conflicts_and_tiers(self):
        a, b = leg(1, event_id='g'), leg(2, event_id='g', selection='away')
        self.assertTrue(picks.conflicting(a,b))
        self.assertEqual(picks.build_parlays([a,b], sizes=(2,), sims=100)['Lock'], [])
        legs = [leg(i, p_model=.8) for i in range(16)]
        result = picks.build_parlays(legs, sizes=(2,4,12,16), n_candidates=16, sims=1000)
        self.assertTrue(all(result[tier] for tier in ('Lock','Core','Moonshot')))
        self.assertEqual(len(result['Moonshot'][-1]['legs']), 16)
        self.assertIn('no guaranteed', result['Lock'][0]['note'])

    def test_rollover(self):
        result = picks.rollover_plan(10, [dict(p_joint=.5, decimal=2)]*2, sims=20000)
        self.assertAlmostEqual(result['p_reaching_target'], .25, delta=.015)
        self.assertAlmostEqual(result['expected_value'], 10, delta=.6)

    def test_runtime(self):
        start = time.perf_counter()
        picks.joint_prob([leg(i) for i in range(16)], sims=20000)
        self.assertLess(time.perf_counter()-start, 3.)


if __name__ == '__main__':
    unittest.main()
