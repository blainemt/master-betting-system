import importlib.util
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('spread', HERE / 'spread_adapter.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
spec = importlib.util.spec_from_file_location('fixture101', HERE.parent / 'round_101' / 'test_team_total_adapter.py')
fixture_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture_module)


def fixture():
    f = fixture_module.fixture()
    f['line'] = 0.5
    for row in f['games']:
        if row['team_id'] == 'B':
            row['points_for'] -= 10
    return f


class SpreadTests(unittest.TestCase):
    def test_baseline_and_mirrored_team_swap(self):
        f = fixture()
        a = m.prepare(**f)
        self.assertEqual(a['prior_mean_margin'], 5)
        self.assertEqual(a['prior_sd_floored'], 14)
        self.assertGreater(a['base_p_yes'], .5)
        self.assertAlmostEqual(a['base_p_yes'] + a['base_p_no'], 1)
        f.update(team='B', opponent='A', line=-.5)
        b = m.prepare(**f)
        self.assertAlmostEqual(a['base_p_yes'], b['base_p_no'])
        self.assertEqual(a['team_features'], b['opponent_features'])

    def test_future_and_target_ignored_but_prior_matters(self):
        f = fixture(); a = m.prepare(**f)
        for gid, day in [('future', '2025-01-21'), ('target', '2025-01-19')]:
            f['games'].append(dict(game_id=gid, team_id='A', game_date=day,
                                   end_at=day+'T20:00:00Z', known_at=day+'T21:00:00Z',
                                   points_for=999, points_against=0))
        self.assertEqual(a, m.prepare(**f))
        f['games'][0]['points_for'] += 10
        self.assertNotEqual(a['base_p_yes'], m.prepare(**f)['base_p_yes'])

    def test_late_or_missing_coverage_fails(self):
        f = fixture()
        f['games'][0]['known_at'] = '2025-01-20T18:00:00Z'
        with self.assertRaises(ValueError): m.prepare(**f)
        f = fixture(); f['coverage']['B']['through_at'] = '2025-01-20T16:00:00Z'
        with self.assertRaises(ValueError): m.prepare(**f)
        f = fixture(); f['decision_at'] = f['tip_at']
        with self.assertRaises(ValueError): m.prepare(**f)

    def test_insufficient_and_same_day_ambiguity(self):
        f = fixture(); f['games'] = [r for r in f['games'] if r['team_id'] != 'B' or int(r['game_date'][-2:]) <= 6]
        with self.assertRaises(ValueError): m.prepare(**f)
        f = fixture(); f['games'].append(dict(f['games'][0], game_id='duplicate-date'))
        with self.assertRaises(ValueError): m.prepare(**f)

    def test_coaches_for_both_teams_respect_decision(self):
        f = fixture(); f['coaches'] = [dict(team_id=t, coach_id=t+'old', known_at='2025-01-19T00:00:00Z') for t in ('A', 'B')]
        f['coaches'].append(dict(team_id='B', coach_id='future', known_at='2025-01-20T18:00:00Z'))
        a = m.prepare(**f)
        self.assertEqual(a['team_features']['coach_id'], 'Aold')
        self.assertEqual(a['opponent_features']['coach_id'], 'Bold')

    def test_line_validation_and_extremes(self):
        for line in [0, 1.25, float('nan'), True, float('inf')]:
            f = fixture(); f['line'] = line
            with self.assertRaises(ValueError): m.prepare(**f)
        for line, expected in [(10000.5, .001), (-10000.5, .999)]:
            f = fixture(); f['line'] = line
            self.assertEqual(m.prepare(**f)['base_p_yes'], expected)

if __name__ == '__main__': unittest.main()
