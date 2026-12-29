import app

NBA_CAT = {"labels": ["MIN", "PTS", "REB", "AST", "STL", "BLK"],
           "athletes": [{"athlete": {"displayName": "Test Guy"}, "stats": ["30", "21", "7", "5", "2", "1"]},
                        {"athlete": {"displayName": "Bench Guy"}, "stats": []}]}
BOX = {"boxscore": {"players": [{"statistics": [NBA_CAT]}]}}
GOALIES = {"name": "goalies", "labels": ["GA", "SA", "SV"], "athletes": [{"athlete": {"displayName": "Goalie G"}, "stats": ["2", "30", "28"]}]}
SKATERS = {"name": "skaters", "labels": ["BS", "G", "A", "S"], "athletes": [{"athlete": {"displayName": "Skater S"}, "stats": ["3", "1", "0", "4"]}]}
NHL = {"boxscore": {"players": [{"statistics": [GOALIES, SKATERS]}]}}


def test_combo_and_defensive_markets_grade_from_box(monkeypatch):
    monkeypatch.setitem(app._box, 'E1', BOX)
    monkeypatch.setitem(app._box, 'E2', NHL)
    e = {"event_id": "E1", "league": "nba"}
    assert app.box_stat(e, 'Test Guy', 'player_points_assists') == 26
    assert app.box_stat(e, 'Test Guy', 'player_rebounds_assists') == 12
    assert app.box_stat(e, 'Test Guy', 'player_points_rebounds_assists') == 33
    assert app.box_stat(e, 'Test Guy', 'player_steals') == 2
    assert app.box_stat(e, 'Test Guy', 'player_blocks') == 1
    assert app.box_stat(e, 'Bench Guy', 'player_steals') is None  # DNP stays unresolved, never 0
    n = {"event_id": "E2", "league": "nhl"}
    assert app.box_stat(n, 'Goalie G', 'player_saves') == 28
    assert app.box_stat(n, 'Skater S', 'player_blocks') == 3
    assert app.box_stat(n, 'Skater S', 'player_shots_on_goal') == 4
