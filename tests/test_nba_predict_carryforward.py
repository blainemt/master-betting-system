import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

NBA = Path(__file__).resolve().parents[1] / 'models/v2/nba'
sys.path.insert(0, str(NBA))
spec = importlib.util.spec_from_file_location('nba_predict_carry_test', NBA / 'predict_daily.py')
predictor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(predictor)
UTC = dt.timezone.utc


def event(event_id, tip, status):
    return {'id': event_id, 'date': tip, 'competitions': [{'status': {'type': status},
        'competitors': [{'id': event_id, 'team': {'id': event_id, 'abbreviation': event_id}, 'homeAway': 'home'},
                        {'id': event_id + 'x', 'team': {'id': event_id + 'x', 'abbreviation': event_id + 'x'}, 'homeAway': 'away'}]}]}


def test_run_carries_started_rows_and_refreshes_pending(tmp_path, monkeypatch):
    now = dt.datetime(2026, 10, 1, 18, tzinfo=UTC)
    class Clock(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return now
    monkeypatch.setattr(predictor.dt, 'datetime', Clock)
    monkeypatch.setattr(predictor, 'ROOT', tmp_path)
    model_dir = tmp_path / 'model'
    model_dir.mkdir()
    (model_dir / 'results.json').write_text('{"markets": {}}')
    monkeypatch.setattr(predictor, 'HERE', model_dir)
    monkeypatch.setattr(predictor, 'RAW', tmp_path)
    finished = {'name': 'STATUS_FINAL', 'state': 'post', 'completed': True}
    pending = {'name': 'STATUS_SCHEDULED', 'state': 'pre', 'completed': False}
    events = [event('done', '2026-10-01T17:00:00Z', finished),
              event('missing', '2026-10-01T17:30:00Z', finished),
              event('future', '2026-10-01T20:00:00Z', pending)]
    monkeypatch.setattr(predictor, 'scoreboard', lambda day: events)
    monkeypatch.setattr(predictor, 'regular_events', lambda sb: sb)
    monkeypatch.setattr(predictor, 'load_games', lambda: [])
    state = SimpleNamespace(players={'future': [], 'futurex': []},
                            make=lambda *a: ({'points_prior10': 1, 'rebounds_prior10': 1, 'assists_prior10': 1}, '2026-09-30'))
    monkeypatch.setattr(predictor, 'build', lambda *a, **k: (None, state))
    monkeypatch.setattr(predictor, 'fetch_injuries_fresh', lambda day, ev: ({}, 'mock.json', now.isoformat()))
    monkeypatch.setattr(predictor, 'cached', lambda url, path: {'athletes': [{'id': url.split('/')[-2], 'displayName': url.split('/')[-2]}]})
    monkeypatch.setattr(predictor, 'prepare_daily', lambda *a: {})
    from engine import blowout
    monkeypatch.setattr(blowout, 'MINUTES_ADJUSTMENT_ENABLED', False)
    monkeypatch.setattr(blowout, 'cached', lambda context: {'blowout_prob': 0.1})
    import models.history_metadata
    monkeypatch.setattr(models.history_metadata, 'from_rows', lambda *a: {})
    predictions = tmp_path / 'data/predictions'
    predictions.mkdir(parents=True)
    path = predictions / 'nba_2026-10-01.json'
    old_raw = '{ "event_id": "done", "injury_fetched_at": "2026-10-01T16:00:00Z", "game_tip_utc": "2026-10-01T17:00:00Z", "injury_age_min_at_tip": 60, "special": [1,  2] }'
    path.write_text('{"generated":"2026-10-01T16:05:00Z", "players":{"old":' + old_raw + ', "future":{"event_id":"future", "marker":"old"}}}')
    predictor.run('2026-10-01')
    text = path.read_text()
    output = json.loads(text)
    assert predictor.raw_player_rows(text)['old'][1] == old_raw
    assert output['players']['future']['forecast_built_at'] == now.isoformat()
    assert 'marker' not in output['players']['future']
    assert output['skipped_started_games'] == ['missing']
    assert all(row['injury_age_min_at_tip'] >= 0 for row in output['players'].values())
    assert (predictions / 'nba_2026-10-01_1100.json').read_text() == text


def test_archive_fallback_rejects_post_tip_and_selects_latest(tmp_path):
    dest = tmp_path / 'nba_2026-10-01.json'
    archive = tmp_path / 'archive'
    archive.mkdir()
    game = event('done', '2026-10-01T17:00:00Z', {'name': 'STATUS_FINAL'})
    def payload(built, fetched, marker):
        return json.dumps({'generated': built, 'players': {'old': {'event_id': 'done', 'injury_fetched_at': fetched, 'marker': marker}}})
    dest.write_text(payload('2026-10-01T18:00:00Z', '2026-10-01T18:00:00Z', 'invalid'))
    (archive / 'nba_2026-10-01_1600.json').write_text(payload('2026-10-01T16:00:00Z', '2026-10-01T15:00:00Z', 'older'))
    (archive / 'nba_2026-10-01_1630.json').write_text(payload('2026-10-01T16:30:00Z', '2026-10-01T16:00:00Z', 'latest'))
    assert predictor.carry_started('2026-10-01', [game], dest)[('done', 'old')][1]['marker'] == 'latest'


def test_no_pregame_guard(tmp_path, monkeypatch):
    monkeypatch.setattr(predictor, 'HERE', tmp_path)
    (tmp_path / 'results.json').write_text('{"markets": {}}')
    today = dt.datetime.now(UTC).astimezone(predictor.ZoneInfo('America/Los_Angeles')).date().isoformat()
    e = event('done', '2000-01-01T00:00:00Z', {'name': 'STATUS_FINAL', 'completed': True})
    monkeypatch.setattr(predictor, 'scoreboard', lambda day: [e])
    monkeypatch.setattr(predictor, 'regular_events', lambda sb: sb)
    with pytest.raises(ValueError, match='No pre-game events remain'):
        predictor.run(today)
