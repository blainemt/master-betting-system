import copy
import math
import unittest
from datetime import datetime, timezone

import numpy as np
from scipy.special import expit, logit

from walkforward import (FAMILIES, clustered_stats, holm, paired_losses,
                         summarize, validate, walkforward)


def row(leg, game, date, known, x, y, side='YES', p=.55):
    return dict(leg_id=leg, game_id=game, decision_at=date + 'T12:00:00Z',
                label_known_at=known + 'T12:00:00Z', y=y, side=side, base_p=p,
                **{name: x for name in FAMILIES})


def fixture():
    return [row('a','ga','2020-01-01','2020-01-02',-1,0),
            row('b','gb','2020-01-03','2020-01-04',1,1),
            row('late','gc','2020-01-05','2020-02-02',20,1),
            row('d','gd','2020-02-01','2020-02-02',3,1),
            row('e','ge','2020-02-03','2020-02-04',-2,0),
            row('f','gf','2020-03-01','2020-03-02',2,1),
            row('g','gg','2020-03-03','2020-03-04',-2,0)]


class WalkForwardTest(unittest.TestCase):
    def test_cutoff_late_labels_and_train_only_scaling(self):
        pred = walkforward(fixture())['streak']
        feb = [r for r in pred if r['fold'] == (2020,2)]
        self.assertEqual(len(feb), 2)
        self.assertEqual(feb[0]['train_n'], 2)
        self.assertEqual(feb[0]['train_mean'], 0)
        self.assertEqual(feb[0]['train_std'], 1)
        march = [r for r in pred if r['fold'] == (2020,3)]
        self.assertEqual(march[0]['train_n'], 5)
        self.assertAlmostEqual(march[0]['train_mean'], 4.2)

    def test_future_labels_do_not_change_prior_predictions(self):
        rows = fixture()
        before = walkforward(rows)
        rows[-1]['y'] = 1
        after = walkforward(rows)
        for family in FAMILIES:
            self.assertEqual([r for r in before[family] if r['fold'] == (2020,2)],
                             [r for r in after[family] if r['fold'] == (2020,2)])
            self.assertEqual(before[family][-1]['candidate_p'], after[family][-1]['candidate_p'])

    def test_yes_no_symmetry_and_scoring(self):
        rows = fixture()
        mirror = copy.deepcopy(rows)
        for r in mirror:
            r['side'] = 'NO'; r['y'] = 1-r['y']; r['base_p'] = 1-r['base_p']
        yes, no = walkforward(rows), walkforward(mirror)
        for family in FAMILIES:
            for a,b in zip(yes[family], no[family]):
                self.assertAlmostEqual(a['beta'], b['beta'], places=5)
                self.assertAlmostEqual(a['candidate_p'] + b['candidate_p'], 1, places=6)
                expected = expit(logit(a['base_p']) + a['beta'] * (3-a['train_mean']) / a['train_std'])
                if a['leg_id'] == 'd': self.assertAlmostEqual(a['candidate_p'], expected)
        a = paired_losses([dict(game_id='g', y=1, base_p=.5, candidate_p=.8)])[0]
        self.assertAlmostEqual(a[1], .04-.25)
        self.assertAlmostEqual(a[2], -math.log(.8)+math.log(.5))

    def test_cluster_bootstrap_and_holm(self):
        losses = [('g1',-1.,-1.), ('g1',-1.,-1.), ('g2',1.,1.)]
        a = clustered_stats(losses, metric=1, draws=1000, seed=8)
        self.assertEqual(a, clustered_stats(losses, metric=1, draws=1000, seed=8))
        self.assertAlmostEqual(a['delta'], -1/3)
        self.assertEqual(a['ci95'], [-1., 1.])
        self.assertEqual(a['games'], 2)
        self.assertEqual(holm([.04,.01,.03,.2]), [.09,.04,.09,.2])
        full = summarize(walkforward(fixture()), draws=50)
        self.assertEqual(len(full), 4)
        self.assertTrue(all(full[f][m]['p_holm'] >= full[f][m]['p_two_sided']
                            for f in FAMILIES for m in ('brier','log_loss')))
        with self.assertRaises(ValueError): clustered_stats([('one',1,1)], metric=1)

    def test_reject_cross_fold_games_duplicates_bad_inputs(self):
        rows = fixture()
        rows[-1]['game_id'] = rows[0]['game_id']
        with self.assertRaisesRegex(ValueError, 'spans'): validate(rows)
        rows = fixture(); rows[-1]['leg_id'] = rows[0]['leg_id']
        with self.assertRaisesRegex(ValueError, 'duplicate'): validate(rows)
        rows = fixture(); rows[0]['decision_at'] = datetime(2020,1,1)
        with self.assertRaisesRegex(ValueError, 'timezone'): validate(rows)
        rows = fixture(); rows[0]['label_known_at'] = '2019-12-31T00:00:00Z'
        with self.assertRaisesRegex(ValueError, 'before'): validate(rows)
        rows = fixture(); rows[0]['base_p'] = 1
        with self.assertRaisesRegex(ValueError, 'probability'): validate(rows)
        rows = fixture(); rows[0]['fatigue'] = float('nan')
        with self.assertRaisesRegex(ValueError, 'finite'): validate(rows)
        with self.assertRaises(ValueError): holm([.1, float('nan')])

    def test_single_class_and_constant_feature(self):
        rows = fixture()
        for r in rows[:3]: r['y'] = 1
        self.assertTrue(walkforward(rows)['coaching'])
        for r in rows[:3]: r['coaching'] = 4
        result = walkforward(rows)
        self.assertFalse(any(r['fold'] == (2020,2) for r in result['coaching']))
        self.assertTrue(any(r['fold'] == (2020,2) for r in result['fatigue']))

if __name__ == '__main__':
    unittest.main()
