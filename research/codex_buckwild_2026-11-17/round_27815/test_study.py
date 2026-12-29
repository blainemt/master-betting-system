import unittest
import numpy as np
import pandas as pd
import study

class StudyTests(unittest.TestCase):
    def test_prior_week_and_appearance_selection(self):
        games, weekly = [], []
        for week in range(1, 8):
            game_id = f'g{week}'
            games.append(dict(game_id=game_id, season=2024, game_type='REG', week=week, home_team='A', away_team='B', home_score=10 if week<7 else 35, away_score=10))
            for player, attempts in [('a', 30), ('b', 5)]:
                weekly.append(dict(player_id=player, position='QB', season=2024, week=week, season_type='REG', game_id=game_id, team='A', attempts=attempts, passing_yards=100 if week<7 else 300))
        z, _ = study.prepare(pd.DataFrame(weekly), pd.DataFrame(games))
        last = z.loc[z.week.eq(7)].iloc[0]
        self.assertEqual(last.player_id, 'a')
        self.assertAlmostEqual(last.p, 7/8)
        self.assertAlmostEqual(last.q, 7/8)
        self.assertEqual(last.total_hit, 0)
        self.assertEqual(last.pass_hit, 0)
        self.assertEqual(len(z), 2)

    def test_duplicate_rejected_and_team_match(self):
        games = pd.DataFrame([dict(game_id='g', season=2024, game_type='REG', week=1, home_team='A', away_team='B', home_score=10, away_score=10)])
        weekly = pd.DataFrame([dict(player_id='a', position='QB', season=2024, week=1, season_type='REG', game_id='g', team='C', attempts=20, passing_yards=100)])
        _, counts = study.prepare(weekly, games)
        self.assertEqual(counts['inconsistent_join_rows'], 1)
        _, counts = study.prepare(pd.concat([weekly, weekly]), games)
        self.assertEqual(counts['duplicate_player_game_rows'], 2)

    def test_probabilities_holm_and_clustering(self):
        a, b = study.probabilities(np.array([.5]), np.array([.5]))
        self.assertAlmostEqual(a[0], .25)
        self.assertAlmostEqual(b[0], .28125)
        np.testing.assert_allclose(study.holm([.01, .04]), [.02, .04])
        with self.assertRaises(ValueError): study.probabilities([1.1], [.5])
        z = pd.DataFrame(dict(game_id=['g1','g1','g2'], player_id=['a','b','c'], season=[2024]*3, p=[.5]*3, q=[.5]*3, total_hit=[1,1,0], pass_hit=[1,0,1]))
        result = study.calculate(z, draws=200)
        self.assertEqual(result['n_games'], 2)
        self.assertEqual(result['joint_hits'], 1)
        self.assertEqual(len(result['scores']), 2)

if __name__ == '__main__': unittest.main()
