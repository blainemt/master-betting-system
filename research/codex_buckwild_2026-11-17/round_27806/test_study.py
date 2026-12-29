import unittest
import numpy as np
import pandas as pd
import study

class Tests(unittest.TestCase):
    def test_training_excludes_target_and_future_weeks(self):
        rows = []
        for week in range(1, 5):
            for player in range(120):
                rows.append({'season': 2023 if week < 3 else 2024, 'week':week,
                             'mu':float(player % 8)/4, 'credits':float(player % 3 == 0),
                             'game_id':f'{week}-{player//4}'})
        x = pd.DataFrame(rows)
        a, _, _ = study.forecast(x)
        x.loc[(x.season==2024)&(x.week==4), 'credits'] = 1 - x.loc[(x.season==2024)&(x.week==4), 'credits']
        b, _, _ = study.forecast(x)
        self.assertTrue(np.allclose(a.loc[a.week==4, 'iso'], b.loc[b.week==4, 'iso']))
        self.assertTrue(np.allclose(a.loc[a.week==4, 'candidate'], b.loc[b.week==4, 'candidate']))

    def test_scores_finite_and_adjusted(self):
        x = pd.DataFrame({'game_id':['a','a','b','b'], 'y':[0,1,0,1],
                          'candidate':[.1,.8,.1,.8], 'iso':[0.,1.,.2,.7]})
        result = study.score(x)
        for row in result['metrics']:
            self.assertTrue(np.isfinite(row['difference']))
            self.assertTrue(0 <= row['holm_p'] <= 1)

if __name__ == '__main__': unittest.main()
