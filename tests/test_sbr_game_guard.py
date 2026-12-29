import json
from unittest.mock import patch
from models.v2 import runtime
import game_model


def test_sbr_daily_derivatives_blocked(tmp_path):
    payload = {'games': [dict(league=lg, home_abbr='H', away_abbr='A', p_home_win=.7) for lg in ('NBA', 'NHL', 'NFL')]}
    (tmp_path / 'games_2026-10-21.json').write_text(json.dumps(payload))
    with patch.object(runtime, 'PRED', str(tmp_path)):
        for _ in range(2):  # cached reads must also be filtered
            assert runtime.game_prob('2026-10-21', 'NBA', 'H', 'A') is None
            assert runtime.game_prob('2026-10-21', 'NHL', 'H', 'A') is None
            assert runtime.game_prob('2026-10-21', 'NFL', 'H', 'A')['p_home_win'] == .7
            assert len(runtime._load('games', '2026-10-21')['games']) == 1


def test_game_adapter_cannot_bypass_retirement():
    with patch.object(game_model, 'simulator', return_value=None), patch.object(runtime, '_load', side_effect=AssertionError('retired cache accessed')):
        for league in ('nba', 'nhl'):
            assert game_model.probability(league, '2026-10-21', {}, 'ML', 'home', None) is None
    assert 'SBR' in runtime.GAME_RETIREMENT_REASON


def test_retired_stored_blend_falls_back_to_market():
    import top_lists
    row = dict(league='nba', model_prob=.9, blended_prob=.8, fair_prob=.55)
    assert top_lists.price_game(row)[:2] == (.55, 'market-implied')


def test_prop_tail_uses_main_anchor_not_projection_mean():
    import top_lists
    row = dict(league='nba', player='Example', market='PROP:player_points', line=25.5)
    with patch.object(top_lists, 'anchor', return_value=(20.5, .5, 2)), patch('models.lab.kalshi_alt.artifact', return_value={'parameters': {'nba|PROP:player_points|20:30': {'dispersion': 10}}}), patch('models.lab.kalshi_alt.fair_probability', return_value=(.2, 5)):
        assert top_lists.kalshi_tail_distance(row) == 1
