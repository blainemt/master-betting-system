import copy
import importlib.util
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


new = load('new151', HERE / 'integrated_features.py')
old = load('old105', HERE.parent / 'round_105/integrated_features.py')
fixtures = load('fixtures103', HERE.parent / 'round_103/test_player_points_adapter.py')


def assignment(**changes):
    row = dict(assignment_id='a1', team_id='A', coach_id='C',
               effective_start='2025-01-10T17:00:00Z', effective_end=None,
               known_at='2025-01-10T17:00:00Z', coverage_through='2025-01-20T18:00:00Z')
    row.update(changes)
    return row


def inputs(team='A', decision='2025-01-20T17:00:00Z'):
    f = fixtures.fixture()
    f.update(team=team, opponent=('B' if team == 'A' else 'A'), decision_at=decision)
    f['player_assignment']['team_id'] = team
    return f


class IntegrationTests(unittest.TestCase):
    def test_moved_assignment_regression_at_receipt(self):
        rows = [assignment(), assignment(team_id='B', known_at='2025-01-20T17:00:00Z')]
        self.assertEqual(old.prepare(coach_assignments=rows, **inputs())['coaching']['coach_id'], 'C')
        self.assertIsNone(new.prepare(coach_assignments=rows, **inputs())['coaching'])
        self.assertEqual(new.prepare(coach_assignments=rows, **inputs('B'))['coaching']['coach_id'], 'C')
        earlier = '2025-01-20T16:59:59Z'
        self.assertEqual(new.prepare(coach_assignments=rows, **inputs(decision=earlier))['coaching']['coach_id'], 'C')
        self.assertIsNone(new.prepare(coach_assignments=rows, **inputs('B', earlier))['coaching'])

    def test_duplicate_conflict_and_overlapping(self):
        a = assignment()
        self.assertEqual(new.prepare(coach_assignments=[a, copy.deepcopy(a)], **inputs())['coaching']['coach_id'], 'C')
        for records in ([a, assignment(team_id='B')], [a, assignment(assignment_id='a2', coach_id='D')]):
            with self.subTest(records=records), self.assertRaises(ValueError):
                new.prepare(coach_assignments=records, **inputs())

    def test_missing_coverage_and_expiry(self):
        for rows in ([], [assignment(coverage_through='2025-01-20T16:59:59Z')],
                     [assignment(effective_end='2025-01-20T17:00:00Z')]):
            with self.subTest(rows=rows):
                self.assertIsNone(new.prepare(coach_assignments=rows, **inputs())['coaching'])
        self.assertIsNotNone(new.prepare(coach_assignments=[assignment(coverage_through='2025-01-20T17:00:00Z')], **inputs())['coaching'])

    def test_unchanged_player_team_probabilities_and_no_mutation(self):
        f = inputs(); f['coaches'] = [dict(team_id='A', coach_id='STALE', known_at='2025-01-19T00:00:00Z')]
        rows = [assignment()]; before = copy.deepcopy((f, rows))
        a = new.prepare(coach_assignments=rows, **f)
        b = old.prepare(coach_assignments=rows, **f)
        self.assertEqual(a, b)
        self.assertEqual(a['base_p_no'], 1 - a['base_p_yes'])
        self.assertEqual(a['coaching']['tenure_days'], 10)
        self.assertNotIn('coach_id', a['team_features'])
        self.assertEqual((f, rows), before)

    def test_future_corrections_and_aware_timestamp(self):
        a = assignment(); future = assignment(team_id='B', known_at='2025-01-20T17:00:01Z')
        self.assertEqual(new.prepare(coach_assignments=[a], **inputs()), new.prepare(coach_assignments=[a, future], **inputs()))
        with self.assertRaises(ValueError):
            new.prepare(coach_assignments=[a], **inputs(decision='2025-01-20T17:00:00'))


if __name__ == '__main__':
    unittest.main()
