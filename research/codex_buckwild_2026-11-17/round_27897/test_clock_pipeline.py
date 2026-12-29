import unittest
from datetime import datetime, timedelta, timezone
from clock_pipeline import game_states, walk_forward


def row(game, at, clock, home=7, away=3, period=1):
    return {'game_id':game, 'home_team':'H', 'away_team':'A', 'posteam':'H',
            'defteam':'A', 'posteam_score':home, 'defteam_score':away,
            'total_home_score':999, 'total_away_score':0, 'down':1, 'qtr':period,
            'game_seconds_remaining':clock, 'observed_at':at}


def make(game, date, outcome, rows, boundaries):
    return game_states(rows, game_id=game, kickoff_at=f'{date}T12:00:00+00:00',
        final_available_at=f'{date}T16:00:00+00:00', home_win=outcome,
        home_spread=-3.5, spread_is_pregame=True, spread_is_home_oriented=True,
        elapsed_boundaries=boundaries)


class PipelineTests(unittest.TestCase):
    def test_mapping_and_missing_boundary(self):
        rows = [row('a','2024-01-01T12:10:00+00:00',3300),
                row('a','2024-01-01T12:20:00+00:00',2800,10,3)]
        got = make('a','2024-01-01',1,rows,[300,800,2000])
        self.assertEqual(len(got),2)
        self.assertEqual([r['score_diff'] for r in got],[4,7])
        self.assertEqual(got[1]['observed_at'],'2024-01-01T12:20:00+00:00')
        self.assertEqual(got[0]['state_id'],'boundary:300')

    def test_duplicate_snap_and_boundaries_rejected(self):
        rows=[row('a','2024-01-01T12:10:00+00:00',3300)]
        for bounds in ([100,300], [100,100], [True], [3600]):
            with self.subTest(bounds=bounds), self.assertRaises(ValueError):
                make('a','2024-01-01',1,rows,bounds)

    def test_ordering_and_identity(self):
        a=row('a','2024-01-01T12:10:00+00:00',3300)
        bad=[row('b','2024-01-01T12:11:00+00:00',3200),
             row('a','2024-01-01T12:09:00+00:00',3200),
             row('a','2024-01-01T12:11:00+00:00',3400),
             row('a','2024-01-01T16:00:00+00:00',3200)]
        for b in bad:
            with self.subTest(b=b), self.assertRaises(ValueError):
                make('a','2024-01-01',1,[a,b],[300])

    def test_timed_walk_forward_integration(self):
        allrows=[]
        start=datetime(2024,1,1,tzinfo=timezone.utc)
        for i in range(5):
            d=(start+timedelta(days=i)).date().isoformat()
            allrows += make(str(i),d,i%2,[row(str(i),f'{d}T12:10:00+00:00',3300,7+i,3)],[300])
        predictions, folds=walk_forward(allrows,min_train_games=2)
        self.assertEqual(len(predictions),3)
        self.assertEqual(folds[0]['train_games'],['0','1'])
        self.assertEqual(folds[0]['test_games'],['2'])
        self.assertTrue(all(0 < p['clock'] < 1 for p in predictions))

if __name__ == '__main__':
    unittest.main()
