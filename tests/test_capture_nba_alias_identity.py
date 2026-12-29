"""Adversarial alias routing; invented probabilities are not sporting evidence."""
from copy import deepcopy
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from models import capture_alias as capture
from models import nba_event_forecasts as bound

NOW = datetime(2026, 11, 10, 16, tzinfo=timezone.utc)


@pytest.fixture
def case(monkeypatch):
    event = dict(league='nba', event_id='game', home_abbr='WSH', away_abbr='DET',
                 start_utc='2026-11-11T01:00:00+00:00')
    row = dict(event, player='Alexandre Sarr', market='PROP:player_points',
               selection='under', line=.5, p=.8)
    player = dict(display='Alex Sarr', athlete_id='5160992', team='WSH', event_id='game',
                  markets={'player_points': dict(pmf=[.2, .3, .5])})
    payload = dict(league='nba', date='2026-11-10', players={'alex sarr': player})
    days = {'2026-11-10': payload}
    load = Mock(side_effect=lambda lg, day: days.get(day) if lg == 'nba' else None)
    # Deliberately omit the optional pending participation API.
    monkeypatch.setattr(bound, 'runtime', SimpleNamespace(_load=load))
    adapter = SimpleNamespace(model_prob=Mock(return_value=None))
    return SimpleNamespace(event=event, row=row, player=player, payload=payload,
                           days=days, load=load, adapter=adapter,
                           call=lambda: capture.local_model(adapter, event, row))


def test_valid_alias_keeps_values_receipt_and_inputs(case):
    before = deepcopy((case.event, case.row, case.payload))
    receipt = case.call()
    assert receipt['prob'] == .2
    assert {k: receipt[k] for k in ('athlete_id', 'event_id', 'team', 'player', 'prediction_date')} == dict(
        athlete_id='5160992', event_id='game', team='WSH', player='Alex Sarr', prediction_date='2026-11-10')
    assert (case.event, case.row, case.payload) == before
    assert case.load.call_args_list == [(('nba', '2026-11-10'),), (('nba', '2026-11-11'),)]


@pytest.mark.parametrize('field,value', [('event_id', 'other'), ('event_id', None),
    ('team', 'BOS'), ('team', None), ('display', 'Wrong Name'), ('athlete_id', 'wrong')])
def test_wrong_native_identity_is_rejected(case, field, value):
    case.player[field] = value
    assert case.call() is None


@pytest.mark.parametrize('target,field,value', [('event', 'league', 'nhl'),
    ('event', 'home_abbr', 'DET'), ('event', 'away_abbr', None),
    ('event', 'event_id', ''), ('row', 'event_id', 'other'),
    ('payload', 'league', 'nhl'), ('payload', 'date', '2026-11-09')])
def test_wrong_export_or_target_is_rejected(case, target, field, value):
    getattr(case, target)[field] = value
    assert case.call() is None


def test_same_team_wrong_game_cannot_be_restored(case):
    case.player['event_id'] = 'other'
    assert case.call() is None


def test_duplicate_native_id_even_on_another_team_is_ambiguous(case):
    case.payload['players']['duplicate'] = dict(case.player, display='Duplicate', team='BOS')
    assert case.call() is None


def test_missing_alias_never_uses_daily_source(case):
    case.row['player'] = 'Unverified Sarr'
    assert case.call() is None
    case.load.assert_not_called()


@pytest.mark.parametrize('prob', [0., .83, 1.])
def test_numeric_primary_adapter_is_unchanged(case, prob):
    case.adapter.model_prob.return_value = prob
    assert case.call() == prob
    case.load.assert_not_called()


def test_source_object_is_not_reloaded_for_price(case):
    case.load.side_effect = [case.payload, None, AssertionError('second lookup')]
    with patch('models.v2.runtime.players', side_effect=AssertionError('second lookup')), \
         patch('models.v2.runtime.probabilities', side_effect=AssertionError('second lookup')):
        assert case.call()['prob'] == .2
    assert case.load.call_count == 2


def test_same_date_read_only_once(case):
    case.event['start_utc'] = '2026-11-10T19:00:00+00:00'
    assert case.call()['prob'] == .2
    case.load.assert_called_once_with('nba', '2026-11-10')


@pytest.mark.parametrize('first_wrong', [False, True])
def test_separately_matched_utc_date_is_allowed(case, first_wrong):
    second = deepcopy(case.payload)
    second['date'] = '2026-11-11'
    case.days['2026-11-11'] = second
    if first_wrong:
        case.player['event_id'] = 'other'
    else:
        del case.days['2026-11-10']
    assert case.call()['prediction_date'] == '2026-11-11'


def test_rejected_matched_distribution_cannot_restore_utc(case):
    second = deepcopy(case.payload)
    second['date'] = '2026-11-11'
    case.days['2026-11-11'] = second
    case.player['markets']['player_points'] = {}
    assert case.call() is None


def test_absent_market_can_use_utc(case):
    second = deepcopy(case.payload)
    second['date'] = '2026-11-11'
    case.days['2026-11-11'] = second
    case.player['markets'] = {}
    assert case.call()['prediction_date'] == '2026-11-11'


@pytest.mark.parametrize('day', ['2026-11-10', '2026-11-11'])
def test_tagged_source_without_optional_reviewer_is_rejected(case, day):
    payload = deepcopy(case.payload)
    payload.update(date=day, participation_schema='test')
    case.days[day] = payload
    assert case.call() is None


