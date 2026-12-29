import unittest
from preplay_clock import pre_snap_state, select_states

ARGS = dict(home_spread=-3.5, spread_is_pregame=True, spread_is_home_oriented=True)

def row(**changes):
    result = dict(game_id='synthetic', home_team='H', away_team='A', posteam='H',
                  defteam='A', posteam_score=7, defteam_score=3,
                  total_home_score=13, total_away_score=3, down=2, qtr=2,
                  game_seconds_remaining=2000)
    result.update(changes)
    return result

class PreplayTests(unittest.TestCase):
    def test_home_scoring_play_does_not_leak(self):
        first = pre_snap_state(row(), **ARGS)
        second = pre_snap_state(row(total_home_score=99, total_away_score=91), **ARGS)
        self.assertEqual(first, second)
        self.assertEqual(first['score_diff'], 4)
        self.assertEqual(first['home_possession'], 1)

    def test_away_possession_maps_scores(self):
        result = pre_snap_state(row(posteam='A', defteam='H', posteam_score=10,
                                    defteam_score=17, total_away_score=16), **ARGS)
        self.assertEqual(result['score_diff'], 7)
        self.assertEqual(result['home_possession'], 0)

    def test_missing_and_inconsistent_inputs_fail_closed(self):
        for changes in (dict(defteam='H'), dict(defteam=None), dict(posteam='X'),
                        dict(posteam_score=None), dict(defteam_score=-1),
                        dict(posteam_score=2.5)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                pre_snap_state(row(**changes), **ARGS)
        with self.assertRaises(ValueError):
            pre_snap_state(row(), **{**ARGS, 'spread_is_pregame': False})

    def test_selection_maps_each_play_before_boundaries(self):
        rows = [row(qtr=1, game_seconds_remaining=3500),
                row(qtr=2, game_seconds_remaining=2000, posteam='A', defteam='H',
                    posteam_score=10, defteam_score=17, total_home_score=24)]
        states = select_states(rows, game_id='synthetic', elapsed_boundaries=[50, 1000], **ARGS)
        self.assertEqual([s['score_diff'] for s in states], [4, 7])
        self.assertEqual([s['home_possession'] for s in states], [1, 0])
        self.assertEqual(states[1]['seconds_remaining'], 2000)

if __name__ == '__main__':
    unittest.main()
