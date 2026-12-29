import unittest

import pandas as pd
import study


class StudyTest(unittest.TestCase):
    def test_prior_only_nonstarters_and_duplicate_dates(self):
        dates = pd.date_range('2023-12-25', periods=10, tz='UTC')
        games = pd.DataFrame([{'game_pk':i+1, 'season':d.year, 'official_date':str(d.date()),
                               'game_type':'R', 'status':'Final'} for i, d in enumerate(dates)])
        bats = pd.DataFrame([{'game_pk':i+1, 'player_id':10, 'starter':0,
                              'plateAppearances':1, 'hits':i % 2} for i in range(10)])
        # Another game on the first evaluation date is excluded together with its twin.
        games.loc[len(games)] = [100, 2024, '2024-01-01', 'R', 'Final']
        bats.loc[len(bats)] = [100, 10, 0, 1, 1]
        bats.loc[len(bats)] = [9, 11, 1, 1, 1]
        z, counts = study.prepare(games, bats)
        self.assertEqual(counts['duplicate_player_date_rows'], 2)
        self.assertTrue((z.n_prior >= 5).all())
        self.assertTrue(z.k_prior.notna().all())
        row = z.loc[z.game_pk.eq(9)].iloc[0]
        self.assertEqual(row.n_prior, 7)
        self.assertEqual(row.k_prior, 3)
        bats.loc[bats.game_pk.eq(9), 'hits'] = 0
        z2, _ = study.prepare(games, bats)
        self.assertEqual(z2.loc[z2.game_pk.eq(9), 'k_prior'].iloc[0], row.k_prior)
        self.assertFalse(z.player_id.eq(11).any())

    def test_scoring_is_finite_and_game_clustered(self):
        z = pd.DataFrame({'game_pk':[1,1,2,3], 'player_id':[1,2,3,4], 'season':[2024]*4,
                          'n_prior':[5,5,10,10], 'k_prior':[0,5,2,10], 'success':[0,1,0,1]})
        result = study.calculate(z, draws=200)
        self.assertEqual(result['n_games'], 3)
        self.assertEqual(result['n_appearances'], 4)
        for score in result['scores']:
            self.assertTrue(0 <= score['holm_p'] <= 1)
            self.assertEqual(len(score['ci95']), 2)
            self.assertTrue(abs(score['difference']) < 10)


if __name__ == '__main__':
    unittest.main()
