import unittest
import numpy as np
import pandas as pd
import study


class TestStudy(unittest.TestCase):
    def test_prior_only_and_same_day_exclusion(self):
        games = pd.DataFrame([dict(game_pk=i, season=2024, official_date=f'2024-04-{i:02}',
                                   game_type='R', status='Final') for i in range(1, 9)] +
                             [dict(game_pk=9, season=2024, official_date='2024-04-08',
                                   game_type='R', status='Final')])
        pitchers = pd.DataFrame([dict(game_pk=i, player_id=12, is_starter=0, strikeOuts=i)
                                 for i in range(1, 10)])
        out, counts = study.prepare(games, pitchers)
        self.assertEqual(counts['duplicate_pitcher_date_rows'], 2)
        self.assertEqual(list(out.game_pk), [6, 7])
        self.assertEqual(list(out.mu), [3., 3.5])

    def test_starters_duplicates_and_invalid_excluded(self):
        games = pd.DataFrame([dict(game_pk=1, season=2024, official_date='2024-04-01',
                                   game_type='R', status='Final')])
        p = pd.DataFrame([dict(game_pk=1, player_id=1, is_starter=1, strikeOuts=3),
                          dict(game_pk=1, player_id=2, is_starter=0, strikeOuts=1),
                          dict(game_pk=1, player_id=2, is_starter=0, strikeOuts=1),
                          dict(game_pk=1, player_id=3, is_starter=0, strikeOuts=-1)])
        out, counts = study.prepare(games, p)
        self.assertTrue(out.empty)
        self.assertEqual(counts['starter_or_invalid_pitcher_rows'], 2)
        self.assertEqual(counts['duplicate_pitcher_game_rows'], 2)

    def test_scores_are_finite_with_zero_mean(self):
        x = pd.DataFrame(dict(game_pk=[1, 1, 2, 2], player_id=[1, 2, 3, 4],
                              season=[2024]*4, strikeOuts=[0, 1, 2, 3], mu=[0., .5, 1., 2.]))
        r = study.calculate(x, draws=100)
        self.assertEqual(len(r['scores']), 4)
        self.assertTrue(all(np.isfinite(s['difference']) and 0 <= s['holm_p'] <= 1 for s in r['scores']))


if __name__ == '__main__':
    unittest.main()
