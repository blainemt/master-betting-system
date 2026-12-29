import copy
import unittest
from coaching_tenure import coach_tenure


def row(**changes):
    value = dict(assignment_id='a', team_id='team', coach_id='one',
                 effective_start='2026-01-01T00:00:00Z', effective_end=None,
                 known_at='2026-01-01T00:00:00Z', coverage_through='2026-02-01T00:00:00Z')
    value.update(changes)
    return value


def get(rows, at='2026-01-11T00:00:00Z'):
    return coach_tenure(rows, team_id='team', decision_at=at)


class CoachingTenureTests(unittest.TestCase):
    def test_elapsed_time_and_zone(self):
        result = get([row()], '2026-01-10T16:00:00-08:00')
        self.assertEqual(result['tenure_days'], 10)
        self.assertEqual(result['coach_id'], 'one')

    def test_interval_and_coverage_boundaries(self):
        self.assertEqual(get([row()], '2026-01-01T00:00:00Z')['tenure_days'], 0)
        self.assertIsNone(get([row(effective_end='2026-01-11T00:00:00Z')]))
        self.assertIsNotNone(get([row(coverage_through='2026-01-11T00:00:00Z')]))
        self.assertIsNone(get([row(coverage_through='2026-01-10T23:59:59Z')]))
        self.assertIsNone(get([row(effective_start='2026-01-12T00:00:00Z')]))

    def test_future_correction_does_not_leak(self):
        original = row()
        correction = row(coach_id='two', known_at='2026-01-12T00:00:00Z')
        self.assertEqual(get([original, correction]), get([original]))
        self.assertEqual(get([original, correction], '2026-01-13T00:00:00Z')['coach_id'], 'two')
        self.assertEqual(get([correction, original], '2026-01-13T00:00:00Z')['coach_id'], 'two')

    def test_future_assignment_and_other_team_ignored(self):
        other = row(assignment_id='b', team_id='rival', coach_id='other')
        future = row(assignment_id='c', known_at='2026-01-12T00:00:00Z', coach_id='future')
        self.assertEqual(get([row(), other, future]), get([row()]))

    def test_ambiguity(self):
        with self.assertRaises(ValueError):
            get([row(), row(coach_id='different')])
        with self.assertRaises(ValueError):
            get([row(), row(assignment_id='other', coach_id='different')])
        self.assertEqual(get([row(), row()]), get([row()]))

    def test_validation_and_missing(self):
        self.assertIsNone(get([]))
        for change in (dict(assignment_id=' '), dict(coach_id=''),
                       dict(known_at='2026-01-01'),
                       dict(effective_end='2026-01-01T00:00:00Z'),
                       dict(coverage_through='2025-12-31T00:00:00Z')):
            with self.subTest(change=change), self.assertRaises((ValueError, TypeError)):
                get([row(**change)])
        with self.assertRaises(ValueError):
            get([row()], '2026-01-11')

    def test_input_not_mutated(self):
        rows = [row()]
        saved = copy.deepcopy(rows)
        get(rows)
        self.assertEqual(rows, saved)


if __name__ == '__main__':
    unittest.main()
