import copy
import unittest
from datetime import datetime, timedelta, timezone

import numpy as np
from interactions import matrix, pair_incoherence, predict, scale, validate, walkforward

UTC = timezone.utc


def example():
    rows = []
    for month in (1, 2, 3):
        for i in range(6):
            at = datetime(2026, month, 3+i, 18, tzinfo=UTC)
            y = (i + month) % 2
            for side in ('YES', 'NO'):
                yes = side == 'YES'
                rows.append(dict(leg_id=f'{month}-{i}-{side}', game_id=f'{month}-{i}',
                    contract_id=f'{month}-{i}', side=side, y=y if yes else 1-y,
                    base_p=.6 if yes else .4, fatigue=float(i % 3), streak=float(i-3),
                    matchup=float((i*i+month) % 7), decision_at=at,
                    feature_known_at=at-timedelta(hours=1), label_known_at=at+timedelta(hours=4)))
    return rows


class InteractionTests(unittest.TestCase):
    def test_nested_equality_at_zero_and_sign_encoding(self):
        rows = validate(example())[:12]
        mean, sd = scale(rows)
        for family, baseline, expanded in [('fatigue_x_streak', [.4, -.2], [.4, -.2, 0]),
                                            ('matchup_x_side', [.7], [.7, 0])]:
            np.testing.assert_allclose(predict(rows, family, mean, sd, baseline, False),
                                       predict(rows, family, mean, sd, expanded, True))
        design = matrix(rows, 'fatigue_x_streak', mean, sd, True)
        np.testing.assert_allclose(design[::2], -design[1::2])
        design = matrix(rows, 'matchup_x_side', mean, sd, True)
        np.testing.assert_allclose(design[::2, 0], -design[1::2, 0])
        np.testing.assert_allclose(design[::2, 1], design[1::2, 1])

    def test_matchup_side_shift_is_not_complementary(self):
        rows = validate(example())[:12]
        mean, sd = scale(rows)
        for family, beta, expected in [('fatigue_x_streak', [.1, .2, .3], False),
                                       ('matchup_x_side', [.1, .5], True)]:
            p = predict(rows, family, mean, sd, beta, True)
            predicted = [dict(contract_id=r['contract_id'], side=r['side'], candidate_p=v)
                         for r, v in zip(rows, p)]
            diagnostic = pair_incoherence(predicted)
            self.assertEqual(diagnostic['paired_contracts'], 6)
            self.assertEqual(diagnostic['max_abs_probability_sum_error'] > 1e-8, expected)

    def test_balanced_paired_sides_force_fitted_asymmetry_to_zero(self):
        result = walkforward(example())['matchup_x_side']
        for row in result:
            self.assertLess(abs(row['candidate_beta'][1]), 1e-7)
            self.assertAlmostEqual(row['nested_p'], row['candidate_p'], places=7)
        self.assertLess(pair_incoherence(result)['max_abs_probability_sum_error'], 1e-10)

    def test_future_perturbation_and_training_scale(self):
        rows = example()
        first = walkforward(rows)
        changed = copy.deepcopy(rows)
        for r in changed:
            if r['decision_at'].month == 3:
                r['y'] = 1 - r['y']
                r['fatigue'] += 1000
        later = walkforward(changed)
        for family in first:
            old = [r for r in first[family] if r['fold'] == (2026, 2)]
            new = [r for r in later[family] if r['fold'] == (2026, 2)]
            self.assertEqual(old, new)
            train = [r for r in validate(rows) if r['fold'] == (2026, 1)]
            mean, sd = scale(train)
            np.testing.assert_allclose(old[0]['train_mean'], mean)
            np.testing.assert_allclose(old[0]['train_sd'], sd)
        self.assertEqual(first, walkforward(rows))

    def test_late_label_excluded_at_cutoff(self):
        rows = example()
        cutoff = datetime(2026, 2, 3, 18, tzinfo=UTC)
        for r in rows:
            if r['game_id'] == '1-5':
                r['label_known_at'] = cutoff
        original = walkforward(rows)
        flipped = copy.deepcopy(rows)
        for r in flipped:
            if r['game_id'] == '1-5':
                r['y'] = 1-r['y']
        changed = walkforward(flipped)
        for family in original:
            feb = [r for r in original[family] if r['fold'] == (2026, 2)]
            feb_changed = [r for r in changed[family] if r['fold'] == (2026, 2)]
            self.assertEqual(feb, feb_changed)
            self.assertEqual(feb[0]['train_rows'], 10)

    def test_invalid_timing_pair_game_and_degenerate_features(self):
        for mutation in ('feature', 'label', 'pair', 'fold', 'duplicate', 'constant'):
            rows = example()
            if mutation == 'feature':
                rows[0]['feature_known_at'] = rows[0]['decision_at'] + timedelta(seconds=1)
            elif mutation == 'label':
                rows[0]['label_known_at'] = rows[0]['decision_at'] - timedelta(seconds=1)
            elif mutation == 'pair':
                rows[1]['base_p'] = .41
            elif mutation == 'fold':
                rows[-1]['game_id'] = rows[0]['game_id']
            elif mutation == 'duplicate':
                rows[1]['leg_id'] = rows[0]['leg_id']
            else:
                for r in rows:
                    r['fatigue'] = 0
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                walkforward(rows)


if __name__ == '__main__':
    unittest.main()
