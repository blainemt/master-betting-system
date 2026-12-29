import importlib.util
import pathlib
import unittest
import numpy as np
from scipy.stats import nbinom, poisson

spec = importlib.util.spec_from_file_location('study', pathlib.Path(__file__).with_name('study.py'))
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)

class StudyTest(unittest.TestCase):
    def test_probabilities_and_holm(self):
        p, q = study.probabilities([0., 20.], 25)
        self.assertEqual(p[0], 0.)
        self.assertEqual(q[0], 0.)
        self.assertAlmostEqual(p[1], poisson.sf(24, 20))
        self.assertAlmostEqual(q[1], nbinom.sf(24, 1/.15, (1/.15)/(1/.15+20)))
        np.testing.assert_allclose(study.holm([.03,.001,.04,.02]), [.06,.004,.06,.06])

    def test_prior_only_history_and_same_day_exclusion(self):
        games = []
        for day in range(1, 11):
            goalie = {'id':1, 'starter':True, 'saves':day, 'sa':day+1}
            opponent = {'id':2, 'starter':True, 'saves':5, 'sa':6}
            games.append({'id':str(2023020000+day), 'date':f'2023-10-{day:02d}',
                          'homeTeam':{'goalies':[goalie]}, 'awayTeam':{'goalies':[opponent]}})
        rows, _ = study.prepare(games)
        one = [r for r in rows if r['goalie']==1]
        self.assertEqual(len(one),2)
        self.assertEqual(one[0]['mu'],4.5)
        self.assertEqual(one[0]['saves'],9)
        self.assertEqual(one[1]['mu'],5.)
        duplicate = dict(games[-1], id='2023020999')
        rows, counts = study.prepare(games+[duplicate])
        self.assertEqual(counts['duplicate_goalie_day_rows_removed'],4)
        self.assertEqual(len([r for r in rows if r['goalie']==1]),1)

if __name__ == '__main__':
    unittest.main()
