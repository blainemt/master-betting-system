"""Capture integrity: preserve forecasts, don't invent historical probabilities."""
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch

import pytest

from models.capture_probabilities import freeze

NOW = datetime(2026, 10, 29, 17, tzinfo=timezone.utc)


def leg(**kw):
    return dict(dict(event_id='e', league='nba', market='PROP:player_points',
                     player='Player', selection='under', line=20.5,
                     start_utc=(NOW + timedelta(hours=5)).isoformat()), **kw)


def test_raw_calibrated_and_market_are_distinct_and_reproducible():
    params = dict(live=True, fitted_at='prior', blend={'under|nba': [0., .5, .5]})
    with patch('engine.cal_blend.params', return_value=params):
        row = freeze(leg(p_model=.8, p_market=.6, p=.57), NOW)
    from engine.cal_blend import _lg, _sg
    assert row['raw_model_prob'] == .8
    assert row['market_nv'] == .6
    assert row['cal_p'] == pytest.approx(_sg(.5 * _lg(.8) + .5 * _lg(.6)))
    assert row['p'] == .57
    assert row['capture_probabilities']['calibration']['blend'] == [0., .5, .5]
    assert len(row['capture_probabilities']['calibration']['params_sha256']) == 64
    # Re-freezing a list does not alter its provenance or create another version.
    assert freeze(row, NOW) == row


@pytest.mark.parametrize('raw_key', ['p_model', 'model_p', 'model_prob', 'raw_p', 'raw_model_prob'])
def test_capture_aliases_never_substitute_served_or_venue_probability(raw_key):
    row = freeze(leg(**{raw_key: .7}, hit_prob=.9, venue_implied=.99, fair_prob=.55), NOW)
    assert row['raw_model_prob'] == .7
    assert row['market_nv'] is None
    missing = freeze(leg(p=.9, hit_prob=.9, fair_prob=.55, venue_implied=.99), NOW)
    assert missing['raw_model_prob'] is None
    assert missing['market_nv'] is None
    assert missing['cal_p'] is None


def test_raw_tail_and_explicit_no_vig_preserved():
    row = freeze(leg(raw_model_prob=.8, model_prob=.75, hit_prob=.75,
                     market_prob=.6, market_source='no-vig consensus', cal_p=.72), NOW)
    assert (row['raw_model_prob'], row['model_prob'], row['hit_prob'], row['cal_p'], row['market_nv']) == (.8, .75, .75, .72, .6)
    market_only = freeze(leg(model_prob=.6, prob_source='market-implied'), NOW)
    assert market_only['raw_model_prob'] is None


@pytest.mark.parametrize('kw', [dict(start_utc=NOW.isoformat()),
    dict(start_utc=(NOW-timedelta(seconds=1)).isoformat()), dict(start_utc='unknown'),
    dict(completed=1), dict(state='in'), dict(result='win'), dict(graded_at='prior')])
def test_no_new_model_or_calibration_after_start_or_grade(kw):
    lookup = Mock(side_effect=AssertionError('must never reconstruct'))
    with patch('engine.cal_blend.cal_prob', side_effect=AssertionError('must not calibrate past rows')):
        row = freeze(leg(**kw), NOW, lookup)
        assert row['raw_model_prob'] is None
        assert row['cal_p'] is None
        frozen_input = freeze(leg(p_model=.8, **kw), NOW, lookup)
        assert frozen_input['raw_model_prob'] == .8  # only copying the original input
        assert frozen_input['cal_p'] is None
    lookup.assert_not_called()