@pytest.mark.parametrize('day', ['2026-11-10', '2026-11-11'])
def test_tagged_rejection_on_either_date_cannot_restore_probability(case, day):
    payload = deepcopy(case.payload)
    payload.update(date=day, participation_schema='test')
    case.days[day] = payload
    bound.runtime.participation_review = lambda *a, **k: dict(resolved=False, reasons=['stale'])
    assert case.call() is None


def test_resolved_tagged_source_still_checks_event(case):
    case.payload['participation_schema'] = 'test'
    bound.runtime.participation_review = lambda *a, **k: dict(
        resolved=True, raw_identity=dict(event_id='other', team='WSH'))
    assert case.call() is None
    bound.runtime.participation_review = lambda *a, **k: dict(
        resolved=True, raw_identity=dict(event_id='game', team='WSH'))
    assert case.call()['prob'] == .2


@pytest.mark.parametrize('distribution,line,side,expected', [
    ({'pmf': [.2, .3, .5]}, .5, 'over', .8),
    ({'pmf': [.2, .3, .5]}, 1., 'under', .2),
    ({'pmf': [.2, .3, .5]}, 1., 'over', .5),
    ({'quantiles': [0., 1., 1., 2.]}, .5, 'under', .3),
    ({'quantiles': [0., 1., 1., 2.]}, 1., 'under', .7),
    ({'quantiles': [0., 1., 1., 2.]}, 1.5, 'over', .3)])
def test_existing_count_and_quantile_arithmetic(case, distribution, line, side, expected):
    case.player['markets']['player_points'] = distribution
    case.row.update(line=line, selection=side)
    assert case.call()['prob'] == pytest.approx(expected)


def test_freeze_copies_source_receipt_without_altering_served_p(case):
    freeze = pytest.importorskip('models.capture_probabilities').freeze
    with patch('engine.cal_blend.params', return_value=None):
        saved = freeze(case.row, NOW, lambda row: case.call())
    assert saved['raw_model_prob'] == .2
    assert saved['p'] == .8
    assert saved['capture_probabilities']['lookup_receipt']['event_id'] == 'game'


@pytest.mark.parametrize('changes', [dict(line=1.), dict(start_utc=NOW.isoformat()),
    dict(completed=1), dict(result='win'), dict(graded_at='prior'), dict(p_model=.9)])
def test_freeze_does_not_call_alias_for_ineligible_or_existing_inputs(case, changes):
    freeze = pytest.importorskip('models.capture_probabilities').freeze
    case.row.update(changes)
    freeze(case.row, NOW, lambda row: case.call())
    case.adapter.model_prob.assert_not_called()
    case.load.assert_not_called()


def test_other_sports_keep_existing_alias_route(monkeypatch):
    from models.grade_evidence import ALIASES
    monkeypatch.setitem(ALIASES, ('nhl', 'synthetic alias'), '123')
    event = dict(league='nhl', event_id='nhl', start_utc='2026-11-10T19:00:00+00:00',
                 home_abbr='NYR', away_abbr='BOS')
    row = dict(league='nhl', player='Synthetic Alias', market='PROP:player_points', selection='over', line=.5)
    with patch('models.v2.runtime.players', return_value={'p': dict(display='Native', athlete_id='123', team='NYR')}), \
         patch('models.v2.runtime.probabilities', return_value=dict(over=.4, under=.6)):
        assert capture.local_model(SimpleNamespace(), event, row)['prob'] == .4


@pytest.mark.parametrize('wrong', [False, True])
def test_new_logger_observation_keeps_alias_receipt_or_missing_probability(case, wrong):
    pytest.importorskip('models.capture_probabilities')
    import json
    import sqlite3
    from contextlib import contextmanager
    import edge_log

    connection = sqlite3.connect(':memory:')
    connection.row_factory = sqlite3.Row
    edge_log.init(connection)
    connection.execute('CREATE TABLE events(event_id,league,start_utc,home_abbr,away_abbr)')
    connection.execute('INSERT INTO events VALUES(?,?,?,?,?)', tuple(case.event[k] for k in
                       ('event_id', 'league', 'start_utc', 'home_abbr', 'away_abbr')))
    connection.commit()
    @contextmanager
    def db():
        with connection:
            yield connection
    case.adapter.db = db
    if wrong:
        case.player['event_id'] = 'other'
    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW
    try:
        with patch.object(edge_log, 'datetime', FixedClock), \
             patch.object(edge_log, 'model_version', return_value='synthetic'), \
             patch('models.registry.participation_rejection', return_value=None), \
             patch('models.history_metadata.snapshot', return_value={}), \
             patch('engine.cal_blend.params', return_value=None):
            assert edge_log.log_legs(case.adapter, [case.row]) == 1
        row = connection.execute('SELECT model_prob,cal_p,entry_snapshot_json FROM pick_log').fetchone()
        assert row[0] == (None if wrong else .2)
        assert row[1] == (None if wrong else .2)
        receipt = json.loads(row[2])['capture_probabilities']['lookup_receipt']
        assert receipt is None if wrong else receipt['event_id'] == 'game'
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute('UPDATE pick_log SET model_prob=.9')
    finally:
        connection.close()
