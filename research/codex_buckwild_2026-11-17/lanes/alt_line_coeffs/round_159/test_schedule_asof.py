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

m = load('schedule159', HERE / 'schedule_asof.py')
base = load('fixture158_159', HERE.parent / 'round_158/test_spread_asof.py')

def row(event='past', team='A', opponent='C', start='2025-01-20T02:00:00Z',
        end='2025-01-20T04:00:00Z', known='2025-01-20T04:00:00Z', status='final'):
    return dict(event_id=event, team_id=team, opponent_id=opponent, start_at=start,
                end_at=end, known_at=known, status=status)

def args():
    f = base.fixture()
    f['league_timezone'] = 'America/Los_Angeles'
    f['schedule_versions'] = [row()]
    f['schedule_coverage'] = {tid: dict(start_date='2025-01-14', through_at='2025-01-20T18:00:00Z') for tid in ('A', 'B')}
    return f

class ScheduleTests(unittest.TestCase):
    def test_local_midnight_correction_and_receipt_boundary(self):
        f = args(); original = f['schedule_versions'][0]
        self.assertEqual(m.prepare(**f)['team_features']['b2b'], 1)
        f['schedule_versions'].append(dict(original, team_id='B', start_at='2025-01-19T02:00:00Z', end_at='2025-01-19T04:00:00Z', known_at='2025-01-20T17:00:00Z'))
        f['decision_at'] = '2025-01-20T16:59:59Z'
        self.assertEqual(m.prepare(**f)['team_features']['b2b'], 1)
        f['decision_at'] = '2025-01-20T17:00:00Z'
        x = m.prepare(**f)
        self.assertEqual((x['team_features']['b2b'], x['opponent_features']['b2b']), (0, 0))
        self.assertEqual(x['opponent_features']['games_last_6_days'], 1)
        f['decision_at'] = '2025-01-20T17:00:01Z'
        self.assertEqual(m.prepare(**f)['opponent_features']['games_last_6_days'], 1)

    def test_status_target_and_tombstone(self):
        f = args(); r = f['schedule_versions'][0]
        for status in ('scheduled', 'postponed', 'cancelled'):
            f['schedule_versions'] = [dict(r, status=status)]
            self.assertEqual(m.prepare(**f)['team_features']['games_last_6_days'], 0)
        f['schedule_versions'] = [dict(r, event_id=f['game_id'])]
        self.assertEqual(m.prepare(**f)['team_features']['b2b'], 0)
        f['schedule_versions'] = [r, dict(event_id='past', known_at='2025-01-20T17:00:00Z', deleted=True)]
        self.assertEqual(m.prepare(**f)['team_features']['b2b'], 0)
        f['schedule_versions'][-1]['known_at'] = '2025-01-20T17:00:01Z'
        self.assertEqual(m.prepare(**f)['team_features']['b2b'], 1)

    def test_timing_and_coverage(self):
        f = args(); r = f['schedule_versions'][0]
        for update in (dict(end_at='2025-01-20T18:00:00Z'), dict(known_at='2025-01-20T03:59:59Z'), dict(end_at='2025-01-20T01:00:00Z'), dict(start_at='2025-01-20T02:00:00')):
            f['schedule_versions'] = [dict(r, **update)]
            with self.assertRaises(ValueError): m.prepare(**f)
        f['schedule_versions'] = [r]
        f['schedule_coverage']['A']['start_date'] = '2025-01-15'
        with self.assertRaises(ValueError): m.prepare(**f)
        f['schedule_coverage']['A']['start_date'] = '2025-01-14'
        f['schedule_coverage']['A']['through_at'] = '2025-01-20T16:59:59Z'
        with self.assertRaises(ValueError): m.prepare(**f)
        del f['schedule_coverage']['A']
        with self.assertRaises(KeyError): m.prepare(**f)

    def test_final_at_decision_and_future_target_dates(self):
        f = args()
        f['schedule_versions'] = [row(end='2025-01-20T17:00:00Z', known='2025-01-20T17:00:00Z')]
        self.assertEqual(m.prepare(**f)['team_features']['b2b'], 1)
        f['schedule_versions'].append(row(event='future-day', start='2025-01-20T09:00:00Z', end='2025-01-20T12:00:00Z', known='2025-01-20T12:00:00Z'))
        self.assertEqual(m.prepare(**f)['team_features']['games_last_6_days'], 1)

    def test_duplicates_conflicts_and_collision(self):
        f = args(); r = f['schedule_versions'][0]
        f['schedule_versions'].append(dict(r)); self.assertEqual(m.prepare(**f)['team_features']['b2b'], 1)
        f['schedule_versions'].append(dict(r, team_id='B'))
        with self.assertRaises(ValueError): m.prepare(**f)
        f['schedule_versions'] = [r, dict(r, event_id='another')]
        with self.assertRaises(ValueError): m.prepare(**f)
        f['schedule_versions'] = [dict(r, opponent_id='A')]
        with self.assertRaises(ValueError): m.prepare(**f)

    def test_swap_baseline_score_independence_and_immutability(self):
        f = args(); old = copy.deepcopy(f); x = m.prepare(**f)
        self.assertEqual(f, old)
        original = m._spread.prepare(**{k: v for k, v in f.items() if k not in ('schedule_versions', 'schedule_coverage')})
        self.assertEqual(x['base_p_yes'], original['base_p_yes'])
        f['team_result_versions'][0]['points_for'] += 20
        self.assertEqual(x['team_features']['b2b'], m.prepare(**f)['team_features']['b2b'])
        f = args(); f.update(team='B', opponent='A', line=-f['line']); y = m.prepare(**f)
        self.assertAlmostEqual(x['base_p_yes'], y['base_p_no'])
        self.assertEqual(x['team_features'], y['opponent_features'])

if __name__ == '__main__': unittest.main()
