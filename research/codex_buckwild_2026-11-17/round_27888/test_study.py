import unittest
import numpy as np
import pandas as pd
import study


class StudyTest(unittest.TestCase):
    def test_week_isolation_and_correction(self):
        rows = [dict(season=2023,week=1,game_id='g1',team='a',prior_receptions_1=2.,prior_receptions_2=3.,receptions_1=0,receptions_2=0),
                dict(season=2023,week=1,game_id='g2',team='b',prior_receptions_1=2.,prior_receptions_2=3.,receptions_1=5,receptions_2=5),
                dict(season=2023,week=2,game_id='g3',team='a',prior_receptions_1=2.,prior_receptions_2=3.,receptions_1=0,receptions_2=0)]
        x = study.forecasts(pd.DataFrame(rows)).set_index('game_id')
        self.assertEqual(x.loc['g1','prior_n'], 0)
        self.assertEqual(x.loc['g2','prior_n'], 0)
        self.assertEqual(x.loc['g3','prior_n'], 2)
        expected = x.loc['g3','base'] + ((1-x.loc['g1','base'])-x.loc['g2','base'])/202
        self.assertAlmostEqual(x.loc['g3','candidate'], expected)
        rows[0]['receptions_1'] = 8
        z = study.forecasts(pd.DataFrame(rows)).set_index('game_id')
        self.assertEqual(x.loc['g2','candidate'], z.loc['g2','candidate'])
        self.assertNotEqual(x.loc['g3','candidate'], z.loc['g3','candidate'])

    def test_bounds_and_score(self):
        x = pd.DataFrame({'game_id':['g1','g1','g2','g2'], 'y':[0,1,0,1], 'base':[.2]*4,
                          'candidate':[.3]*4, 'season':[2024]*4, 'p':[.4]*4, 'q':[.5]*4,
                          'y1':[0,1,0,1], 'y2':[0,1,0,1], 'prior_n':[200]*4})
        r = study.score(x, draws=50)
        self.assertEqual(r['games'], 2)
        self.assertAlmostEqual(r['metrics'][0]['difference'], -.05)
        for row in r['metrics']:
            self.assertTrue(0 <= row['holm_p'] <= 1)
            self.assertTrue(np.isfinite(row['game_ci_95']).all())

    def test_prepare_previous_only_and_duplicate_exclusion(self):
        records = []
        for week in range(1, 8):
            for player, receptions in [('a',1),('b',2)]:
                records.append(dict(player_id=player, game_id=f'g{week}', team='T', season=2023,
                                    week=week, season_type='REG', position='WR',
                                    receptions=receptions, targets=receptions+1))
        data = pd.DataFrame(records)
        x = study.prepare(data).set_index('week')
        self.assertEqual(len(x), 2)
        self.assertAlmostEqual(x.loc[6,'prior_receptions_1'], 2.)
        data.loc[(data.week==6)&(data.player_id=='b'),'receptions'] = 20
        z = study.prepare(data).set_index('week')
        self.assertEqual(x.loc[6,'prior_receptions_1'], z.loc[6,'prior_receptions_1'])
        self.assertNotEqual(x.loc[7,'prior_receptions_1'], z.loc[7,'prior_receptions_1'])
        doubled = pd.concat([data, data.iloc[[0]]], ignore_index=True)
        self.assertEqual(len(study.prepare(doubled)), 1)


if __name__ == '__main__':
    unittest.main()
