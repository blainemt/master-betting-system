import importlib.util
from copy import deepcopy
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

m = load('integrated', HERE / 'integrated_features.py')
fixtures = load('r103_tests', HERE.parent / 'round_103' / 'test_player_points_adapter.py')


def coach():
    return dict(team_id='A', assignment_id='a1', coach_id='C',
                effective_start='2025-01-10T17:00:00Z', effective_end=None,
                known_at='2025-01-10T17:00:00Z', coverage_through='2025-01-20T17:00:00Z')


class Tests(unittest.TestCase):
    def test_integration_and_complement(self):
        f = fixtures.fixture()
        result = m.prepare(coach_assignments=[coach()], **f)
        self.assertEqual(result['coaching']['coach_id'], 'C')
        self.assertEqual(result['coaching']['tenure_days'], 10)
        self.assertEqual(result['base_p_no'], 1 - result['base_p_yes'])
        self.assertEqual(result['player_features']['player_prior_appearances'], 10)
        self.assertNotIn('coach_id', result['team_features'])

    def test_future_correction_other_team_and_stale_unversioned(self):
        f = fixtures.fixture(); original = m.prepare(coach_assignments=[coach()], **f)
        later = dict(coach(), coach_id='X', known_at='2025-01-20T18:00:00Z',
                     coverage_through='2025-01-21T00:00:00Z')
        other = dict(coach(), team_id='B', assignment_id='b', coach_id='Y')
        f['coaches'] = [dict(team_id='A', coach_id='STALE', known_at='2025-01-19T00:00:00Z')]
        self.assertEqual(original, m.prepare(coach_assignments=[other, later, coach()], **f))

    def test_missing_and_coverage(self):
        f = fixtures.fixture()
        self.assertIsNone(m.prepare(coach_assignments=[], **f)['coaching'])
        c = dict(coach(), coverage_through='2025-01-19T17:00:00Z')
        self.assertIsNone(m.prepare(coach_assignments=[c], **f)['coaching'])

    def test_conflicts_fail_closed(self):
        f = fixtures.fixture(); c = coach()
        for bad in (dict(c, assignment_id='a2', coach_id='D'), dict(c, coach_id='D')):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                m.prepare(coach_assignments=[c, bad], **f)

    def test_target_and_future_outcomes_cannot_leak(self):
        f = fixtures.fixture(); expected = m.prepare(coach_assignments=[coach()], **f)
        a = deepcopy(f['appearances'][0]); a.update(game_id='target', game_date='2025-01-19', points=999)
        b = deepcopy(a); b.update(game_id='future', game_date='2025-01-21')
        f['appearances'].extend([a, b])
        self.assertEqual(expected, m.prepare(coach_assignments=[coach()], **f))

    def test_late_prior_result_still_rejected(self):
        f = fixtures.fixture(); a = deepcopy(f['appearances'][0])
        a.update(game_id='late', game_date='2025-01-19', end_at='2025-01-19T20:00:00Z',
                 known_at='2025-01-20T18:00:00Z')
        f['appearances'].append(a)
        with self.assertRaises(ValueError):
            m.prepare(coach_assignments=[coach()], **f)
        f = fixtures.fixture(); g = deepcopy(f['games'][0]); g.update(game_id='late',
            game_date='2025-01-19', end_at='2025-01-19T20:00:00Z', known_at='2025-01-20T18:00:00Z')
        f['games'].append(g)
        with self.assertRaises(ValueError):
            m.prepare(coach_assignments=[coach()], **f)

if __name__ == '__main__': unittest.main()
