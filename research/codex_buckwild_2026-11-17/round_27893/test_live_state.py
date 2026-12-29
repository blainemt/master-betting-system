import unittest

from live_state import pre_snap_state, select_states


def snap(**changes):
    row = {"game_id": "g1", "home_team": "H", "away_team": "A",
           "posteam": "H", "play_type": "run", "down": 1, "qtr": 1,
           "game_seconds_remaining": 3500, "total_home_score": 0,
           "total_away_score": 0, "home_score": 999, "away_score": 0,
           "posteam_score_post": 999}
    row.update(changes)
    return row


def state(row, **overrides):
    kwargs = {"home_spread": -3.5, "spread_is_pregame": True,
              "spread_is_home_oriented": True}
    kwargs.update(overrides)
    return pre_snap_state(row, **kwargs)


def select(rows, **overrides):
    kwargs = {"game_id": "g1", "elapsed_boundaries": [100, 200],
              "home_spread": -3.5, "spread_is_pregame": True,
              "spread_is_home_oriented": True}
    kwargs.update(overrides)
    return select_states(rows, **kwargs)


class TestLiveState(unittest.TestCase):
    def test_uses_only_preplay_fields_and_home_possession(self):
        self.assertEqual(state(snap(total_home_score=7, total_away_score=3))["score_diff"], 4)
        self.assertEqual(state(snap(posteam="A"))["home_possession"], 0)
        with self.assertRaises(ValueError):
            state(snap(posteam="other"))

    def test_clock_period_and_spread_custody(self):
        for row in (snap(qtr=2), snap(qtr=5), snap(total_home_score=-1)):
            with self.assertRaises(ValueError):
                state(row)
        for args in ({"home_spread": float("nan")}, {"spread_is_pregame": False},
                     {"spread_is_home_oriented": False}, {"home_spread": None}):
            with self.assertRaises(ValueError):
                state(snap(), **args)

    def test_boundaries_and_no_future_snap(self):
        rows = [snap(game_seconds_remaining=3500), snap(game_seconds_remaining=3400),
                snap(game_seconds_remaining=3400, posteam="A")]
        chosen = select(rows, elapsed_boundaries=[100, 200, 300])
        self.assertEqual([x and x["seconds_remaining"] for x in chosen], [3500, 3400, None])
        self.assertEqual(chosen[1]["home_possession"], 1)

    def test_mixed_game_and_nonchronological_rows_rejected(self):
        with self.assertRaises(ValueError):
            select([snap(), snap(game_id="g2")])
        with self.assertRaises(ValueError):
            select([snap(game_seconds_remaining=3400), snap(game_seconds_remaining=3500)])
        with self.assertRaises(ValueError):
            select([snap(qtr=2, game_seconds_remaining=2700),
                    snap(qtr=1, game_seconds_remaining=2700)])
        with self.assertRaises(ValueError):
            select([snap(), snap(away_team="B", game_seconds_remaining=3400)])
        with self.assertRaises(ValueError):
            select([snap()], elapsed_boundaries=[200, 100])

    def test_play_type_is_not_used_to_select_and_down_required(self):
        self.assertEqual(select([snap(play_type="punt")])[0]["seconds_remaining"], 3500)
        self.assertEqual(select([]), [None, None])
        with self.assertRaises(ValueError):
            state(snap(down=None))


if __name__ == "__main__":
    unittest.main()
