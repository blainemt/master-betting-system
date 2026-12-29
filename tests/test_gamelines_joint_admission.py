"""Marginal certificates cannot support a same-game ticket probability."""
from copy import deepcopy
import json
import socket
import sqlite3
from unittest.mock import patch

import pytest

from engine import parlay_rules as rules, placeable
import hc_scanner
from models import gamelines_certified as g


MARKETS = [(sport, market, side) for sport in ('nba', 'nhl', 'cbb')
           for market, side in [('ML', 'home'), ('SPREAD', 'away'),
                                ('TOTAL', 'under'), ('TEAM_TOTAL', 'over')]]
MARKETS += [('cbb', 'FIRST_HALF_ML', 'home')]
JOINT_REASON = 'Game-line certification: same_game_joint_not_certified'


def game_leg(sport='nba', market='ML', side='home', **edits):
    return dict(dict(league=sport, kind='game', market=market, selection=side,
        p_model=.91, ask=.82, game='synthetic-game-1', date='2026-11-05',
        model_version=g.VERSION, injury_context='verified_no_material_change',
        early=True, venue='Kalshi'), **edits)


def prop_leg(sport='nba', **edits):
    return dict(dict(league=sport, kind='prop', market='PROP:points', selection='over',
        player='Synthetic Player', starter=True, in_lineup=True, p_model=.91,
        ask=.82, game='synthetic-game-1', venue='Kalshi'), **edits)


def partner_leg(sport, market, partner, **edits):
    if partner == 'prop':
        return prop_leg(sport, **edits)
    # Distinct contracts: the scanner correctly deduplicates identical ML rows.
    return (game_leg(sport, 'TOTAL', 'under', **edits) if market == 'ML'
            else game_leg(sport, 'ML', 'home', **edits))


@pytest.fixture(autouse=True)
def no_external_inputs():
    with patch.object(sqlite3, 'connect', side_effect=AssertionError('no database')), \
         patch.object(socket, 'socket', side_effect=AssertionError('no network')), \
         patch.object(g, 'forecast', side_effect=AssertionError('no forecast')):
        yield


@pytest.fixture
def supported_marginals(tmp_path):
    registry = tmp_path/'synthetic_registry.json'
    registry.write_text(json.dumps(dict(model_version=g.VERSION,
        model_artifact_sha256='synthetic-only', valid_from='2026-11-05',
        valid_through='2026-11-06', same_game_joint_certified=False,
        cells={f'{sport}:{market}:{side}:90%-95%':dict(certified=True,
               early_certified=True, max_admitted_p=.92)
               for sport, market, side in MARKETS})))
    original = g.admit
    def certificate(*args, **kwargs):
        return original(*args, **dict(kwargs, registry_path=registry,
                                      artifact_sha256='synthetic-only'))
    with patch.object(g, 'admit', side_effect=certificate):
        yield registry


@pytest.mark.parametrize('sport,market,side', MARKETS)
@pytest.mark.parametrize('partner', ['game', 'prop'])
@pytest.mark.parametrize('reverse', [False, True])
def test_same_game_marginals_do_not_make_a_joint(sport, market, side, partner,
                                               reverse, supported_marginals):
    first = game_leg(sport, market, side)
    second = partner_leg(sport, market, partner)
    rows = [first, second][::(-1 if reverse else 1)]
    before = deepcopy(rows)
    assert all(rules.admit(row) == (True, []) for row in rows)
    assert len(placeable.select(rows)['rows']) == 2  # individual ladder board
    assert JOINT_REASON in rules.ticket_reasons(rows)
    for complete in (False, True):
        assert JOINT_REASON in rules.combo_reasons(rows, complete=complete)
    selected = rules.select(rows, markup=1, stake=1, target_payout=1.3)
    assert selected['n_legs'] == 1
    assert not selected['feasible']
    assert selected['legs_needed_for_target'] is None
    assert any(JOINT_REASON in reasons for _, reasons in selected['rejected'])
    scanned = hc_scanner.scan(rows)
    assert scanned['admitted'] == 2
    assert scanned['combos'] == []
    assert scanned['ticket_failures'][JOINT_REASON] == 1
    assert rows == before


@pytest.mark.parametrize('sport,market,side', MARKETS)
@pytest.mark.parametrize('partner', ['game', 'prop'])
def test_distinct_games_keep_the_existing_product_path(sport, market, side, partner,
                                                       supported_marginals):
    second = partner_leg(sport, market, partner, game='synthetic-game-2')
    rows = [game_leg(sport, market, side), second]
    assert rules.ticket_reasons(rows) == []
    assert rules.combo_reasons(rows) == []
    selected = rules.select(rows, markup=1, stake=1, target_payout=1.3)
    assert selected['n_legs'] == 2 and selected['feasible']
    assert selected['joint_p'] == pytest.approx(.91**2)
    assert len(hc_scanner.scan(rows)['combos']) == 1


