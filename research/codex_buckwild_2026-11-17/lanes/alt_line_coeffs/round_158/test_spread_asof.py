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

m = load('spread158', HERE / 'spread_asof.py')
source = load('fixture102_158', HERE.parent / 'round_102/test_spread_adapter.py')


def fixture():
    f = source.fixture()
    f['team_result_versions'] = [dict(row, team_result_id=f'result-{i}') for i, row in enumerate(f.pop('games'))]
    f.pop('coaches')
    for item in f['coverage'].values():
        item['through_at'] = '2025-01-20T18:00:00Z'
    f['coach_assignments'] = [dict(assignment_id='assignment-A', team_id='A', coach_id='coach-A',
        effective_start='2024-01-01T00:00:00Z', effective_end=None,
        known_at='2024-01-02T00:00:00Z', coverage_through='2025-01-20T20:00:00Z')]
    return f


class TestSpreadAsOf(unittest.TestCase):
    def test_revision_receipt_boundary_and_future(self):
        f = fixture(); original = m.prepare(**f)
        changed = dict(f['team_result_versions'][0], known_at='2025-01-20T17:00:00Z', points_for=200)
        f['team_result_versions'].append(changed)
        f['decision_at'] = '2025-01-20T16:59:59Z'
        before = m.prepare(**f)
        f['decision_at'] = '2025-01-20T12:00:00-05:00'
        at = m.prepare(**f)
        self.assertEqual(before['prior_mean_margin'], original['prior_mean_margin'])
        self.assertNotEqual(at['prior_mean_margin'], before['prior_mean_margin'])
        f['decision_at'] = '2025-01-20T17:00:01Z'
        self.assertEqual(at['prior_mean_margin'], m.prepare(**f)['prior_mean_margin'])

    def test_target_and_team_reassignment_resolved_globally(self):
        f = fixture(); old = f['team_result_versions'][0]
        f['team_result_versions'].append(dict(old, game_id='target', known_at='2025-01-20T17:00:00Z'))
        x = m.prepare(**f)
        self.assertEqual(x['team_prior_n'], 9)
        f = fixture(); old = f['team_result_versions'][0]
        # Remove the overlapping B date so the corrected reassignment is unambiguous.
        f['team_result_versions'] = [r for r in f['team_result_versions'] if r['game_id'] != 'B1']
        f['team_result_versions'].append(dict(old, team_id='B', known_at='2025-01-20T17:00:00Z'))
        x = m.prepare(**f)
        self.assertEqual((x['team_prior_n'], x['opponent_prior_n']), (9, 10))

    def test_tombstone_future_cutoff_and_history_minimum(self):
        f = fixture(); original = m.prepare(**f)
        for row in f['team_result_versions'][:8:2]:
            f['team_result_versions'].append(dict(team_result_id=row['team_result_id'], known_at='2025-01-20T18:00:00Z', deleted=True))
        self.assertEqual(original, m.prepare(**f))
        for row in f['team_result_versions'][-4:]: row['known_at'] = '2025-01-20T17:00:00Z'
        with self.assertRaises(ValueError): m.prepare(**f)

    def test_conflicts_and_duplicates(self):
        f = fixture(); original = m.prepare(**f); row = f['team_result_versions'][0]
        f['team_result_versions'].append(dict(row))
        self.assertEqual(original, m.prepare(**f))
        f['team_result_versions'].append(dict(row, points_for=999))
        with self.assertRaises(ValueError): m.prepare(**f)

    def test_coach_correction_and_overlap(self):
        f = fixture(); original = f['coach_assignments'][0]
        f['coach_assignments'].append(dict(original, team_id='B', known_at='2025-01-20T17:00:00Z'))
        f['decision_at'] = '2025-01-20T16:59:59Z'
        self.assertEqual(m.prepare(**f)['team_coaching']['coach_id'], 'coach-A')
        f['decision_at'] = '2025-01-20T17:00:00Z'
        result = m.prepare(**f)
        self.assertIsNone(result['team_coaching'])
        self.assertEqual(result['opponent_coaching']['coach_id'], 'coach-A')
        self.assertNotIn('coach_id', result['team_features'])
        f['coach_assignments'].append(dict(original, assignment_id='other', team_id='B'))
        with self.assertRaises(ValueError): m.prepare(**f)

    def test_team_swap_input_rejection_and_immutability(self):
        f = fixture(); saved = copy.deepcopy(f); a = m.prepare(**f)
        self.assertEqual(f, saved)
        f.update(team='B', opponent='A', line=-f['line'])
        b = m.prepare(**f)
        self.assertAlmostEqual(a['base_p_yes'], b['base_p_no'])
        self.assertEqual(a['team_coaching'], b['opponent_coaching'])
        self.assertEqual(a['team_features'], b['opponent_features'])
        for key in ('games', 'coaches'):
            bad = dict(f, **{key: []})
            with self.assertRaises(ValueError): m.prepare(**bad)

if __name__ == '__main__': unittest.main()
