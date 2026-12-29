import unittest
import numpy as np
import pandas as pd
import study

class TestStudy(unittest.TestCase):
    def test_prior_only_and_duplicate_exclusion(self):
        d = pd.DataFrame([{'player_id':'p', 'game_id':f'g{i}', 'season':2024,
                           'week':i, 'season_type':'REG', 'position':'CB',
                           'def_pass_defended':i % 2} for i in range(1,8)])
        a, _ = study.prepare(d)
        d.loc[d.week == 6, 'def_pass_defended'] = 20
        b, _ = study.prepare(d)
        self.assertEqual(a.loc[a.week == 6, 'mu_base'].iloc[0], b.loc[b.week == 6, 'mu_base'].iloc[0])
        self.assertNotEqual(a.loc[a.week == 7, 'mu_base'].iloc[0], b.loc[b.week == 7, 'mu_base'].iloc[0])
        _, counts = study.prepare(pd.concat([d, d.iloc[[0]]], ignore_index=True))
        self.assertEqual(counts['duplicate_game_rows_removed'], 2)

    def test_probabilities_and_holm(self):
        base = study.probabilities([0,1,2], 1, False)
        cand = study.probabilities([0,1,2], 1, True)
        self.assertEqual(base[0], .001)
        self.assertEqual(cand[0], .001)
        self.assertTrue(np.all((cand >= 0) & (cand <= 1)))
        np.testing.assert_allclose(study.holm([.01,.04,.03,.20]), [.04,.09,.09,.20])

if __name__ == '__main__':
    unittest.main()
