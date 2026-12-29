import unittest
import numpy as np
import pandas as pd
import study

class Tests(unittest.TestCase):
    def test_prior_only(self):
        rows = [dict(player_id='a', game_id=str(i), season=2022, week=i, season_type='REG', punt_returns=1, kickoff_returns=i) for i in range(1,8)]
        x = study.prior_means(pd.DataFrame(rows))
        self.assertTrue(np.isnan(x.loc[x.game_id.eq('5'), 'mu'].iloc[0]))
        self.assertEqual(x.loc[x.game_id.eq('6'), 'mu'].iloc[0], 3.)
        rows[5]['kickoff_returns'] = 500
        self.assertEqual(study.prior_means(pd.DataFrame(rows)).loc[lambda d:d.game_id.eq('6'), 'mu'].iloc[0], 3.)
    def test_zero_and_probability(self):
        a,b = study.forecasts(np.array([0., 1., 5.]), 2)
        self.assertEqual(a[0], 0.)
        self.assertEqual(b[0], 0.)
        self.assertTrue(np.all((a >= 0) & (a <= 1) & (b >= 0) & (b <= 1)))
    def test_duplicate_excluded(self):
        d = pd.DataFrame([dict(player_id='a', game_id='1', season=2022, week=1, season_type='REG', punt_returns=1, kickoff_returns=1)]*2)
        self.assertTrue(study.prior_means(d).empty)

if __name__ == '__main__': unittest.main()
