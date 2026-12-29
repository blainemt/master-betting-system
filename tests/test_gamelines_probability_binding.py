"""Certification must support the exact model probability used by the ticket."""
from copy import deepcopy
from itertools import combinations
import json
import socket
import sqlite3
from unittest.mock import patch

import pytest

from engine import parlay_rules, placeable
from models import gamelines_certified as g


FIELDS = ('model_p', 'p_model', 'model_prob', 'hit_prob', 'p')
PAIRS = list(combinations(FIELDS, 2))


def row(**edits):
    return dict(dict(league='nba', kind='game', market='ML', selection='home',
        ask=.82, game='synthetic-only', date='2026-11-05', model_version=g.VERSION,
        injury_context='verified_no_material_change'), **edits)


@pytest.fixture
def supported_cell(tmp_path):
    registry = tmp_path/'synthetic_registry.json'
    registry.write_text(json.dumps(dict(model_version=g.VERSION,
        model_artifact_sha256='synthetic-only', valid_from='2026-11-05',
        valid_through='2026-11-06', cells={'nba:ML:home:90%-95%':
        dict(certified=True, early_certified=True, max_admitted_p=.92)})))
    original = g.admit
    def certificate(*args, **kwargs):
        return original(*args, **dict(kwargs, registry_path=registry,
                                      artifact_sha256='synthetic-only'))
    with patch.object(g, 'admit', side_effect=certificate):
        yield


@pytest.mark.parametrize('mask', range(1, 32))
def test_all_nonempty_masks_use_builder_probability(mask):
    r = row(**{field: .905 + i*.003 for i, field in enumerate(FIELDS) if mask & (1 << i)})
    expected = parlay_rules.model_probability(r)
    for fields in (r, parlay_rules.normalize(r), placeable.fields(r)):
        with patch.object(g, 'admit', return_value=dict(eligible=False, reason='spy')) as spy:
            g.gate_leg(fields)
            assert spy.call_count == 1
            assert spy.call_args.args[3] == expected


@pytest.mark.parametrize('field', FIELDS)
def test_single_supported_provider_reaches_all_paths(field, supported_cell):
    r = row(**{field: .91})
    before = deepcopy(r)
    assert g.gate_leg(r)['eligible']
    assert parlay_rules.admit(r) == (True, [])
    assert len(placeable.select([r])['rows']) == 1
    assert len(parlay_rules.select([r])['legs']) == 1
    assert r == before


@pytest.mark.parametrize('higher,lower', PAIRS)
def test_unsupported_canonical_value_cannot_borrow_lower_certificate(higher, lower, supported_cell):
    r = row(**{higher: .94, lower: .91})
    assert parlay_rules.model_probability(r) == .94
    assert not g.gate_leg(r)['eligible']
    assert not parlay_rules.admit(r)[0]
    assert placeable.select([r])['rows'] == []
    assert parlay_rules.select([r])['legs'] == []
    assert any('Game-line certification' in reason for reason in parlay_rules.ticket_reasons([r]))


@pytest.mark.parametrize('higher,lower', PAIRS)
def test_supported_canonical_value_ignores_lower_display_value(higher, lower, supported_cell):
    r = row(**{higher: .91, lower: .94})
    assert parlay_rules.model_probability(r) == .91
    assert g.gate_leg(r)['eligible']
    assert parlay_rules.admit(r) == (True, [])
    assert len(placeable.select([r])['rows']) == 1


@pytest.mark.parametrize('field', FIELDS)
def test_null_predecessors_do_not_mask_valid_model(field, supported_cell):
    r = row(**{key: None for key in FIELDS})
    r[field] = .91
    assert g.gate_leg(r)['eligible']
    assert parlay_rules.admit(r) == (True, [])
    assert len(placeable.select([r])['rows']) == 1


@pytest.mark.parametrize('field', FIELDS)
@pytest.mark.parametrize('bad', [True, False, '0.91', float('nan'), float('inf'),
                                  float('-inf'), -1., 1.01, [], {}])
def test_invalid_canonical_value_never_falls_back(field, bad, supported_cell):
    r = row(**{field: bad})
    for key in FIELDS[FIELDS.index(field)+1:]:
        r[key] = .91
    assert not g.gate_leg(r)['eligible']
    assert not parlay_rules.admit(r)[0]
    assert placeable.select([r])['rows'] == []


@pytest.mark.parametrize('values', [{}, {key: None for key in FIELDS}])
def test_missing_probability_cannot_use_market_or_display_fallback(values, supported_cell):
    r = row(**values, prob=.91, probability=.91, market_p=.91, blended_prob=.91,
            raw_model_prob=.91, eligible=True, certified=True)
    assert not g.gate_leg(r)['eligible']
    assert not parlay_rules.admit(r)[0]


@pytest.mark.parametrize('field', FIELDS)
def test_real_registry_stays_excluded(field):
    r = row(**{field: .91})
    assert not g.gate_leg(r)['eligible']
    assert placeable.select([r])['rows'] == []


def test_no_db_network_or_forecast_for_binding(supported_cell):
    with patch.object(sqlite3, 'connect', side_effect=AssertionError('database forbidden')), \
         patch.object(socket, 'socket', side_effect=AssertionError('network forbidden')), \
         patch.object(g, 'forecast', side_effect=AssertionError('forecast forbidden')):
        assert not parlay_rules.admit(row(p_model=.94, model_prob=.91))[0]
        assert parlay_rules.admit(row(p_model=.91, model_prob=.94)) == (True, [])
