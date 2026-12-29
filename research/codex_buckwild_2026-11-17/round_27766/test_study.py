import unittest

import numpy as np
import pandas as pd
from scipy.stats import gamma, norm

from study import holm, prepare, probabilities


class StudyTests(unittest.TestCase):
    def test_prior_only_duplicates_and_negative_yards(self):
        rows = [dict(player_id='a', game_id=str(i), season=2024, week=i,
                     season_type='REG', position='WR', receiving_yards=20.0 + i)
                for i in range(1, 10)]
        rows[0]['receiving_yards'] = -2.0
        rows.append(dict(rows[6], game_id='duplicate'))
        x, counts = prepare(pd.DataFrame(rows))
        self.assertEqual(counts['duplicate_player_week_rows_removed'], 2)
        self.assertAlmostEqual(x.loc[x.week.eq(9), 'mu'].iloc[0], (-2+22+23+24+25+26+28)/7)
        rows[8]['receiving_yards'] = 9999
        y, _ = prepare(pd.DataFrame(rows))
        self.assertEqual(x.loc[x.week.eq(9), 'mu'].iloc[0], y.loc[y.week.eq(9), 'mu'].iloc[0])

    def test_distributions_and_holm(self):
        normal, candidate = probabilities([40], 20)
        self.assertAlmostEqual(normal[0], norm.sf(19.5, loc=40, scale=.64*40))
        self.assertAlmostEqual(candidate[0], gamma.sf(19.5, a=1/.64**2, scale=40*.64**2))
        np.testing.assert_allclose(holm([.01, .04, .03]), [.03, .06, .06])
        with self.assertRaises(ValueError):
            probabilities([0], 20)


if __name__ == '__main__':
    unittest.main()
