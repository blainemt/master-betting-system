from engine import placeable
from scripts.game_lines.placeable_audit import game_row, historical


def test_exact_game_contract_admission_preserves_prop_gate():
    rows = [dict(league='nfl', market=m, player=None, p_model=.89,
                 ask=.90, event_id='e') for m in ('ML', 'SPREAD', 'TOTAL')]
    assert len(placeable.select(rows)['rows']) == 3
    assert not placeable.select([dict(rows[0], player='Player', market='PROP:points')])['rows']


def test_cached_nfl_model_can_admit_exact_side_spread(monkeypatch):
    import game_model
    from models.v2 import runtime
    monkeypatch.setattr(game_model, 'simulator', lambda: None)
    monkeypatch.setattr(runtime, '_load', lambda *args: {'games': [dict(
        league='NFL', home_abbr='H', away_abbr='A', p_home_win=.91,
        model='fixture', features_asof='2026-10-20')]})
    event = dict(league='nfl', home_abbr='H', away_abbr='A', event_id='e', player=None)
    for market, line in [('ML', None), ('SPREAD', 20.5)]:
        mp = game_model.probability('nfl', '2026-10-28', event, market, 'home', line)
        assert mp['prob'] >= .89
        assert placeable.select([dict(event, market=market, line=line, p_model=mp['prob'], ask=.89)])['rows']
    assert game_model.probability('nfl', '2026-10-28', event, 'TOTAL', 'over', 40.5) is None
    # A cached derivative cannot bypass retirement, even with an extreme probability.
    assert game_model.probability('nba', '2026-10-28', event, 'ML', 'home', None) is None


def test_historical_cohorts_do_not_pool_or_invent_missing_model():
    base = dict(source='list_snapshots', timing='pregame', league='nfl',
                market='ML', player=None, p=.91, ask=.89, y=1, date='2026-10-21', event_id='e')
    result = historical([base, dict(base, source='pick_log', y=0),
                         dict(base, p=None), dict(base, y=None),
                         dict(base, player='Prop', market='PROP:points')])
    cell = result['list_snapshots/pregame/nfl/ML']
    assert cell['all']['n'] == 2
    assert cell['joint_89_90_gap15']['n'] == 1
    assert result['pick_log/pregame/nfl/ML']['joint_89_90_gap15']['wins'] == 0
    assert not game_row(dict(base, player='Prop'))
