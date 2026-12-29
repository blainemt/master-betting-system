"""Game-line rows must reach certification regardless of display schema."""
from copy import deepcopy
import json
import socket
import sqlite3
from unittest.mock import patch

import pytest

from engine import parlay_rules, placeable
from models import gamelines_certified as g


SPORTS = ('nba', 'nhl', 'cbb', 'ncaab', 'ncaam', 'ncaamb')
MARKETS = ('ML', 'MONEYLINE', 'H2H', 'WIN', 'SPREAD', 'TOTAL', 'TOTALS',
           'TEAM_TOTAL', 'TEAMTOTAL', 'FIRST_HALF_ML', '1H_ML', 'FIRST_HALF_WINNER')
SERIES = ('KXNBAGAME', 'KXNBASPREAD', 'KXNBATOTAL', 'KXNBATEAMTOTAL',
          'KXNHLGAME', 'KXNHLSPREAD', 'KXNHLTOTAL', 'KXNHLTEAMTOTAL',
          'KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL', 'KXNCAAMB1H')


def row(**edits):
    return dict(dict(league='nba', kind='game', market='ML', selection='home',
                     model_prob=.91, hit_prob=.91, ask=.86, venue='Kalshi',
                     venue_price=.86, event_id='synthetic-only', game='A @ B'), **edits)


@pytest.mark.parametrize('sport', SPORTS)
@pytest.mark.parametrize('kind', ['game', 'GAME_LINE', 'gameline', ''])
@pytest.mark.parametrize('market', MARKETS)
def test_declared_market_cannot_be_hidden_by_generic_kind(sport, kind, market):
    r = row(league=sport, kind=kind, market=market)
    assert not g.gate_leg(r)['eligible']
    assert not parlay_rules.admit(r)[0]


@pytest.mark.parametrize('series', SERIES)
@pytest.mark.parametrize('field', ['ticker', 'kalshi_ticker', 'series', 'stat'])
def test_native_identity_aliases_cannot_escape_without_sport(series, field):
    r = row(league=None, kind='game', market=None)
    r[field] = series + '-SYNTHETIC-ONLY' if field in ('ticker', 'kalshi_ticker') else series
    assert not g.gate_leg(r)['eligible']
    assert not parlay_rules.admit(r)[0]


@pytest.mark.parametrize('market', ['ML', 'SPREAD', 'TOTAL', 'TEAM_TOTAL'])
def test_stat_only_market_identity_is_scoped(market):
    r = row(kind='', market=None, stat=market)
    assert not g.gate_leg(r)['eligible']


@pytest.mark.parametrize('kind', ['game', 'game_line', 'gameline'])
@pytest.mark.parametrize('market', [None, '', 'unsupported'])
def test_generic_game_row_missing_market_rejects(kind, market):
    assert g.gate_leg(row(kind=kind, market=market)) == dict(
        eligible=False, reason='unsupported_or_missing_game_market')


def test_scanner_and_ticket_assembly_reject_producer_moneyline_shape():
    r = row()
    before = deepcopy(r)
    assert placeable.select([r])['counts']['numeric_admitted'] == 1
    assert placeable.select([r])['rows'] == []
    assert any('Game-line certification' in s for s in parlay_rules.ticket_reasons([r]))
    assert parlay_rules.select([r])['legs'] == []
    assert r == before


@pytest.mark.parametrize('edits', [dict(market='TOTAL'), dict(stat='SPREAD'),
                                  dict(stat='KXNHLTOTAL'), dict(series='KXNHLGAME')])
def test_conflicting_native_identity_rejects_before_admission(edits):
    r = row(ticker='KXNBAGAME-SYNTHETIC-ONLY', **edits)
    with patch.object(g, 'admit', side_effect=AssertionError('conflict must not reach cell gate')):
        assert g.gate_leg(r)['eligible'] is False


@pytest.mark.parametrize('sport', ['nba', 'nhl', 'cbb'])
def test_unrelated_props_retain_existing_outside_scope_result(sport):
    r = row(league=sport, kind='prop', market='P', player='Synthetic Player',
            starter=True, in_lineup=True)
    assert g.gate_leg(r) == dict(eligible=True, reason='outside_game_line_rebuild_scope')
    assert parlay_rules.admit(r) == (True, [])


