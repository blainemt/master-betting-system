import copy
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from inference import bootstrap, design, draw_weights, evaluate, holm, scores

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'round_94'))
from test_interactions import example


class InferenceTests(unittest.TestCase):
    def test_scores_and_holm(self):
        actual = scores([1, 0], [.8, .25])
        np.testing.assert_allclose(actual[:, 0], [.04, .0625])
        np.testing.assert_allclose(actual[:, 1], [-np.log(.8), -np.log(.75)])
        np.testing.assert_allclose(holm([.04, .01, .03, .2]), [.09, .04, .09, .2])
        for probabilities in ([0, .2], [1, .2], [float('nan'), .2]):
            with self.assertRaises(ValueError):
                scores([1, 0], probabilities)
        with self.assertRaises(ValueError):
            holm([.1, .2])

    def test_whole_game_weights_and_fixed_month_cutoffs(self):
        rows, months, groups, cutoffs = design(example())
        weights = draw_weights(groups, np.random.default_rng(3))
        for month, games in groups.items():
            self.assertEqual(sum(weights[g] for g in games), len(games))
            for game in games:
                self.assertEqual(len([r for r in rows if r['game_id'] == game]), 2)
        # An unsampled earliest February game must not move its fixed cutoff.
        first = min((r for r in rows if r['fold'] == months[1]), key=lambda r: r['decision_at'])
        weights[first['game_id']] = 0
        self.assertEqual(cutoffs[months[1]], first['decision_at'])
        self.assertTrue(np.all(np.isfinite(evaluate(rows, months, cutoffs, weights))))

    def test_late_training_label_cannot_affect_february(self):
        raw = example()
        cutoff = datetime(2026, 2, 3, 18, tzinfo=timezone.utc)
        for r in raw:
            if r['game_id'] == '1-5':
                r['label_known_at'] = cutoff
        a, months, groups, cutoffs = design(raw)
        weights = {g: 1 for games in groups.values() for g in games}
        before = evaluate(a, months[:2], cutoffs, weights)
        changed = copy.deepcopy(raw)
        for r in changed:
            if r['game_id'] == '1-5':
                r['y'] = 1-r['y']
        b, _, _, _ = design(changed)
        np.testing.assert_allclose(before, evaluate(b, months[:2], cutoffs, weights))

    def test_bootstrap_determinism_and_balanced_pairs(self):
        a = bootstrap(example(), draws=100, seed=19)
        b = bootstrap(example(), draws=100, seed=19)
        for name in ('point', 'ci95', 'p_holm_primary'):
            np.testing.assert_array_equal(a[name], b[name])
        self.assertEqual(a['attempted'], 100)
        self.assertEqual(len(a['primary_order']), 4)
        self.assertTrue(np.all((a['p_holm_primary'] >= 0) & (a['p_holm_primary'] <= 1)))
        # Exact complementary pairs imply that the matchup-side candidate and its nested model coincide.
        np.testing.assert_allclose(a['point'][1, 1], 0, atol=1e-10)

    def test_invalid_and_degenerate_inputs(self):
        with self.assertRaises(ValueError):
            bootstrap(example(), draws=99)
        rows = example()
        for r in rows:
            r['fatigue'] = 0.
        with self.assertRaises(ValueError):
            bootstrap(rows, draws=100)
        with self.assertRaises(ValueError):
            design([r for r in example() if r['decision_at'].month == 1])
        with self.assertRaises(ValueError):
            design([r for r in example() if r['decision_at'].month != 2 or r['game_id'] == '2-0'])


if __name__ == '__main__':
    unittest.main()
