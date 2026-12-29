import copy
import json

import pytest

from engine import parlay_rules
from research.cal89.counterfactuals import ROOT, build, numeric, residual_reasons


def leg(**changes):
    return dict(dict(league='nhl', player='A', market='PROP:player_points',
                     selection='under', contract_side='no', p_model=.89, ask=.74,
                     starter=None, in_lineup=None), **changes)


def test_waiver_only_removes_unknown_nhl_participation():
    assert not residual_reasons(leg(), nhl_lineup_waiver=True)
    for changes in (dict(league='nba'), dict(starter=False), dict(in_lineup=False),
                    dict(b2b=True), dict(blowout_high=True), dict(live=True), dict(p_model=.88)):
        assert residual_reasons(leg(**changes), nhl_lineup_waiver=True)


@pytest.mark.parametrize('changes', [dict(ask=None), dict(ask=0), dict(ask=True),
    dict(p_model=float('nan')), dict(p_model=float('inf')), dict(p_model=True), dict(p_model=1.01)])
def test_invalid_numbers(changes):
    assert not numeric(leg(**changes), .87, 1, .20)


def test_changed_numeric_gates_preserve_other_rejections_without_mutation():
    row = leg(league='nba', p_model=.87, ask=.93, starter=True, in_lineup=True)
    before = copy.deepcopy(row)
    assert not numeric(row)
    assert not residual_reasons(row, .87, .93, .15)
    assert residual_reasons(dict(row, b2b=True), .87, .93, .15)
    assert row == before
    assert parlay_rules.MAX_MODEL_ASK_GAP == .15
    assert not parlay_rules.admit(row)[0]


def test_full_archive_and_grid_regression():
    rows = json.loads((ROOT / 'research/cal89/w8_scarcity.json').read_text())['rows']
    scenarios = build(rows)
    assert len(scenarios) == 18
    by = {(s['floor'], s['ask_cap'], s['gap']): s['cohorts'] for s in scenarios}
    baseline = by[.89, .90, .15]
    assert baseline['all']['numeric'] == 28
    assert baseline['nba_props']['numeric'] == 0
    assert baseline['all']['nhl_lineup_upper_bound'] == 28
    assert by[.87, .90, .15]['all']['numeric'] == 35
    assert by[.89, .93, .15]['all']['numeric'] == 46
    assert by[.89, .90, .20]['all']['numeric'] == 31
    assert all(s['cohorts']['all']['full'] == 0 for s in scenarios)
