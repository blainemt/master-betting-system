import copy
import importlib.util
import math
import pathlib
import unittest
from scenario_guard import check_formula, fixture

legacy_path = pathlib.Path(__file__).resolve().parents[1] / 'round_141' / 'grading_primitives.py'
spec = importlib.util.spec_from_file_location('legacy141', legacy_path)
legacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy)


class ScenarioIntegrity(unittest.TestCase):
    def test_correct_fixture(self):
        row = fixture()
        self.assertEqual(legacy.validate([row], {'synthetic':'yes'}), 0)
        self.assertTrue(check_formula(row))

    def test_wrong_no_probability_passes_legacy_but_not_guard(self):
        row = fixture()
        row['scenarios']['+0.08_NO']['p'] = 0.9
        self.assertEqual(legacy.validate([row], {'synthetic':'yes'}), 0)
        with self.assertRaises(ValueError): check_formula(row)

    def test_wrong_coefficient_sign_passes_legacy_but_not_guard(self):
        row = fixture()
        row['scenarios']['+0.08_YES']['p'] = row['scenarios']['-0.08_YES']['p']
        row['scenarios']['+0.08_NO']['p'] = row['scenarios']['-0.08_NO']['p']
        self.assertEqual(legacy.validate([row], {'synthetic':'yes'}), 0)
        with self.assertRaises(ValueError): check_formula(row)

    def test_mismatched_exposure_detected_when_probabilities_unchanged(self):
        row = fixture()
        row['exposure'] = 2
        self.assertEqual(legacy.validate([row], {'synthetic':'yes'}), 0)
        with self.assertRaises(ValueError): check_formula(row)

    def test_mathematically_consistent_substitution_cannot_be_detected(self):
        row = fixture()
        wrong = copy.deepcopy(row)
        wrong['exposure'] = 2
        from scenario_guard import scenario
        for c in (-.08, .08):
            p = scenario(wrong['mid'], 2, c)
            wrong['scenarios'][f'{c:+.2f}_YES']['p'] = p
            wrong['scenarios'][f'{c:+.2f}_NO']['p'] = 1-p
        self.assertTrue(check_formula(wrong))  # external source custody is indispensable

    def test_invalid_values(self):
        for value in (float('nan'), float('inf'), -0.1, True):
            row=fixture(); row['mid']=value
            with self.assertRaises(ValueError): check_formula(row)
        for value in (0, 3, True, 1.0):
            row=fixture(); row['exposure']=value
            with self.assertRaises(ValueError): check_formula(row)
        row=fixture(); row['scenarios']['+0.08_YES']['p']=math.nan
        with self.assertRaises(ValueError): check_formula(row)

if __name__ == '__main__': unittest.main()
