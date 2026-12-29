import json
from engine import cal_blend


def test_missing_params_returns_raw(tmp_path):
    assert cal_blend.cal_prob(.85, .55, 'under', 'nba', path=str(tmp_path / 'none.json')) == .85


def test_not_live_returns_raw(tmp_path):
    p = tmp_path / 'p.json'; p.write_text(json.dumps(dict(live=False, blend={'under|nba': [0, 1, 0]})))
    assert cal_blend.cal_prob(.85, .55, 'under', 'nba', path=str(p)) == .85


def test_blend_and_platt_fallback(tmp_path):
    p = tmp_path / 'p2.json'
    p.write_text(json.dumps(dict(live=True, blend={'under|nba': [0, 0, 1]}, platt={'under|nba': [0, .5]})))
    assert abs(cal_blend.cal_prob(.85, .55, 'under', 'nba', path=str(p)) - .55) < 1e-9  # pure market weight
    q = cal_blend.cal_prob(.8, None, 'under', 'nba', path=str(p))
    assert .5 < q < .8  # shrunk model-only Platt
    assert cal_blend.cal_prob(.8, .6, 'over', 'mlb', path=str(p)) == .8  # unknown group -> raw


def test_overconfident_large_gap_is_shrunk():
    P = cal_blend.params()
    if not P or not P.get('live'):
        return
    q = cal_blend.cal_prob(.856, .548, 'under', 'nba')
    assert .55 < q < .80
