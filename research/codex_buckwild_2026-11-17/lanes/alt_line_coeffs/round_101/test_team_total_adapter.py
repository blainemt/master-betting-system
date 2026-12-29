import importlib.util
import math
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('adapter101', Path(__file__).with_name('team_total_adapter.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def fixture():
    games = []
    for n in range(1, 11):
        for team in ('A', 'B'):
            day = f'2025-01-{n:02}'
            games.append(dict(game_id=f'{team}{n}', team_id=team, game_date=day,
                              end_at=f'{day}T20:00:00Z', known_at=f'{day}T21:00:00Z',
                              points_for=60+n, points_against=55+n))
    return dict(games=games, coaches=[], coverage={t: {'start_date':'2024-12-01', 'through_at':'2025-01-20T17:00:00Z'} for t in ('A','B')},
                game_id='target', team='A', opponent='B', game_date='2025-01-20',
                decision_at='2025-01-20T17:00:00Z', tip_at='2025-01-20T19:00:00Z',
                league_timezone='UTC', line=65.5)


class Tests(unittest.TestCase):
    def test_baseline_and_complement(self):
        x = m.prepare(**fixture())
        self.assertEqual(x['prior_n'], 10)
        self.assertEqual(x['prior_mean'], 65.5)
        self.assertEqual(x['prior_sd_floored'], 10)
        self.assertAlmostEqual(x['base_p_yes'], .5)
        self.assertAlmostEqual(x['base_p_yes'] + x['base_p_no'], 1)
        self.assertEqual(x['features']['team_prior_games'], 10)

    def test_future_and_target_rows_excluded(self):
        f = fixture()
        a = m.prepare(**f)
        for gid, date, end, known in [('future','2025-01-21','2025-01-21T20:00:00Z','2025-01-21T21:00:00Z'),
                                     ('target','2025-01-19','2025-01-19T20:00:00Z','2025-01-19T21:00:00Z')]:
            f['games'].append(dict(game_id=gid, team_id='A', game_date=date, end_at=end, known_at=known, points_for=99999, points_against=0))
        self.assertEqual(a, m.prepare(**f))
        f['games'][0]['points_for'] = 500
        self.assertNotEqual(a['base_p_yes'], m.prepare(**f)['base_p_yes'])

    def test_late_score_or_unfinished_game_contradicts_coverage(self):
        for end, known in [('2025-01-19T20:00:00Z','2025-01-20T18:00:00Z'),
                           ('2025-01-20T18:00:00Z','2025-01-20T19:00:00Z')]:
            f = fixture()
            f['games'].append(dict(game_id='late', team_id='A', game_date='2025-01-19',
                                   end_at=end, known_at=known, points_for=999, points_against=0))
            with self.assertRaises(ValueError): m.prepare(**f)

    def test_bad_decision_and_coverage(self):
        f = fixture(); f['decision_at'] = f['tip_at']
        with self.assertRaises(ValueError): m.prepare(**f)
        f = fixture(); f['coverage']['A']['start_date'] = '2024-12-21'
        with self.assertRaises(ValueError): m.prepare(**f)
        f = fixture(); f['coverage']['B']['through_at'] = '2025-01-20T16:59:59Z'
        with self.assertRaises(ValueError): m.prepare(**f)
        f = fixture(); f['tip_at'] = '2025-01-21T00:00:00Z'
        with self.assertRaises(ValueError): m.prepare(**f)

    def test_reject_ambiguous_and_non_half_lines(self):
        f = fixture(); f['games'].append(dict(f['games'][0]))
        with self.assertRaises(ValueError): m.prepare(**f)
        f = fixture(); f['games'].append(dict(f['games'][0], game_id='other'))
        with self.assertRaises(ValueError): m.prepare(**f)
        for line in (65, 65.25, float('nan'), True):
            f = fixture(); f['line'] = line
            with self.assertRaises(ValueError): m.prepare(**f)
        f = fixture(); f['games'][0]['known_at'] = '2025-01-01T19:00:00Z'
        with self.assertRaises(ValueError): m.prepare(**f)

    def test_missing_opponent_and_coach_cutoff(self):
        f = fixture(); f['games'] = [g for g in f['games'] if g['team_id'] == 'A']
        f['coaches'] = [dict(team_id='A', coach_id='old', known_at='2025-01-19T00:00:00Z'),
                        dict(team_id='A', coach_id='future', known_at='2025-01-20T18:00:00Z')]
        x = m.prepare(**f)
        self.assertEqual(x['features']['coach_id'], 'old')
        self.assertIsNone(x['features']['opponent_points_allowed_last15'])
        self.assertEqual(x['features']['opponent_prior_games'], 0)

    def test_insufficient_and_extreme_probability(self):
        f = fixture(); f['games'] = [g for g in f['games'] if g['team_id'] != 'A' or int(g['game_date'][-2:]) <= 6]
        with self.assertRaises(ValueError): m.prepare(**f)
        f = fixture(); f['line'] = 10000.5
        x = m.prepare(**f)
        self.assertEqual(x['base_p_yes'], .001)
        self.assertTrue(math.isfinite(x['base_p_no']))

if __name__ == '__main__': unittest.main()
