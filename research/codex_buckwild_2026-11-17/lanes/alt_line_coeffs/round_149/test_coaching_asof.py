import copy
import importlib.util
import unittest
from pathlib import Path

from coaching_asof import coach_tenure


def row(**changes):
    result = {'assignment_id': 'a1', 'team_id': 'A', 'coach_id': 'coach',
              'effective_start': '2021-01-01T00:00:00Z', 'effective_end': None,
              'known_at': '2021-01-02T00:00:00Z',
              'coverage_through': '2021-01-10T00:00:00Z'}
    result.update(changes)
    return result


class TestCoachingAsOf(unittest.TestCase):
    def test_team_correction_regression_and_old_behavior(self):
        spec = importlib.util.spec_from_file_location('old', Path(__file__).resolve().parent.parent / 'round_104/coaching_tenure.py')
        old = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(old)
        records = [row(), row(team_id='B', known_at='2021-01-05T00:00:00Z')]
        self.assertIsNotNone(old.coach_tenure(records, team_id='A', decision_at='2021-01-06T00:00:00Z'))
        self.assertIsNone(coach_tenure(records, team_id='A', decision_at='2021-01-06T00:00:00Z'))
        self.assertEqual(coach_tenure(records, team_id='B', decision_at='2021-01-06T00:00:00Z')['coach_id'], 'coach')
        self.assertEqual(coach_tenure(records, team_id='A', decision_at='2021-01-04T00:00:00Z')['coach_id'], 'coach')
        self.assertIsNone(coach_tenure(records, team_id='A', decision_at='2021-01-05T00:00:00Z'))

    def test_future_records_do_not_change_earlier_decision(self):
        a = row(); b = row(team_id='B', coach_id='other', known_at='2021-01-07T00:00:00Z')
        when = '2021-01-04T00:00:00Z'
        self.assertEqual(coach_tenure([a], team_id='A', decision_at=when), coach_tenure([a,b], team_id='A', decision_at=when))

    def test_equal_time_conflicts_and_duplicates(self):
        with self.assertRaises(ValueError):
            coach_tenure([row(), row(team_id='B')], team_id='A', decision_at='2021-01-04T00:00:00Z')
        newer = row(known_at='2021-01-03T00:00:00Z')
        for records in ([newer, row(), row(team_id='B')], [row(), row(team_id='B'), newer]):
            with self.assertRaises(ValueError):
                coach_tenure(records, team_id='A', decision_at='2021-01-04T00:00:00Z')
        self.assertIsNotNone(coach_tenure([row(), row()], team_id='A', decision_at='2021-01-04T00:00:00Z'))

    def test_active_overlap_and_end_boundary(self):
        first = row(effective_end='2021-01-06T00:00:00Z')
        second = row(assignment_id='a2', coach_id='second', effective_start='2021-01-05T00:00:00Z')
        with self.assertRaises(ValueError):
            coach_tenure([first, second], team_id='A', decision_at='2021-01-05T00:00:00Z')
        self.assertEqual(coach_tenure([first,second], team_id='A', decision_at='2021-01-06T00:00:00Z')['coach_id'], 'second')

    def test_coverage_boundary(self):
        self.assertIsNotNone(coach_tenure([row()], team_id='A', decision_at='2021-01-10T00:00:00Z'))
        self.assertIsNone(coach_tenure([row()], team_id='A', decision_at='2021-01-10T00:00:01Z'))

    def test_timezone_validation_and_no_mutation(self):
        data = [row()]; before = copy.deepcopy(data)
        out = coach_tenure(data, team_id='A', decision_at='2021-01-03T02:00:00+02:00')
        self.assertEqual(out['tenure_days'], 2)
        self.assertEqual(data, before)
        with self.assertRaises(ValueError): coach_tenure(data, team_id='A', decision_at='2021-01-03T00:00:00')
        with self.assertRaises(ValueError): coach_tenure([row(coverage_through='2021-01-01T00:00:00Z')], team_id='A', decision_at='2021-01-03T00:00:00Z')

if __name__ == '__main__': unittest.main()
