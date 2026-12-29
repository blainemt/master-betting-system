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

m = load('versioned_team155', HERE / 'versioned_team_results.py')
tf = load('team_fixture155', HERE.parent / 'round_101/test_team_total_adapter.py')
pf = load('player_fixture155', HERE.parent / 'round_152/test_versioned_appearances.py')
DECISION = '2025-01-20T17:00:00Z'


def inputs():
    args = tf.fixture()
    rows = [dict(row, team_result_id='r' + str(i)) for i, row in enumerate(args.pop('games'))]
    return args, rows


def player_inputs():
    args, appearances = pf.inputs()
    versions = [dict(row, team_result_id='r' + str(i)) for i, row in enumerate(args.pop('games'))]
    return args, versions, appearances


class TeamRevisions(unittest.TestCase):
    def test_score_correction_at_boundary_and_future_exclusion(self):
        args, rows = inputs()
        base = m.prepare_team(team_result_versions=rows, **args)
        correction = dict(rows[0], known_at=DECISION, points_for=101)
        future = dict(correction, known_at='2025-01-20T17:00:01Z', points_for=999)
        corrected = m.prepare_team(team_result_versions=rows + [future, correction], **args)
        self.assertEqual(base['prior_mean'], 65.5)
        self.assertEqual(corrected['prior_mean'], 69.5)
        self.assertEqual(base, m.prepare_team(team_result_versions=rows + [future], **args))
        self.assertEqual(corrected['base_p_no'], 1 - corrected['base_p_yes'])
        self.assertEqual(corrected, m.prepare_team(team_result_versions=list(reversed(rows + [future, correction])), **args))

    def test_team_and_game_move_before_filter(self):
        args, rows = inputs()
        moved = dict(rows[0], known_at=DECISION, team_id='C')
        self.assertEqual(m.prepare_team(team_result_versions=rows + [moved], **args)['prior_n'], 9)
        target = dict(rows[0], known_at=DECISION, game_id='target')
        self.assertEqual(m.prepare_team(team_result_versions=rows + [target], **args)['prior_n'], 9)
        self.assertEqual(m.prepare_team(team_result_versions=rows + [dict(moved, known_at='2025-01-20T17:00:01Z')], **args)['prior_n'], 10)

    def test_tombstone_conflicts_and_duplicate(self):
        args, rows = inputs()
        tomb = dict(team_result_id=rows[0]['team_result_id'], known_at=DECISION, deleted=True)
        self.assertEqual(m.prepare_team(team_result_versions=rows + [tomb, dict(tomb)], **args)['prior_n'], 9)
        self.assertEqual(m.prepare_team(team_result_versions=rows, **args), m.prepare_team(team_result_versions=rows + [copy.deepcopy(rows[0])], **args))
        superseding = dict(rows[0], known_at=DECISION, points_for=90)
        with self.assertRaisesRegex(ValueError, 'conflicting'):
            m.prepare_team(team_result_versions=rows + [dict(rows[0], points_for=3), superseding], **args)
        with self.assertRaises(ValueError):
            m.prepare_team(team_result_versions=rows + [dict(tomb, deleted='yes')], **args)

    def test_player_integration_propagates_correction_and_is_immutable(self):
        args, rows, appearances = player_inputs()
        coaches = [pf.f.assignment()]
        initial = m.prepare_player(team_result_versions=rows, appearance_versions=appearances, coach_assignments=coaches, **args)
        target_row = next(r for r in rows if r['team_id'] == 'B')
        corrected = dict(target_row, known_at=DECISION, points_against=200)
        original = copy.deepcopy((args, rows, appearances, coaches))
        changed = m.prepare_player(team_result_versions=rows + [corrected], appearance_versions=appearances, coach_assignments=coaches, **args)
        self.assertNotEqual(initial['team_features']['opponent_points_allowed_last15'], changed['team_features']['opponent_points_allowed_last15'])
        future = dict(corrected, known_at='2025-01-20T17:00:01Z')
        self.assertEqual(initial, m.prepare_player(team_result_versions=rows + [future], appearance_versions=appearances, coach_assignments=coaches, **args))
        self.assertEqual(changed['base_p_no'], 1 - changed['base_p_yes'])
        self.assertEqual((args, rows, appearances, coaches), original)

    def test_downstream_validation_and_timestamp_normalization(self):
        args, rows = inputs()
        same = dict(rows[0], known_at=rows[0]['known_at'].replace('Z', '+00:00'))
        self.assertEqual(m.prepare_team(team_result_versions=rows, **args), m.prepare_team(team_result_versions=rows + [same], **args))
        with self.assertRaises(ValueError):
            m.prepare_team(team_result_versions=rows + [dict(rows[0], team_result_id='another')], **args)
        with self.assertRaises(ValueError):
            m.prepare_team(team_result_versions=[dict(rows[0], known_at='2025-01-01T19:00:00Z')] + rows[1:], **args)
        with self.assertRaises(ValueError):
            m.select_versions(rows, decision_at='2025-01-20T17:00:00')
        with self.assertRaises(ValueError):
            m.prepare_team(team_result_versions=rows, games=[], **args)

if __name__ == '__main__':
    unittest.main()