@pytest.mark.parametrize('first,second', [
    (dict(event_id='event-1', game='display-A'), dict(event_id='event-1', game='display-B')),
    (dict(event_id='event-1'), dict(game='event-1')),
    (dict(event_id=None, game='event-1'), dict(event_id='event-1')),
    (dict(game=123), dict(game='123')),
    (dict(event_id=123), dict(event_id='123')),
])
def test_shared_canonical_identity_is_used(first, second, supported_marginals):
    assert JOINT_REASON in rules.ticket_reasons([game_leg(**first), prop_leg(**second)])


@pytest.mark.parametrize('edits', [dict(same_game_joint_certified=True), dict(certified=True),
    dict(raw_joint=.99), dict(joint_probability=.99), dict(model_joint_p=.99),
    dict(correlation=0), dict(research_override_rules=True)])
def test_self_asserted_joint_fields_are_not_evidence(edits, supported_marginals):
    rows = [game_leg(**edits), prop_leg(**edits)]
    assert JOINT_REASON in rules.ticket_reasons(rows)


def test_blanket_registry_joint_flag_does_not_create_an_admitted_joint_path(supported_marginals):
    registry = supported_marginals
    content = json.loads(registry.read_text())
    content['same_game_joint_certified'] = True
    registry.write_text(json.dumps(content))
    assert JOINT_REASON in rules.ticket_reasons([game_leg(), prop_leg()])


@pytest.mark.parametrize('cap', [1, 2, 3, 20])
def test_increasing_concentration_cap_cannot_supply_joint_evidence(cap, supported_marginals):
    rows = [game_leg(), prop_leg()]
    assert JOINT_REASON in rules.ticket_reasons(rows, max_per_game=cap)
    assert JOINT_REASON in rules.combo_reasons(rows, max_per_game=cap)
    assert rules.select(rows, max_per_game=cap)['n_legs'] == 1


def test_selector_uses_a_different_game_instead_of_the_unsupported_pair(supported_marginals):
    rows = [game_leg(), prop_leg(), game_leg(game='synthetic-game-2')]
    selected = rules.select(rows, markup=1, stake=1, target_payout=1.3)
    assert selected['feasible'] and selected['n_legs'] == 2
    assert {rules.normalize(r)['game'] for r in selected['legs']} == {
        'synthetic-game-1', 'synthetic-game-2'}
    assert all(rules.ticket_reasons(c['legs']) == [] for c in hc_scanner.scan(rows)['combos'])


def test_a_different_game_can_keep_two_unrelated_props(supported_marginals):
    rows = [game_leg(), prop_leg(game='synthetic-game-2'),
            prop_leg(game='synthetic-game-2', player='Synthetic Other Player')]
    assert rules.ticket_reasons(rows) == []
    assert rules.select(rows, markup=1)['n_legs'] == 3


@pytest.mark.parametrize('sport', ['nba', 'nhl', 'cbb'])
def test_prop_only_pairs_keep_existing_rules(sport):
    rows = [prop_leg(sport), prop_leg(sport, player='Synthetic Other Player')]
    assert rules.ticket_reasons(rows) == []
    assert rules.select(rows, markup=1)['n_legs'] == 2


@pytest.mark.parametrize('sport', ['nfl', 'cfb', 'mlb'])
def test_other_sports_retain_the_existing_separate_scope(sport):
    rows = [game_leg(sport), prop_leg(sport)]
    assert rules.ticket_reasons(rows) == []
    assert rules.select(rows, markup=1)['n_legs'] == 2


@pytest.mark.parametrize('sport,market,side', MARKETS)
def test_real_registry_still_excludes_all_scoped_game_lines(sport, market, side):
    rows = [game_leg(sport, market, side), prop_leg(sport)]
    assert not g.gate_leg(rows[0])['eligible']
    assert not rules.admit(rows[0])[0]
    assert not rules.select(rows)['legs'] or all(r.get('player') for r in rules.select(rows)['legs'])
    assert hc_scanner.scan(rows)['combos'] == []


def test_missing_game_identity_keeps_its_existing_failure(supported_marginals):
    assert 'Game identity required for correlation cap' in rules.ticket_reasons([
        game_leg(game=None), prop_leg()])
