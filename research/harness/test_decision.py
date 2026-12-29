"""Selection, timestamp, side-liquidity and compact-adapter regressions."""
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from .core import audit
from .data import props
from .decision import select_one, side_quote, tail_summary
from .test_harness import evidence


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.d = evidence(220).rename(columns={'x': 'p'})
        self.d['p'] = .97
        self.d['cost'] = .8

    def test_outcomes_cannot_change_selected_leg(self):
        d = pd.concat([self.d, self.d.assign(row_id=self.d.row_id + '-b', p=.98)], ignore_index=True)
        before = select_one(d).row_id.tolist()
        d['y'] = 1 - d.y
        self.assertEqual(before, select_one(d).row_id.tolist())
        self.assertTrue(all(x.endswith('-b') for x in before))

    def test_later_quote_cannot_replace_missing_first_checkpoint(self):
        first = self.d.iloc[:1].copy(); first['cost'] = np.nan
        later = first.assign(row_id='later', captured_at='2024-01-01T13:00:00+00:00', p=.99, cost=.5)
        self.assertEqual(len(select_one(pd.concat([first, later]), executable=True)), 0)

    def test_calibrated_pool_does_not_certify_bad_top_picks(self):
        # 20 high-probability candidates/game; only the top-ranked one misses.
        pieces = []
        for i in range(20):
            a = self.d.copy(); a['row_id'] = a.row_id + f'-{i:02}'
            a['p'] = .99 if i == 0 else .95; a['y'] = int(i != 0)
            pieces.append(a)
        d = pd.concat(pieces, ignore_index=True)
        self.assertAlmostEqual(d.y.mean(), .95)
        selected = select_one(d)
        self.assertEqual(selected.y.sum(), 0)
        t = tail_summary(selected, comparisons=5)[0]
        self.assertFalse(t['historical_statistical_check'])
        self.assertFalse(t['certified'])

    def test_tail_events_are_not_rung_count(self):
        with self.assertRaisesRegex(ValueError, 'one selected leg'):
            tail_summary(pd.concat([self.d, self.d]), comparisons=5)

    def test_no_liquidity_uses_only_exact_recorded_opposing_level(self):
        q = dict(no_ask=.25, no_ask_size=None, yes_bid=.75, yes_bid_size=3.)
        self.assertEqual(side_quote(q, 'no'), (.25, 3., 'recorded_opposing_yes_bid_size'))
        self.assertIsNone(side_quote(dict(q, no_ask=.26), 'no'))
        self.assertIsNone(side_quote(dict(q, yes_bid_size=None), 'no'))

    def test_duplicate_decisions_rejected(self):
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            select_one(pd.concat([self.d, self.d]))


class CompactAdapterTests(unittest.TestCase):
    def test_lagged_features_survive_compact_rung_expansion(self):
        raw = pd.DataFrame({'gid': [f'g{i}' for i in range(8)], 'pid': 'p1',
                            'date': pd.date_range('2024-01-01', periods=8, freq='3D').strftime('%Y-%m-%d'),
                            'team': 'A', 'home': 1., 'opportunity': 30., 'points': np.arange(8) * 10.})
        with patch('research.harness.data.prop_raw', return_value=(raw, [])):
            d, features, _ = props('nba', 'points')
        self.assertEqual(len(d), 10)
        self.assertTrue(audit(d, features)['passed'])
        first = d[d.event_id.eq('g3')]
        np.testing.assert_allclose(first.mean20, 10.)
        self.assertTrue(first.y.eq(1).all())
        self.assertNotIn('opportunity', d)
        self.assertNotIn('points', d)


if __name__ == '__main__':
    unittest.main()
