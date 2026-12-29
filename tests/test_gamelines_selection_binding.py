"""A side-specific certificate must match every explicit outcome direction."""
from copy import deepcopy
from itertools import combinations
import json
import socket
import sqlite3
from unittest.mock import patch

import pytest

import hc_scanner
from engine import parlay_rules as rules, placeable
from models import gamelines_certified as g


FIELDS = ('model_selection', 'selection', 'side')
CASES = [(sport, market, sides) for sport in ('nba', 'nhl', 'cbb')
         for market, sides in [('ML', ('home', 'away')),
                               ('SPREAD', ('home', 'away')),
                               ('TOTAL', ('over', 'under')),
                               ('TEAM_TOTAL', ('over', 'under'))]]
CASES += [('cbb', 'FIRST_HALF_ML', ('home', 'away'))]
CONFLICT = 'conflicting_game_line_selection'
WRONG_DOMAIN = 'invalid_game_line_selection'


def row(sport='nba', market='ML', **edits):
    return dict(dict(league=sport, kind='game', market=market, p_model=.91,
        ask=.82, game='synthetic-only', date='2026-11-05',
        model_version=g.VERSION, injury_context='verified_no_material_change',
        early=True, venue='Kalshi'), **edits)


@pytest.fixture(autouse=True)
def offline():
    with patch.object(sqlite3, 'connect', side_effect=AssertionError('no database')), \
         patch.object(socket, 'socket', side_effect=AssertionError('no network')), \
         patch.object(g, 'forecast', side_effect=AssertionError('no forecast')):
        yield


@pytest.fixture
def supported_cells(tmp_path):
    registry = tmp_path/'synthetic_registry.json'
    # Wrong-domain cells deliberately exist too. Semantic validation cannot
    # depend on which cells a registry author happened to include.
    registry.write_text(json.dumps(dict(model_version=g.VERSION,
        model_artifact_sha256='synthetic-only', valid_from='2026-11-05',
        valid_through='2026-11-06', cells={
            f'{sport}:{market}:{side}:90%-95%':dict(certified=True,
                early_certified=True, max_admitted_p=.92)
            for sport, market, _ in CASES for side in ('home','away','over','under')})))
    original = g.admit
    def certificate(*args, **kwargs):
        return original(*args, **dict(kwargs, registry_path=registry,
                                      artifact_sha256='synthetic-only'))
    with patch.object(g, 'admit', side_effect=certificate):
        yield


@pytest.mark.parametrize('sport,market,sides', CASES)
@pytest.mark.parametrize('first,second', list(combinations(FIELDS, 2)))
@pytest.mark.parametrize('reverse', [False, True])
def test_conflicting_semantic_aliases_reject_every_consumer(
        sport, market, sides, first, second, reverse, supported_cells):
    left, right = sides[::(-1 if reverse else 1)]
    r = row(sport, market, **{first:left, second:right})
    before = deepcopy(r)
    assert g.gate_leg(r) == dict(eligible=False, reason=CONFLICT)
    assert not rules.admit(r)[0]
    assert any(CONFLICT in reason for reason in rules.ticket_reasons([r]))
    assert rules.select([r])['legs'] == []
    assert placeable.select([r])['rows'] == []
    assert hc_scanner.scan([r])['admitted'] == 0
    assert r == before


@pytest.mark.parametrize('sport,market,sides', CASES)
@pytest.mark.parametrize('field', FIELDS)
def test_single_alias_and_null_predecessors_remain_supported(
        sport, market, sides, field, supported_cells):
    for side in sides:
        r = row(sport, market, **dict.fromkeys(FIELDS))
        r[field] = side
        before = deepcopy(r)
        assert g.gate_leg(r)['eligible']
        assert rules.admit(r) == (True, [])
        assert len(rules.select([r])['legs']) == 1
        assert len(placeable.select([r])['rows']) == 1
        assert hc_scanner.scan([r])['admitted'] == 1
        assert r == before


