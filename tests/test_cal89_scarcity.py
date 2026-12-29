import pytest

from engine import parlay_rules
from research.cal89.scarcity import build, hypothetical_admit, numeric, summarize


def leg(**changes):
    return dict(dict(league='nhl', player='A', market='PROP:player_points', selection='under',
                     contract_side='no', p_model=.94, ask=.75, starter=True, in_lineup=True), **changes)


def test_counterfactual_preserves_other_gates_and_production_cap():
    r = leg()
    assert not parlay_rules.admit(r)[0]
    assert hypothetical_admit(r, .20)
    assert not hypothetical_admit(leg(in_lineup=None), .20)
    assert not hypothetical_admit(leg(blowout_high=True), .20)
    assert not hypothetical_admit(leg(b2b=True), .20)
    assert parlay_rules.MAX_MODEL_ASK_GAP == .15
    assert not parlay_rules.admit(r)[0]


def test_boundaries_missing_prices_and_invalid_probabilities():
    assert numeric(leg(p_model=.89, ask=.74), .15)
    assert numeric(leg(p_model=.95, ask=.75), .20)
    for changes in (dict(ask=None), dict(ask=0), dict(ask=.901), dict(p_model=float('nan')),
                    dict(p_model=True), dict(p_model=1.01), dict(p_model=.889), dict(p_model=.951)):
        assert not numeric(leg(**changes), .20)


def test_maximum_and_counts_include_lower_model_rows():
    rows = [leg(league='nba', contract_side='yes', selection='over', p_model=.88, ask=.9),
            leg(p_model=.97, ask=.91), leg(), leg(player='B', in_lineup=None)]
    report = build(rows)
    assert report['cohorts']['nba_prop_yes']['max_model_at_ask_le90'] == .88
    b = report['cohorts']['nhl_prop_under']
    assert b['max_model_at_ask_le90'] == .94
    assert b['sensitivity']['0.15']['numeric'] == 0
    assert b['sensitivity']['0.2'] == dict(numeric=2, all_leg_gates=1)
    assert len(report['added_numeric_rows']) == 2
    assert len(report['added_full_rows']) == 1
    assert summarize([])['max_model_at_ask_le90'] is None


def test_yes_producer_omits_side_but_no_side_is_explicit():
    r = leg(league='nba', selection='over', p_model=.88)
    del r['contract_side']
    assert build([r])['cohorts']['nba_prop_yes']['n'] == 1
    assert build([leg(league='nba')])['cohorts']['nba_prop_yes']['n'] == 0
