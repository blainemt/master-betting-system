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

m = load('versioned152', HERE / 'versioned_appearances.py')
f = load('fixture151', HERE.parent / 'round_151/test_integrated_features.py')
DECISION = '2025-01-20T17:00:00Z'


def inputs():
    args = f.inputs()
    appearances = args.pop('appearances')
    rows = [dict(row, appearance_id='id' + str(i)) for i, row in enumerate(appearances)]
    return args, rows


def result(args, rows):
    return m.prepare(appearance_versions=rows, coach_assignments=[f.assignment()], **args)


class RevisionTests(unittest.TestCase):
    def test_correction_receipt_boundary_and_order(self):
        args, rows = inputs()
        original = result(args, rows)
        corrected = dict(rows[0], known_at=DECISION, points=31)
        later = dict(corrected, known_at='2025-01-20T17:00:01Z', points=999)
        updated = result(args, rows + [later, corrected])
        self.assertEqual(updated['prior_mean'], 8.5)
        self.assertEqual(updated, result(args, list(reversed(rows + [later, corrected]))))
        self.assertEqual(original, result(args, rows + [later]))
        self.assertEqual(updated['base_p_no'], 1 - updated['base_p_yes'])
        self.assertEqual(updated['coaching']['coach_id'], 'C')

    def test_correction_moves_player_before_filtering(self):
        args, rows = inputs()
        moved = dict(rows[0], known_at=DECISION, player_id='Q')
        x = result(args, rows + [moved])
        self.assertEqual(x['prior_n'], 9)
        self.assertEqual(x['prior_mean'], 6)
        self.assertEqual(x['player_features']['player_prior_appearances'], 9)
        future = dict(moved, known_at='2025-01-20T17:00:01Z')
        self.assertEqual(result(args, rows), result(args, rows + [future]))

    def test_correction_moves_game_to_target(self):
        args, rows = inputs()
        moved = dict(rows[0], known_at=DECISION, game_id='target')
        self.assertEqual(result(args, rows + [moved])['prior_n'], 9)

    def test_tombstone_and_duplicate_versions(self):
        args, rows = inputs()
        tomb = dict(appearance_id=rows[0]['appearance_id'], known_at=DECISION, deleted=True)
        self.assertEqual(result(args, rows + [tomb, dict(tomb)])['prior_n'], 9)
        self.assertEqual(result(args, rows + [copy.deepcopy(rows[0])]), result(args, rows))
        self.assertEqual(result(args, rows + [dict(tomb, known_at='2025-01-20T17:00:01Z')]), result(args, rows))

    def test_same_receipt_conflict_even_if_superseded(self):
        args, rows = inputs()
        bad = dict(rows[0], points=4)
        newer = dict(rows[0], known_at=DECISION, points=3)
        with self.assertRaisesRegex(ValueError, 'conflicting'):
            result(args, rows + [bad, newer])
        with self.assertRaisesRegex(ValueError, 'conflicting'):
            result(args, rows + [dict(appearance_id=rows[0]['appearance_id'], known_at=rows[0]['known_at'], deleted=True)])

    def test_distinct_ids_same_player_game_fails(self):
        args, rows = inputs()
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            result(args, rows + [dict(rows[0], appearance_id='other')])

    def test_future_target_rows_and_inputs_unchanged(self):
        args, rows = inputs()
        expected = result(args, rows)
        target = dict(rows[0], appearance_id='target-id', game_id='target', game_date='2025-01-20', points=999)
        future = dict(rows[0], appearance_id='future-id', game_id='future', game_date='2025-01-21', points=999)
        records = rows + [target, future, {'known_at':'2025-01-20T17:00:01Z'}]
        before = copy.deepcopy((args, records))
        self.assertEqual(expected, result(args, records))
        self.assertEqual((args, records), before)

    def test_validation_chronology_and_timezones(self):
        args, rows = inputs()
        for changes in ({'known_at':'2025-01-20T17:00:00'}, {'appearance_id':''}, {'deleted':'yes'},
                        {'known_at':'2025-01-01T19:00:00Z'}):
            bad = copy.deepcopy(rows); bad[0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                result(args, bad)
        a = dict(rows[0], known_at='2025-01-01T21:00:00+00:00')
        self.assertEqual(result(args, rows), result(args, rows + [a]))
        with self.assertRaises(ValueError):
            m.prepare(appearance_versions=rows, coach_assignments=[], appearances=rows, **args)


if __name__ == '__main__':
    unittest.main()
