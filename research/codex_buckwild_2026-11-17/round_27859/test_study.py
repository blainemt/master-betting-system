import unittest
import pandas as pd
import study


class StudyTest(unittest.TestCase):
    def test_blend_and_history(self):
        prior = [1, 1, 1, 1, 1, 1, 1, 0, 0, 0]
        p, q = study.forecast(prior)
        self.assertAlmostEqual(p, .2)
        self.assertAlmostEqual(q, .5 * .2 + .5 * 8 / 12)
        with self.assertRaises(ValueError):
            study.forecast(prior[:9])

    def test_asof_target_position_and_duplicates(self):
        rows = []
        for w in range(1, 12):
            rows.append(dict(game_id=f'g{w}', season=2024, game_type='REG', week=w,
                             pfr_player_id='p', position='RB', offense_snaps=10,
                             offense_pct=.7 if w <= 10 else .1))
        rows.append(dict(game_id='te', season=2024, game_type='REG', week=11,
                         pfr_player_id='te', position='TE', offense_snaps=10, offense_pct=.9))
        x, counts = study.prepare(pd.DataFrame(rows))
        self.assertEqual(len(x), 1)
        self.assertEqual(counts['rb_input_rows'], 11)
        self.assertEqual(x.iloc[0].y, 0)
        self.assertAlmostEqual(x.iloc[0].base, .8)
        self.assertAlmostEqual(x.iloc[0].candidate, .5 * .8 + .5 * 11 / 12)
        rows[10]['offense_pct'] = .9
        z, _ = study.prepare(pd.DataFrame(rows))
        self.assertEqual(z.iloc[0].candidate, x.iloc[0].candidate)
        rows.append(rows[9].copy())
        z, counts = study.prepare(pd.DataFrame(rows))
        self.assertEqual(counts['duplicate_rows'], 2)
        self.assertTrue(z.empty)

    def test_holm_and_sign(self):
        frame = pd.DataFrame({'game': [f'g{i}' for i in range(20)], 'player': ['p']*20,
                              'season': [2024]*20, 'y': [0, 1]*10,
                              'base': [.6, .4]*10, 'candidate': [.4, .6]*10})
        result = study.score(frame)
        for v in result['scores'].values():
            self.assertLess(v['difference'], 0)
            self.assertGreaterEqual(v['holm_p'], 0)
            self.assertLessEqual(v['holm_p'], 1)

if __name__ == '__main__':
    unittest.main()
