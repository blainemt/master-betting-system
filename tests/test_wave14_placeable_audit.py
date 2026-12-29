from scripts.game_lines.wave14_placeable_audit import summarize


def test_numeric_rows_keep_participation_rejection_and_exact_under_ask():
    row = dict(event_id='e', league='nhl', market='PROP:player_points', player='P',
               selection='under', contract_side='no', venue='Kalshi', venue_price=.88,
               p_model=.89, pregame_starter=False, in_lineup=False)
    result = summarize([row])
    assert result['counts']['numeric_admitted'] == 1
    assert result['counts']['admitted'] == 0
    assert result['numeric_rows'][0]['ask'] == .88
    assert result['numeric_rows'][0]['rejection_reasons']
    assert result['numeric_rows'][0]['selection'] == 'under'


def test_expensive_or_excess_gap_rows_are_not_numeric_qualifiers():
    base = dict(league='nba', market='PROP:player_points', player='P', venue='Kalshi')
    result = summarize([dict(base, p_model=.95, venue_price=.91),
                        dict(base, p_model=.96, venue_price=.80)])
    assert result['counts']['numeric_admitted'] == 0
    assert result['numeric_rows'] == []
    assert result['max_model_at_ask90'] == .96


def test_missing_ask_does_not_become_complement_or_affordable():
    result = summarize([dict(league='nhl', market='PROP:player_points', player='P',
                             selection='under', p_model=.95, mid=.05)])
    assert result['counts']['numeric_admitted'] == 0
    assert result['max_model_at_ask90'] is None
