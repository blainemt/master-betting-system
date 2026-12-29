import unittest

import numpy as np
import pandas as pd
from scipy.integrate import quad
from scipy.stats import norm
import study


class StudyTest(unittest.TestCase):
    def test_previous_only_and_duplicate_week_exclusion(self):
        d = pd.DataFrame([dict(player_id='p', game_id=f'g{i}', season=2024, week=i,
                               season_type='REG', position='WR', receptions=i,
                               receiving_yards=10*i) for i in range(1, 8)])
        d.loc[6, 'receptions'] = 100
        d.loc[6, 'receiving_yards'] = -3
        x, _ = study.prepare(d)
        self.assertEqual(x.iloc[-1].rec_mu, 3.5)
        self.assertEqual(x.iloc[-1].yard_mu, 35)
        d.loc[5, 'week'] = 7
        x, counts = study.prepare(d)
        self.assertEqual(counts['duplicate_player_week_rows_removed'], 2)
        self.assertNotIn('g7', x.game_id.tolist())

    def test_copula_and_holm(self):
        a, b, base, candidate = study.joint_probabilities(np.array([3.5]), np.array([50.]))
        # Independent one-dimensional conditional-normal integration.
        x, y = norm.ppf(a[0]), norm.ppf(b[0])
        exact = quad(lambda z: norm.pdf(z)*norm.cdf((y-.15*z)/np.sqrt(1-.15**2)),
                     -np.inf, x, epsabs=1e-10)[0]
        self.assertAlmostEqual(candidate[0], exact, places=5)
        self.assertGreater(candidate[0], base[0])
        self.assertLessEqual(candidate[0], min(a[0], b[0]))
        np.testing.assert_allclose(study.holm([.01, .04]), [.02, .04])


if __name__ == '__main__':
    unittest.main()
