import unittest
import numpy as np
import pandas as pd
import study


class StudyTests(unittest.TestCase):
    def test_clayton_formula_and_bounds(self):
        u,v,b,c = study.probabilities(np.array([1.,4.,10.]), np.array([10.,40.,90.]))
        np.testing.assert_allclose(c, (u**-1+v**-1-1)**-1)
        self.assertTrue(np.all(c >= b))
        self.assertTrue(np.all(c <= np.minimum(u,v)))

    def test_prepare_uses_only_previous_weeks(self):
        rows = []
        for i in range(1,8):
            rows.append(dict(player_id='p',game_id=f'g{i}',season=2024,week=i,
                             season_type='REG',position='WR',receptions=i,receiving_yards=i*10))
        x,_ = study.prior.prepare(pd.DataFrame(rows))
        self.assertEqual(x.loc[x.week.eq(6),'rec_mu'].iloc[0], 3.)
        self.assertEqual(x.loc[x.week.eq(6),'yard_mu'].iloc[0], 30.)
        self.assertEqual(x.loc[x.week.eq(7),'rec_mu'].iloc[0], 3.5)

    def test_holm_and_reproducibility(self):
        np.testing.assert_allclose(study.prior.holm([.03,.01]), [.03,.02])
        x = pd.DataFrame({'game_id':['a','a','b','b'], 'rec_mu':[2,3,4,5],
                          'yard_mu':[20,30,40,50], 'receptions':[0,3,2,5],
                          'receiving_yards':[5,50,20,60]})
        self.assertEqual(study.calculate(x, draws=100), study.calculate(x, draws=100))


if __name__ == '__main__':
    unittest.main()
