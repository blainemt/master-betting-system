import copy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'round_98'))
from test_coherent_interaction import example
import coherent_bootstrap as cb


class Tests(unittest.TestCase):
    def test_paired_representation_and_reproducibility(self):
        rows = example()
        outputs = [cb.bootstrap(r, draws=100, seed=117) for r in
                   (rows, [v for v in rows if v['side'] == 'YES'],
                    [v for v in rows if v['side'] == 'NO'])]
        for result in outputs[1:]:
            for field in ('point', 'ci95', 'p_raw', 'p_holm'):
                np.testing.assert_allclose(outputs[0][field], result[field], atol=1e-12)
        self.assertEqual(outputs[0]['attempted'], 100)

    def test_fixed_cutoff_and_future_labels(self):
        rows = example()
        cutoff = datetime(2026, 2, 2, 18, tzinfo=timezone.utc)
        for r in rows:
            if r['game_id'] == '1-7': r['label_known_at'] = cutoff
        canon, months, groups, cuts = cb.design(rows)
        weights = {g: 1 for games in groups.values() for g in games}
        weights['2-0'] = 0
        original = cb.evaluate(canon, months[:2], cuts, weights)
        altered = copy.deepcopy(rows)
        for r in altered:
            if r['game_id'] == '1-7' or r['decision_at'].month == 3:
                r['y'] = 1-r['y']
                if r['decision_at'].month == 3: r['matchup'] += 100
        changed, _, _, _ = cb.design(altered)
        np.testing.assert_allclose(original, cb.evaluate(changed, months[:2], cuts, weights))
        self.assertEqual(cuts[(2026, 2)], cutoff)

    def test_game_weights_shared_and_refits(self):
        rows, months, groups, cuts = cb.design(example())
        weights = {g: 1 for games in groups.values() for g in games}
        weights['1-0'], weights['1-1'] = 2, 0
        observed = []
        real_fit = cb.fit
        def recording(train, *args):
            observed.append(CounterForTest(train))
            return real_fit(train, *args)
        with patch.object(cb, 'fit', side_effect=recording):
            cb.evaluate(rows, months, cuts, weights)
        self.assertEqual(len(observed), 4)
        self.assertEqual(observed[0]['1-0'], 2)
        self.assertEqual(observed[2]['1-0'], 2)
        self.assertNotIn('1-1', observed[2])
        sampled = cb.draw_weights(groups, np.random.default_rng(15))
        for m in months:
            self.assertEqual(sum(sampled[g] for g in groups[m]), len(groups[m]))

    def test_holm_and_degenerate(self):
        sample = np.array([[0., 0.], [2., 2.], [1., 1.], [.4, .3]])
        _, raw, adj = cb.infer(np.array([1., 1.]), sample)
        order = np.argsort(raw)
        self.assertAlmostEqual(adj[order[0]], min(1, 2*raw[order[0]]))
        self.assertGreaterEqual(adj[order[1]], adj[order[0]])
        with self.assertRaisesRegex(ValueError, 'nonvarying'):
            cb.infer([1., 1.], np.ones((5, 2)))
        with self.assertRaises(ValueError): cb.bootstrap(example(), draws=99)

    def test_failed_draws_and_invalid_pairs(self):
        rows = example()
        rows[1]['base_p'] = .72
        with self.assertRaises(ValueError): cb.design(rows)
        with patch.object(cb, 'draw_weights', return_value={g: 0 for m in cb.design(example())[2].values() for g in m}):
            with self.assertRaisesRegex(ValueError, 'failed draws'):
                cb.bootstrap(example(), draws=100)


def CounterForTest(rows):
    from collections import Counter
    return Counter(r['game_id'] for r in rows)


if __name__ == '__main__': unittest.main()
