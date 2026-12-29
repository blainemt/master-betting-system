import copy
import math
import unittest
import numpy as np
from scipy.special import expit, logit

from refit_bootstrap import _sample_games, training_refit_interval
from walkforward import _fit, validate


def fixture():
    rows = []
    for i in range(12):
        month = 1 if i < 10 else 2
        day = i + 1 if month == 1 else i - 9
        x = float(i % 5 - 2)
        for side in ('YES', 'NO'):
            yes_y = int(i % 5 >= 2)
            rows.append(dict(leg_id=f'{i}{side}', game_id=f'g{i:02}',
                decision_at=f'2020-{month:02}-{day:02}T10:00:00Z',
                label_known_at=f'2020-{month:02}-{day:02}T22:00:00Z',
                side=side, y=yes_y if side == 'YES' else 1-yes_y,
                base_p=.6 if side == 'YES' else .4,
                coaching=x, fatigue=x, streak=x, matchup=x))
    return rows


class RefitTests(unittest.TestCase):
    def run_interval(self, rows):
        return training_refit_interval(rows, 'streak', (2020, 2), draws=100, seed=123)

    def test_determinism_conversion_and_counts(self):
        rows = fixture()
        result = self.run_interval(rows)
        self.assertEqual(result, self.run_interval(rows))
        self.assertEqual((result['train_games'], result['train_rows'], result['eval_rows']), (10,20,4))
        train = [r for r in validate(rows) if r['fold'] == (2020,1)]
        beta, _, std = _fit(train, 'streak')
        self.assertAlmostEqual(result['statistics']['beta_raw']['estimate'], beta/std)
        self.assertAlmostEqual(result['statistics']['beta_standardized']['estimate'], beta)

    def test_sampler_keeps_legs_together(self):
        groups = [[('a', 1), ('a', 2)], [('b', 1), ('b', 2)], [('c', 1), ('c', 2)]]
        for seed in range(20):
            sample = _sample_games(groups, np.random.default_rng(seed))
            for game in 'abc':
                self.assertEqual(sample.count((game,1)), sample.count((game,2)))

    def test_duplicate_within_games_invariant(self):
        rows = fixture()
        doubled = copy.deepcopy(rows)
        for r in rows:
            dup = dict(r); dup['leg_id'] += '-copy'; doubled.append(dup)
        a, b = self.run_interval(rows), self.run_interval(doubled)
        for key in a['statistics']:
            self.assertAlmostEqual(a['statistics'][key]['estimate'], b['statistics'][key]['estimate'], places=6)
            np.testing.assert_allclose(a['statistics'][key]['ci95'], b['statistics'][key]['ci95'], atol=1e-6)

    def test_future_and_late_labels_cannot_change_training(self):
        rows = fixture()
        rows[0]['label_known_at'] = '2020-02-03T12:00:00Z'
        a = self.run_interval(rows)
        rows[0]['y'] = 1-rows[0]['y']
        self.assertEqual(a, self.run_interval(rows))
        rows[-1]['label_known_at'] = '2020-03-01T00:00:00Z'
        self.assertEqual(a, self.run_interval(rows))

    def test_mirror_and_losses(self):
        rows = fixture(); mirror = copy.deepcopy(rows)
        for r in mirror:
            r['side'] = 'NO' if r['side'] == 'YES' else 'YES'
            r['base_p'] = 1-r['base_p']; r['y'] = 1-r['y']
        a, b = self.run_interval(rows), self.run_interval(mirror)
        for k in a['statistics']:
            self.assertAlmostEqual(a['statistics'][k]['estimate'], b['statistics'][k]['estimate'], places=6)
            np.testing.assert_allclose(a['statistics'][k]['ci95'], b['statistics'][k]['ci95'], atol=1e-6)
        normalized = validate(rows)
        beta, mean, std = _fit([r for r in normalized if r['fold'] == (2020,1)], 'streak')
        brier, logloss = [], []
        for r in normalized:
            if r['fold'] != (2020,2):
                continue
            sign = 1 if r['side'] == 'YES' else -1
            p = expit(logit(r['base_p']) + sign*beta*(r['streak']-mean)/std)
            y, base = r['y'], r['base_p']
            brier.append((p-y)**2-(base-y)**2)
            logloss.append(-y*math.log(p)-(1-y)*math.log1p(-p)
                           + y*math.log(base)+(1-y)*math.log1p(-base))
        self.assertAlmostEqual(a['statistics']['delta_brier']['estimate'], np.mean(brier))
        self.assertAlmostEqual(a['statistics']['delta_log_loss']['estimate'], np.mean(logloss))

    def test_reject_bad_or_unstable_training(self):
        rows = fixture()
        for r in rows: r['streak'] = 1
        with self.assertRaisesRegex(ValueError, 'variation'): self.run_interval(rows)
        with self.assertRaisesRegex(ValueError, 'training games'): self.run_interval(fixture()[18:])
        with self.assertRaisesRegex(ValueError, 'empty evaluation'): training_refit_interval(fixture(), 'streak', (2021,1))
        with self.assertRaisesRegex(ValueError, '100'): training_refit_interval(fixture(), 'streak', (2020,2), draws=99)
        rows = [r for r in fixture() if r['game_id'] in {'g00','g01','g10','g11'}]
        with self.assertRaisesRegex(ValueError, 'failed bootstrap'): self.run_interval(rows)

if __name__ == '__main__': unittest.main()
