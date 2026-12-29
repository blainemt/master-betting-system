import unittest
import numpy as np
import pandas as pd
from scipy.stats import gamma, norm
from study import prepare, probabilities, holm

class StudyTests(unittest.TestCase):
    def test_prior_only_and_duplicate_exclusion(self):
        rows = [dict(player_id='a', game_id=str(i), season=2024, week=i,
                     season_type='REG', position='QB', attempts=float(i+20)) for i in range(1, 10)]
        rows.append(dict(rows[6], game_id='duplicate'))
        got, counts = prepare(pd.DataFrame(rows))
        self.assertEqual(counts['duplicate_player_week_rows_removed'], 2)
        self.assertEqual(got.loc[got.week.eq(9), 'mu'].iloc[0], (21+22+23+24+25+26+28)/7)
        changed = pd.DataFrame(rows)
        changed.loc[changed.week.eq(9), 'attempts'] = 999
        got2, _ = prepare(changed)
        self.assertEqual(got.loc[got.week.eq(9), 'mu'].iloc[0], got2.loc[got2.week.eq(9), 'mu'].iloc[0])

    def test_distributions_and_holm(self):
        a, b = probabilities([40], 20)
        self.assertAlmostEqual(a[0], norm.sf(19.5, loc=40, scale=10))
        self.assertAlmostEqual(b[0], gamma.sf(19.5, a=16, scale=2.5))
        np.testing.assert_allclose(holm([.01,.04,.03]), [.03,.06,.06])
        with self.assertRaises(ValueError):
            probabilities([0], 20)

if __name__ == '__main__':
    unittest.main()
