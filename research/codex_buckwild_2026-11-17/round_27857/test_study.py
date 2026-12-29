import unittest
import pandas as pd
import study


class UsageSlopeTest(unittest.TestCase):
    def test_fixed_equation(self):
        p, q = study.forecast([0, 0, 0, 1, 1, 1])
        self.assertAlmostEqual(p, .5)
        self.assertAlmostEqual(q, .75)

    def test_current_outcome_excluded_and_duplicate_week_removed(self):
        rows = []
        for week in range(1, 9):
            rows.append(dict(game_id=f'g{week}', season=2024, game_type='REG', week=week,
                             pfr_player_id='p', position='TE', offense_snaps=10, offense_pct=.6 if week < 7 else .1))
        first, _ = study.prepare(pd.DataFrame(rows))
        rows[6]['offense_pct'] = .9
        second, _ = study.prepare(pd.DataFrame(rows))
        self.assertEqual(first.iloc[0]['base'], second.iloc[0]['base'])
        self.assertEqual(first.iloc[0]['candidate'], second.iloc[0]['candidate'])
        rows.append(dict(rows[5], game_id='duplicate'))
        duplicate, counts = study.prepare(pd.DataFrame(rows))
        self.assertEqual(counts['duplicate_rows'], 2)
        self.assertNotIn('g7', duplicate.game.tolist())


if __name__ == '__main__':
    unittest.main()
