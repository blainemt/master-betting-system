import unittest
import numpy as np
import pandas as pd
import study

class StudyTests(unittest.TestCase):
    def test_opposite_side_complement_and_bounds(self):
        rec=np.array([1.,4.,10.]); yards=np.array([10.,40.,90.])
        u,v,_,joint=study.lower_tail.probabilities(rec,yards)
        a,b,base,cand=study.probabilities(rec,yards)
        np.testing.assert_allclose(cand+joint,u)
        np.testing.assert_allclose(base,a*b)
        self.assertTrue(np.all(cand>=0))
        self.assertTrue(np.all(cand<=np.minimum(a,b)))
        self.assertTrue(np.all(cand<=base))

    def test_prior_week_only(self):
        rows=[dict(player_id='p',game_id=f'g{i}',season=2024,week=i,season_type='REG',
                   position='WR',receptions=i,receiving_yards=i*10) for i in range(1,8)]
        x,_=study.lower_tail.prior.prepare(pd.DataFrame(rows))
        self.assertEqual(x.loc[x.week.eq(6),'rec_mu'].iloc[0],3.)
        self.assertEqual(x.loc[x.week.eq(6),'yard_mu'].iloc[0],30.)

    def test_holm_and_cluster_repeatability(self):
        np.testing.assert_allclose(study.lower_tail.prior.holm([.03,.01]),[.03,.02])
        x=pd.DataFrame({'game_id':['a','a','b','b'],'rec_mu':[2,3,4,5], 'yard_mu':[20,30,40,50],
                        'receptions':[1,3,2,5], 'receiving_yards':[50,50,20,60]})
        self.assertEqual(study.calculate(x,draws=100),study.calculate(x,draws=100))

if __name__ == '__main__': unittest.main()
