import pytest
from scripts.game_lines.wave15_placeable_expansion import game_candidate
from engine import placeable, parlay_rules


@pytest.mark.parametrize('sport', ['nba', 'nhl', 'nfl'])
@pytest.mark.parametrize('market', ['ML', 'SPREAD', 'TOTAL'])
def test_game_market_included_and_existing_estimator_reaches_admission(monkeypatch, sport, market):
    import top_lists
    from engine import blowout
    row = dict(league=sport, market=market, player=None, event_id='e',
               shown_at='2026-10-28T18:00:00+00:00', venue='Kalshi', venue_price=.88,
               selection='over' if market == 'TOTAL' else 'home',
               line=None if market == 'ML' else .5)
    assert game_candidate(row)
    monkeypatch.setattr(top_lists, 'kalshi_prop_rows', lambda *a: [])
    monkeypatch.setattr(placeable, 'cached_extra_rows', lambda *a: [row])
    monkeypatch.setattr(top_lists, 'model_prob', lambda *a: {'prob': .89})
    monkeypatch.setattr(top_lists, 'price_leg', lambda *a: None)
    monkeypatch.setattr(top_lists, '_row', lambda r, kind, mp, *a: dict(r, hit_prob=mp['prob']))
    monkeypatch.setattr(blowout, 'cached', lambda *a: {})
    monkeypatch.setattr(parlay_rules, 'core_status', lambda *a: {})
    board = placeable.build(None, None, '2026-10-28', sports=(sport,))
    assert len(board['rows']) == 1
    assert parlay_rules.admit(board['rows'][0]) == (True, [])


@pytest.mark.parametrize('updates', [dict(player='P'), dict(market='PROP:PTS'),
                                   dict(market='UNKNOWN'), dict(league='mlb')])
def test_inventory_filter_excludes_other_kinds(updates):
    assert not game_candidate(dict(dict(league='nba', market='ML', player=None), **updates))
