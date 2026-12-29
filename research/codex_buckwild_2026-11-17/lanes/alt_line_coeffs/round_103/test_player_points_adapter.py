import importlib.util
from copy import deepcopy
from math import erfc, sqrt
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('player_points_adapter', Path(__file__).with_name('player_points_adapter.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def fixture():
    games, appearances = [], []
    for n in range(1, 11):
        day = f'2025-01-{n:02}'
        for team in ('A', 'B'):
            games.append(dict(game_id=f'{team}{n}', team_id=team, game_date=day,
                end_at=f'{day}T20:00:00Z', known_at=f'{day}T21:00:00Z',
                points_for=60+n, points_against=55+n))
        appearances.append(dict(player_id='P', team_id='A', game_id=f'A{n}', game_date=day,
            end_at=f'{day}T20:00:00Z', known_at=f'{day}T21:00:00Z', points=n, minutes=25))
    return dict(appearances=appearances, games=games, coaches=[], player_id='P',
        player_coverage={'start_date':'2024-10-01', 'through_at':'2025-01-20T17:00:00Z'},
        player_assignment={'player_id':'P', 'team_id':'A', 'known_at':'2025-01-20T16:00:00Z'},
        team_coverage={t:{'start_date':'2024-12-01', 'through_at':'2025-01-20T17:00:00Z'} for t in ('A','B')},
        game_id='target', team='A', opponent='B', game_date='2025-01-20',
        decision_at='2025-01-20T17:00:00Z', tip_at='2025-01-20T19:00:00Z',
        league_timezone='UTC', line=7.5)


class Tests(unittest.TestCase):
    def test_formula_and_features(self):
        x = m.prepare(**fixture())
        self.assertEqual(x['prior_n'], 10)
        self.assertEqual(x['prior_mean'], 5.5)
        self.assertEqual(x['prior_sd_floored'], 5)
        self.assertAlmostEqual(x['base_p_yes'], .5 * erfc(2 / (5 * sqrt(2))))
        self.assertEqual(x['base_p_no'], 1-x['base_p_yes'])
        self.assertEqual(x['player_features']['player_prior_appearances'], 10)
        self.assertEqual(x['team_features']['opponent_prior_games'], 10)

    def test_future_target_other_and_order(self):
        f = fixture(); expected = m.prepare(**f)
        a = deepcopy(f['appearances'][0]); a.update(game_id='future', game_date='2025-01-21', points=999)
        b = deepcopy(a); b.update(game_id='target', game_date='2025-01-19')
        c = deepcopy(a); c.update(player_id='other', game_date='2025-01-19')
        f['appearances'] = list(reversed(f['appearances'])) + [a, b, c]
        self.assertEqual(expected, m.prepare(**f))
        f['appearances'][0]['points'] = 100
        self.assertNotEqual(expected['base_p_yes'], m.prepare(**f)['base_p_yes'])

    def test_late_and_bad_chronology(self):
        for end, known in [('2025-01-19T20:00:00Z','2025-01-20T18:00:00Z'),
                           ('2025-01-20T18:00:00Z','2025-01-20T19:00:00Z'),
                           ('2025-01-19T20:00:00Z','2025-01-19T19:00:00Z'),
                           ('2025-01-18T20:00:00Z','2025-01-19T20:00:00Z')]:
            f = fixture(); f['appearances'].append(dict(player_id='P', team_id='A', game_id='late',
                game_date='2025-01-19', end_at=end, known_at=known, points=3, minutes=8))
            with self.subTest(end=end, known=known), self.assertRaises(ValueError): m.prepare(**f)

    def test_assignment_and_coverage(self):
        for field, key, value in [('player_assignment','known_at','2025-01-20T18:00:00Z'),
                                  ('player_assignment','team_id','B'), ('player_assignment','player_id','Q'),
                                  ('player_coverage','start_date','2024-11-01'),
                                  ('player_coverage','through_at','2025-01-20T16:59:59Z'),
                                  ('player_coverage','through_at','2025-01-20T17:00:00')]:
            f = fixture(); f[field][key] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError): m.prepare(**f)
        f = fixture(); f['decision_at'] = f['tip_at']
        with self.assertRaises(ValueError): m.prepare(**f)

    def test_ambiguous_insufficient_and_dnp(self):
        f = fixture(); f['appearances'].append(deepcopy(f['appearances'][0]))
        with self.assertRaises(ValueError): m.prepare(**f)
        f = fixture(); a = deepcopy(f['appearances'][0]); a['game_id'] = 'different'; f['appearances'].append(a)
        with self.assertRaises(ValueError): m.prepare(**f)
        f = fixture(); f['appearances'] = f['appearances'][:6]
        with self.assertRaises(ValueError): m.prepare(**f)
        f = fixture(); f['appearances'][0]['minutes'] = 0
        with self.assertRaises(ValueError): m.prepare(**f)

    def test_line_extremes_team_and_coach(self):
        for line in (True, -0.5, 2, 2.25, float('nan')):
            f = fixture(); f['line'] = line
            with self.subTest(line=line), self.assertRaises(ValueError): m.prepare(**f)
        f = fixture(); f['line'] = 10000.5
        f['coaches'] = [dict(team_id='A', coach_id='old', known_at='2025-01-19T00:00:00Z'),
                        dict(team_id='A', coach_id='future', known_at='2025-01-20T18:00:00Z')]
        x = m.prepare(**f)
        self.assertEqual(x['base_p_yes'], .001)
        self.assertEqual(x['team_features']['coach_id'], 'old')
        f['team_coverage']['B']['through_at'] = '2025-01-20T16:00:00Z'
        with self.assertRaises(ValueError): m.prepare(**f)

if __name__ == '__main__': unittest.main()
