import copy
import importlib.util
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

m = load('roster157', HERE / 'roster_asof.py')
f = load('fixtures155', HERE.parent / 'round_155/test_versioned_team_results.py')
D = '2025-01-20T17:00:00Z'

def assignment(**changes):
    row = dict(assignment_id='a', player_id='P', team_id='A',
               known_at='2025-01-01T00:00:00Z',
               effective_from='2025-01-01T00:00:00Z', effective_until=None)
    row.update(changes)
    return row

def select(rows, player='P', team='A', at=D):
    return m.select_assignment(rows, player_id=player, team_id=team, decision_at=at)

class RosterTests(unittest.TestCase):
    def test_team_and_player_corrections_resolved_globally(self):
        row = assignment()
        team_move = assignment(known_at=D, team_id='B')
        with self.assertRaisesRegex(ValueError, 'another team'):
            select([row, team_move])
        self.assertEqual(select([row, team_move], team='B')['team_id'], 'B')
        self.assertEqual(select([row, team_move], at='2025-01-20T16:59:59Z')['team_id'], 'A')
        person_move = assignment(known_at=D, player_id='Q')
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            select([row, person_move])
        self.assertEqual(select([row, person_move], player='Q')['player_id'], 'Q')

    def test_effective_half_open_boundaries_and_corrections(self):
        start = assignment(effective_from=D)
        self.assertEqual(select([start])['player_id'], 'P')
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            select([start], at='2025-01-20T16:59:59Z')
        ended = assignment(effective_until=D)
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            select([ended])
        self.assertEqual(select([ended], at='2025-01-20T16:59:59Z')['team_id'], 'A')
        correction = assignment(known_at=D, effective_until=D)
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            select([assignment(), correction])
        self.assertEqual(select([assignment(), correction], at='2025-01-20T16:59:59Z')['team_id'], 'A')
        with self.assertRaisesRegex(ValueError, 'invalid effective'):
            select([assignment(effective_until='2025-01-01T00:00:00Z')])

    def test_tombstones_and_future(self):
        row = assignment()
        tomb = dict(assignment_id='a', known_at=D, deleted=True)
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            select([row, tomb, dict(tomb)])
        self.assertEqual(select([row, dict(tomb, known_at='2025-01-20T17:00:01Z')]), select([row]))
        with self.assertRaisesRegex(ValueError, 'boolean'):
            select([row, dict(tomb, deleted='yes')])

    def test_conflicts_duplicate_timezone_and_order(self):
        row = assignment()
        equivalent = dict(row, known_at='2024-12-31T16:00:00-08:00', effective_from='2024-12-31T16:00:00-08:00')
        self.assertEqual(select([row]), select([row, equivalent]))
        newer = assignment(known_at=D)
        with self.assertRaisesRegex(ValueError, 'conflicting'):
            select([row, dict(row, team_id='B'), newer])
        self.assertEqual(select([row, newer]), select([newer, row]))
        with self.assertRaisesRegex(ValueError, 'timezone-aware'):
            select([row], at='2025-01-20T17:00:00')

    def test_overlap_even_same_team_and_missing(self):
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            select([])
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            select([assignment(), assignment(assignment_id='b')])
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            select([assignment(), assignment(assignment_id='b', team_id='B')])

    def test_existing_integration_and_immutability(self):
        args, games, appearances = f.player_inputs()
        prior = args.pop('player_assignment')
        roster = [assignment(player_id=prior['player_id'], team_id=prior['team_id'])]
        coaches = [f.pf.f.assignment()]
        all_inputs = dict(team_result_versions=games, appearance_versions=appearances,
                          coach_assignments=coaches, **args)
        snapshot = copy.deepcopy((roster, all_inputs))
        expected = f.m.prepare_player(player_assignment=prior, **all_inputs)
        self.assertEqual(m.prepare_player(roster_versions=roster, **all_inputs), expected)
        future = dict(roster[0], known_at='2025-01-20T17:00:01Z', team_id='other')
        self.assertEqual(m.prepare_player(roster_versions=roster + [future], **all_inputs), expected)
        with self.assertRaisesRegex(ValueError, 'another team'):
            m.prepare_player(roster_versions=roster + [dict(future, known_at=D)], **all_inputs)
        self.assertEqual((roster, all_inputs), snapshot)
        with self.assertRaisesRegex(ValueError, 'unversioned'):
            m.prepare_player(roster_versions=roster, player_assignment=prior, **all_inputs)
        self.assertEqual(expected['base_p_no'], 1 - expected['base_p_yes'])

if __name__ == '__main__':
    unittest.main()
