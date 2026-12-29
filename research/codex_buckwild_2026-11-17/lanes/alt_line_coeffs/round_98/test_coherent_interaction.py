import copy
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import patch

import numpy as np
from coherent_interaction import canonicalize, fit, matrix, predict_yes, scale, walkforward

UTC = timezone.utc


def example():
    rows = []
    for month in (1, 2, 3):
        for i in range(8):
            at = datetime(2026, month, i+2, 18, tzinfo=UTC)
            yes_y = (i+month) % 2
            yes_p = [.3, .5, .7, .8][i % 4]
            for side in ('YES', 'NO'):
                rows.append(dict(leg_id=f'{month}-{i}-{side}', game_id=f'{month}-{i}',
                    contract_id=f'{month}-{i}', side=side, y=yes_y if side == 'YES' else 1-yes_y,
                    base_p=yes_p if side == 'YES' else 1-yes_p, matchup=float(i-3),
                    decision_at=at, feature_known_at=at-timedelta(hours=1), label_known_at=at+timedelta(hours=5)))
    return rows


class Tests(unittest.TestCase):
    def test_complementarity_and_nested_zero(self):
        rows = example()
        canonical = canonicalize(rows[:16])
        mean, sd = scale(canonical)
        nested = predict_yes(canonical, mean, sd, [.7], False)
        candidate = predict_yes(canonical, mean, sd, [.7, 0], True)
        np.testing.assert_allclose(nested, candidate, atol=1e-15)
        varied = predict_yes(canonical, mean, sd, [.7, -1.3], True)
        for p in varied:
            self.assertAlmostEqual(p+(1-p), 1.)
        self.assertEqual(matrix(canonical, mean, sd, True)[1, 1], 0.)
        results = walkforward(rows)
        for yes, no in zip(results[::2], results[1::2]):
            self.assertAlmostEqual(yes['candidate_p']+no['candidate_p'], 1.)
            self.assertAlmostEqual(yes['nested_p']+no['nested_p'], 1.)

    def test_pair_representation_and_weight_invariance(self):
        rows = example()
        both = walkforward(rows)
        yes = walkforward([r for r in rows if r['side'] == 'YES'])
        no = walkforward([r for r in rows if r['side'] == 'NO'])
        all_yes = [r for r in both if r['side'] == 'YES']
        for a, b, c in zip(all_yes, yes, no):
            np.testing.assert_allclose(a['candidate_beta'], b['candidate_beta'], atol=1e-10)
            np.testing.assert_allclose(a['candidate_beta'], c['candidate_beta'], atol=1e-10)
            self.assertAlmostEqual(a['candidate_p'], b['candidate_p'])
            self.assertAlmostEqual(a['candidate_p']+c['candidate_p'], 1.)
            self.assertEqual(a['train_contracts'], b['train_contracts'])

    def test_future_perturbation_and_late_label(self):
        rows = example()
        cutoff = datetime(2026, 2, 2, 18, tzinfo=UTC)
        for r in rows:
            if r['game_id'] == '1-7':
                r['label_known_at'] = cutoff
        original = walkforward(rows)
        changed = copy.deepcopy(rows)
        for r in changed:
            if r['decision_at'].month == 3:
                r['y'] = 1-r['y']
                r['matchup'] += 100
            if r['game_id'] == '1-7':
                r['y'] = 1-r['y']
        other = walkforward(changed)
        feb1 = [r for r in original if r['fold'] == (2026, 2)]
        feb2 = [r for r in other if r['fold'] == (2026, 2)]
        self.assertEqual(feb1, feb2)
        self.assertEqual(feb1[0]['train_contracts'], 7)

    def test_reject_invalid_pairs_and_inputs(self):
        for name in ('pair', 'feature_time', 'label_time', 'duplicate', 'fold', 'constant', 'probability'):
            rows = example()
            if name == 'pair': rows[1]['base_p'] = .71
            if name == 'feature_time': rows[0]['feature_known_at'] = rows[0]['decision_at']+timedelta(seconds=1)
            if name == 'label_time': rows[0]['label_known_at'] = rows[0]['decision_at']-timedelta(seconds=1)
            if name == 'duplicate': rows[1]['leg_id'] = rows[0]['leg_id']
            if name == 'fold': rows[-1]['game_id'] = rows[0]['game_id']
            if name == 'constant':
                for row in rows: row['matchup'] = 1.
            if name == 'probability': rows[0]['base_p'] = 0.
            with self.subTest(name=name), self.assertRaises(ValueError):
                walkforward(rows)

    def test_optimizer_failure_is_not_accepted(self):
        rows = canonicalize(example()[:16])
        mean, sd = scale(rows)
        with patch('coherent_interaction.minimize') as optimizer:
            optimizer.return_value.x = np.array([1., 2.])
            optimizer.return_value.jac = np.array([1., 1.])
            optimizer.return_value.success = False
            with self.assertRaises(RuntimeError): fit(rows, mean, sd, True)


if __name__ == '__main__':
    unittest.main()