@pytest.mark.parametrize('sport,market,sides', CASES)
def test_matching_semantic_aliases_keep_admission(sport, market, sides, supported_cells):
    for side in sides:
        assert rules.admit(row(sport, market, **dict.fromkeys(FIELDS,side))) == (True, [])


@pytest.mark.parametrize('sport,market,sides', CASES)
@pytest.mark.parametrize('native', ['yes', 'no'])
def test_native_labels_do_not_get_mistaken_for_outcome_directions(
        sport, market, sides, native, supported_cells):
    for side in sides:
        for edits in [dict(model_selection=side,selection=native),
                      dict(model_selection=side,side=native),
                      dict(selection=side,side=native),
                      dict(model_selection=side,selection=native,side=native)]:
            r = row(sport,market,**edits,contract_side=native)
            assert g.gate_leg(r)['eligible']
            assert rules.admit(r) == (True, [])


@pytest.mark.parametrize('sport,market,sides', CASES)
@pytest.mark.parametrize('field', FIELDS)
def test_wrong_market_direction_is_rejected_before_certificate_lookup(
        sport, market, sides, field, supported_cells):
    wrong = ('over','under') if sides[0]=='home' else ('home','away')
    for side in wrong:
        r = row(sport, market, **{field:side})
        with patch.object(g, 'admit', side_effect=AssertionError('bad direction reached certificate')):
            assert g.gate_leg(r) == dict(eligible=False,reason=WRONG_DOMAIN)
            assert not rules.admit(r)[0]
            assert placeable.select([r])['rows'] == []
            assert hc_scanner.scan([r])['admitted'] == 0


@pytest.mark.parametrize('extra', ['over','under'])
def test_conflicts_across_market_domains_cannot_borrow_a_certificate(extra, supported_cells):
    with patch.object(g, 'admit', side_effect=AssertionError('conflict reached certificate')):
        assert g.gate_leg(row(model_selection='home', selection=extra)) == dict(
            eligible=False,reason=CONFLICT)


@pytest.mark.parametrize('edits', [{}, dict(model_selection='yes'), dict(selection='no'),
    dict(side='yes'), dict(model_selection=None,selection=None,side=None)])
def test_native_or_missing_direction_never_invents_a_model_selection(edits, supported_cells):
    assert g.gate_leg(row(**edits)) == dict(eligible=False,
                                         reason='explicit_model_selection_required')


@pytest.mark.parametrize('edits', [dict(eligible=True),dict(certified=True),
    dict(contract_side='yes'),dict(contract_side='no'),dict(research_override_rules=True)])
def test_row_claims_do_not_override_conflicts(edits, supported_cells):
    assert g.gate_leg(row(model_selection='home',selection='away',**edits)) == dict(
        eligible=False,reason=CONFLICT)


@pytest.mark.parametrize('sport', ['nba','nhl','cbb'])
def test_props_keep_their_existing_scope_result(sport):
    r=row(sport, 'PROP:points',kind='prop',player='Synthetic Player',
          starter=True,in_lineup=True,model_selection='over',selection='under')
    assert g.gate_leg(r)==dict(eligible=True,reason='outside_game_line_rebuild_scope')
    assert rules.admit(r)==(True,[])


@pytest.mark.parametrize('sport', ['nfl','cfb','mlb'])
def test_other_sports_keep_their_existing_scope_result(sport):
    assert g.gate_leg(row(sport,model_selection='home',selection='away'))==dict(
        eligible=True,reason='outside_game_line_rebuild_scope')


@pytest.mark.parametrize('sport,market,sides', CASES)
def test_real_registry_remains_excluded(sport,market,sides):
    assert not g.gate_leg(row(sport,market,selection=sides[0]))['eligible']
    assert not g.gate_leg(row(sport,market,model_selection=sides[0],selection=sides[1]))['eligible']