def test_missing_model_lookup_is_exact_and_current_and_never_neutral():
    lookup = Mock(return_value=.82)
    row = freeze(leg(p_model=None, p_market=.6), NOW, lookup)
    lookup.assert_called_once()
    assert lookup.call_args.args[0]['line'] == 20.5
    assert row['raw_model_prob'] == .82
    assert freeze(leg(), NOW, lambda r: None)['raw_model_prob'] is None
    assert freeze(leg(), NOW, lambda r: float('nan'))['raw_model_prob'] is None
    assert freeze(leg(p_model=0.), NOW, lookup)['raw_model_prob'] == 0.
    assert lookup.call_count == 1
    assert freeze(leg(line=20.), NOW, lookup)['raw_model_prob'] is None
    assert lookup.call_count == 1


def test_list_versions_when_only_capture_inputs_change():
    import daily_top50 as d
    c = sqlite3.connect(':memory:')
    data = dict(tag='list:unders', kind='unders', date='2026-10-29',
                generated_at=NOW.isoformat(), rows=[leg(p_model=.8, p_market=.6)],
                rules={}, excluded={}, considered=1)
    # Future clock relative to all ordinary test execution, no DB/network calls.
    with patch('daily_top50.datetime') as dt, patch('models.history_metadata.for_leg', return_value={}):
        dt.now.return_value = NOW
        first = d.freeze(c, data)
        assert d.freeze(c, data) == (*first[:2], False)
        saved = json.loads(c.execute('SELECT rows_json FROM list_snapshots').fetchone()[0])[0]
        assert saved['raw_model_prob'] == .8
        assert saved['market_nv'] == .6
        assert saved['cal_p'] is not None
        data['rows'][0]['cal_p'] = .71
        assert d.freeze(c, data)[1] == 2
    c.close()


def test_nullable_calibration_migration_preserves_old_rows():
    import edge_log
    c = sqlite3.connect(':memory:')
    legacy = [k for k in edge_log.PICK_COLS if k != 'cal_p']
    c.execute('CREATE TABLE pick_log(id INTEGER PRIMARY KEY, ' + ','.join(k+' TEXT' for k in legacy)
              + ',close_fair REAL,close_at TEXT,result TEXT,actual REAL,graded_at TEXT)')
    c.execute("INSERT INTO pick_log(model_prob,result) VALUES('.8','win')")
    edge_log.init(c)
    assert c.execute('SELECT model_prob,result,cal_p FROM pick_log').fetchone() == ('.8', 'win', None)
    assert next(r[2] for r in c.execute('PRAGMA table_info(pick_log)') if r[1]=='cal_p') == 'REAL'
    with pytest.raises(sqlite3.IntegrityError):
        c.execute('UPDATE pick_log SET cal_p=.7')
    c.close()


def test_verified_sarr_id_alias_captures_only_the_exact_local_distribution():
    from types import SimpleNamespace
    from models.capture_probabilities import local_model
    a = SimpleNamespace(model_prob=Mock(return_value=None))
    row = leg(player='Alexandre Sarr')
    event = dict(row, home_abbr='WSH', away_abbr='DET')
    player = dict(display='Alex Sarr', athlete_id='5160992', team='WSH')
    with patch('models.v2.runtime.players', return_value={'alex sarr': player}), \
         patch('models.v2.runtime.probabilities', return_value=dict(over=.3, under=.7, push=0.)) as distribution:
        saved = freeze(row, NOW, lambda r: local_model(a, event, r))
        assert saved['raw_model_prob'] == .7
        receipt = saved['capture_probabilities']['lookup_receipt']
        assert receipt['athlete_id'] == '5160992'
        assert receipt['player'] == 'Alex Sarr'
        distribution.assert_called_once_with('nba', '2026-10-29', 'Alex Sarr', 'player_points', 20.5)
    for players in ({'alex sarr': dict(player, athlete_id='wrong')},
                    {'alex sarr': dict(player, team='BOS')},
                    {'a': player, 'b': player}):
        with patch('models.v2.runtime.players', return_value=players), \
             patch('models.v2.runtime.probabilities', side_effect=AssertionError('identity not proven')):
            assert freeze(row, NOW, lambda r: local_model(a, event, r))['raw_model_prob'] is None
