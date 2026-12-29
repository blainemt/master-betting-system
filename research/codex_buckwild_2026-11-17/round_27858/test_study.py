import unittest
import pandas as pd
import study


def row(player, year, week, pct, pos='WR', snaps=10, game=None):
    return dict(game_id=game or f'g{year}-{week}', season=year, game_type='REG', week=week, pfr_player_id=player, position=pos, offense_snaps=snaps, offense_pct=pct, defense_snaps=0, st_snaps=0)


class StudyTest(unittest.TestCase):
    def test_formula(self):
        p, q = study.forecast([1, 1, 0])
        self.assertAlmostEqual(p, .6)
        self.assertAlmostEqual(q, .575)
        with self.assertRaises(ValueError):
            study.forecast([1])

    def test_first_observed_and_no_current_leak(self):
        rows = [row('new', 2024, i, p) for i, p in enumerate([1, 0, 1, 0], 1)]
        rows += [row('old', 2022, 1, 1, 'TE')] + [row('old', 2024, i, 1) for i in range(1, 5)]
        rows += [row('duplicate', 2025, 1, 1), row('duplicate', 2025, 1, 0), row('duplicate', 2025, 2, 1), row('duplicate', 2025, 3, 0)]
        out, counts = study.prepare(pd.DataFrame(rows))
        self.assertEqual(out.player.tolist(), ['new', 'new'])
        self.assertEqual(out.y.tolist(), [1, 0])
        self.assertAlmostEqual(out.base.iloc[0], .5)
        self.assertEqual(counts['duplicate_wr_rows_dropped'], 2)
        rows[2]['offense_pct'] = 0
        changed, _ = study.prepare(pd.DataFrame(rows))
        self.assertEqual(out.base.iloc[0], changed.base.iloc[0])
        self.assertNotEqual(out.base.iloc[1], changed.base.iloc[1])


if __name__ == '__main__':
    unittest.main()