@pytest.mark.parametrize('sport', ['nfl', 'cfb', 'mlb'])
def test_other_sports_keep_their_existing_separate_scope(sport):
    assert g.gate_leg(row(league=sport)) == dict(
        eligible=True, reason='outside_game_line_rebuild_scope')


def test_synthetic_certified_positive_control_and_existing_gate_requirements(tmp_path):
    registry = tmp_path/'synthetic_registry.json'
    registry.write_text(json.dumps(dict(model_version=g.VERSION,
        model_artifact_sha256='synthetic-only', valid_from='2026-11-05', valid_through='2026-11-06',
        cells={'nba:ML:home:90%-95%':dict(certified=True, early_certified=True, max_admitted_p=.95)})))
    original = g.admit
    def cell_gate(*args, **kwargs):
        return original(*args, **dict(kwargs, registry_path=registry, artifact_sha256='synthetic-only'))
    r = row(date='2026-11-05', model_version=g.VERSION,
            injury_context='verified_no_material_change', early=True)
    with patch.object(g, 'admit', side_effect=cell_gate):
        assert g.gate_leg(r)['eligible'] is True
        assert parlay_rules.admit(r) == (True, [])
        for edits in [dict(date='2026-11-07'), dict(model_version='old'),
                      dict(injury_context='unknown'), dict(model_prob=.99),
                      dict(model_prob=True), dict(model_prob=float('nan')),
                      dict(selection='yes'), dict(model_prob=None, hit_prob=None), dict(date=None)]:
            assert not g.gate_leg(dict(r, **edits))['eligible']
        for edits in [dict(live=True), dict(state='in')]:
            assert g.gate_leg(dict(r, **edits))['reason'] == 'live_game_lines_not_certified'
    assert not g.gate_leg(r)['eligible']  # synthetic registry never changes real admission


@pytest.mark.parametrize('market,selection,kind,series', [
    ('ML', 'home', 'game', 'KXNBAGAME'),
    ('SPREAD', 'away', 'spread', 'KXNBASPREAD'),
    ('TOTAL', 'under', 'total', 'KXNBATOTAL'),
    ('TEAM_TOTAL', 'over', 'total', 'KXNBATEAMTOTAL'),
    ('FIRST_HALF_ML', 'home', 'game', 'KXNCAAMB1H'),
])
def test_supported_markets_reach_same_certificate_cell_through_scanner(
        tmp_path, market, selection, kind, series):
    sport = 'cbb' if series.startswith('KXNCAAMB') else 'nba'
    key = f'{sport}:{market}:{selection}:90%-95%'
    registry = tmp_path/'synthetic_registry.json'
    registry.write_text(json.dumps(dict(model_version=g.VERSION,
        model_artifact_sha256='synthetic-only', valid_from='2026-11-05', valid_through='2026-11-06',
        cells={key:dict(certified=True, early_certified=True, max_admitted_p=.95)})))
    original = g.admit
    def cell_gate(*args, **kwargs):
        return original(*args, **dict(kwargs, registry_path=registry, artifact_sha256='synthetic-only'))
    r = row(league=sport, kind=kind, market=market, selection=selection,
            kalshi_ticker=series+'-SYNTHETIC-ONLY', date='2026-11-05',
            model_version=g.VERSION, injury_context='verified_no_material_change')
    with patch.object(g, 'admit', side_effect=cell_gate):
        assert g.gate_leg(r) == dict(eligible=True, reason='certified', cell=key)
        assert len(placeable.select([r])['rows']) == 1
    assert placeable.select([r])['rows'] == []


def test_no_database_network_or_forecasting_needed_for_routing():
    with patch.object(sqlite3, 'connect', side_effect=AssertionError('no database')), \
         patch.object(socket, 'socket', side_effect=AssertionError('no network')), \
         patch.object(g, 'forecast', side_effect=AssertionError('no forecast')):
        assert not g.gate_leg(row())['eligible']
        assert placeable.select([row()])['rows'] == []
