import copy
import unittest
from collections import defaultdict

import numpy as np

from clock_harness import _holm, _weights, compare, walk_forward


def rows():
    result = []
    for day in range(1, 7):
        for game in range(4):
            gid = f'{day}-{game}'
            for snap in range(1 + game % 3):
                result.append({'game_id': gid, 'state_id': str(snap),
                    'date': f'2020-01-{day:02}', 'home_win': game % 2,
                    'score_diff': 3*(2*(game % 2)-1), 'seconds_remaining': 3000-snap*100,
                    'home_possession': game % 2, 'period': 1, 'home_spread': game-2.5})
    return result


class HarnessTests(unittest.TestCase):
    def test_strict_dates_and_game_weights(self):
        data = rows()
        weights = _weights(data)
        sums = defaultdict(float)
        for row, weight in zip(data, weights):
            sums[row['game_id']] += weight
        np.testing.assert_allclose(list(sums.values()), 1)
        predictions, folds = walk_forward(data, min_train_games=4)
        self.assertEqual(len(folds), 5)
        for fold in folds:
            self.assertTrue(all(int(g.split('-')[0]) < int(fold['test_date'][-2:]) for g in fold['train_games']))
            self.assertTrue(set(fold['train_games']).isdisjoint(fold['test_games']))
        self.assertEqual({p['date'] for p in predictions}, {f'2020-01-{i:02}' for i in range(2, 7)})

    def test_input_errors_fail_closed(self):
        original = rows()
        for field, value in [('date', '2020-1-01'), ('period', 2), ('home_possession', 3),
                             ('home_spread', float('nan')), ('home_win', None)]:
            data = copy.deepcopy(original)
            data[0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                walk_forward(data, min_train_games=4)
        duplicate = copy.deepcopy(original)
        duplicate.append(copy.deepcopy(duplicate[0]))
        with self.assertRaises(ValueError):
            walk_forward(duplicate, min_train_games=4)
        inconsistent = copy.deepcopy(original)
        inconsistent[1]['home_win'] = 1 - inconsistent[0]['home_win']
        inconsistent[1]['game_id'] = inconsistent[0]['game_id']
        inconsistent[1]['state_id'] = 'extra'
        with self.assertRaises(ValueError):
            walk_forward(inconsistent, min_train_games=4)

    def test_game_level_scoring_and_resampling(self):
        p = [{'game_id':'a', 'state_id':str(i), 'date':'2020-01-01', 'home_win':1,
              'no_clock':.5, 'clock':.75} for i in range(3)]
        p.append({'game_id':'b', 'state_id':'0', 'date':'2020-01-02', 'home_win':0,
                  'no_clock':.5, 'clock':.25})
        result = compare(p, draws=500, seed=5)
        self.assertEqual((result['n_games'], result['n_states']), (2, 4))
        self.assertAlmostEqual(result['metrics']['brier']['no_clock'], .25)
        self.assertAlmostEqual(result['metrics']['brier']['clock'], .0625)
        self.assertAlmostEqual(result['metrics']['log_loss']['difference'], np.log(.5/.75))
        # Each game's delta is identical, so all game bootstrap draws are identical.
        np.testing.assert_allclose(result['metrics']['brier']['ci_95'], [-.1875, -.1875])
        reordered = compare(list(reversed(p)), draws=500, seed=5)
        self.assertEqual(result, reordered)
        with self.assertRaises(ValueError):
            compare(p + [p[0]], draws=500)

    def test_holm_monotone_in_sorted_order(self):
        np.testing.assert_allclose(_holm([.04, .001, .03]), [.06, .003, .06])

    def test_all_one_training_class_skips_fold(self):
        data = rows()
        for row in data:
            row['home_win'] = 1
        predictions, folds = walk_forward(data, min_train_games=4)
        self.assertEqual((predictions, folds), ([], []))
        with self.assertRaises(ValueError):
            compare([], draws=500)


if __name__ == '__main__':
    unittest.main()
