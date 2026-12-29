import importlib.util
from pathlib import Path
import unittest


spec = importlib.util.spec_from_file_location('round1', Path(__file__).with_name('experiment.py'))
e = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e)


class ExperimentTests(unittest.TestCase):
    def candidate(self, **kw):
        return dict(row_key='a', event_id='g', market='SPREAD', selection='home', line=10.5,
                    is_normal=False, model_p=.9, market_p=.81, ask=.79, cost=.81, risk_p=.85,
                    quote_id=1) | kw

    def test_selection_ignores_targets_and_keeps_one_fixture(self):
        a = self.candidate(y=0)
        b = self.candidate(row_key='b', quote_id=2, y=1)
        self.assertEqual(e.select_rows([a, b]), ['a'])
        self.assertEqual(e.select_rows([a | {'y': 1}, b | {'y': 0}]), ['a'])

    def test_veto_can_reject_largest_nominal_edge(self):
        a = self.candidate(model_p=.99, risk_p=.94, market_p=.8)
        b = self.candidate(row_key='b', quote_id=2)
        self.assertEqual(e.select_rows([a, b], veto=False), ['a'])
        self.assertEqual(e.select_rows([a, b]), ['b'])

    def test_edge_is_after_haircut_and_fee(self):
        self.assertIn('insufficient_net_edge', e.admission(self.candidate(cost=.83)))
        self.assertNotIn('insufficient_net_edge', e.admission(self.candidate(cost=.82)))

    def test_no_target_day_or_future_history(self):
        h = {'A': [dict(date='2026-10-31', season=2026, scored=100, allowed=110)], 'B': []}
        before = e.features(h, 'nba', '2026-11-02', 2026, 'A', 'B')
        h['A'].extend([dict(date='2026-11-02', season=2026, scored=999, allowed=999),
                       dict(date='2026-11-03', season=2026, scored=999, allowed=999)])
        self.assertEqual(e.features(h, 'nba', '2026-11-02', 2026, 'A', 'B'), before)

    def test_all_handicap_orientations(self):
        self.assertEqual(e.constraint(dict(market='SPREAD', selection='home', line=-3.5)), (3.5, True))
        self.assertEqual(e.constraint(dict(market='SPREAD', selection='away', line=3.5)), (3.5, False))
        self.assertEqual(e.constraint(dict(market='SPREAD', selection='home', line=3.5)), (-3.5, True))
        self.assertEqual(e.constraint(dict(market='SPREAD', selection='away', line=-3.5)), (-3.5, False))

    def test_pair_requires_same_time_and_binary_semantics(self):
        a = dict(id=1, event_id='g', market='SPREAD', selection='home', line=-3.5,
                 fetched_at='2026-11-02T22:00:00Z', ask=.5)
        b = a | dict(id=2, selection='away', line=3.5, ask=.53)
        self.assertEqual(len(e.pairs([a, b])[0]), 1)
        self.assertEqual(len(e.pairs([a, b | dict(fetched_at='2026-11-02T22:01:00Z')])[0]), 0)
        self.assertEqual(len(e.pairs([a | dict(line=-3), b | dict(line=3)])[0]), 0)
        self.assertEqual(len(e.pairs([a | dict(ask=.4), b | dict(ask=.4)])[0]), 0)

    def test_conflicting_finals_stay_unresolved(self):
        row = dict(event_key='k', event_id='g', start='2026-11-02T22:00:00Z',
                   market='TOTAL', threshold=210.5, upper=True)
        out = dict(game_lines={'k': dict(home_score=110, away_score=100)},
                   master={'g': dict(completed=1, start_utc=row['start'], home_score=110, away_score=101)})
        self.assertIsNone(e.grade_row(row, out)['y'])

    def test_correct_complement_and_tie(self):
        row = dict(event_key='k', event_id='g', start='2026-11-02T22:00:00Z',
                   market='SPREAD', threshold=3.5, upper=True)
        out = dict(game_lines={'k': dict(home_score=104, away_score=100)}, master={})
        self.assertEqual(e.grade_row(row, out)['y'], 1)
        self.assertEqual(e.grade_row(row | dict(upper=False), out)['y'], 0)
        self.assertIsNone(e.grade_row(row | dict(threshold=4), out)['y'])

    def test_single_date_cannot_create_interval_or_pass(self):
        r = self.candidate(date='2026-11-02', y=1, grade_status='binary')
        s = e.summary([r])
        self.assertIsNone(s['interval'])
        self.assertFalse(all(e.gates(s).values()))

    def test_fees_are_total_debit_ceiling(self):
        self.assertEqual(e.unit_cost(.5), .52)
        self.assertEqual(e.unit_cost(.5, '.0001'), .5175)


if __name__ == '__main__':
    unittest.main()
