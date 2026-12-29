from datetime import date, datetime, timezone
from collections import defaultdict
import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

P = Path(__file__).with_name('daily_paper_forecast.py')
spec = importlib.util.spec_from_file_location('daily_paper_forecast', P)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def game(game_id=1, tip='2026-12-02T18:00:00Z', home_score=80, away_score=70):
    return dict(game_id=game_id, season=2027, start_utc=pd.Timestamp(tip), neutral=False,
                home_id=1, away_id=2, home_display='Home', away_display='Away',
                final=True, home_score=home_score, away_score=away_score)


def test_fixed_ratings_and_rest():
    state = (defaultdict(lambda: 1500., {1: 1510., 2: 1490.}),
             defaultdict(lambda: 1500., {1: 1505., 2: 1495.}),
             {1: date(2026,12,2), 2: date(2026,12,2)}, 1, 1, 2027)
    future = game(2, '2026-12-05T20:00:00Z')
    out = m.make_forecast(next(pd.DataFrame([future]).itertuples(index=False)), state,
                          datetime(2026, 12, 5, 12, tzinfo=timezone.utc))
    assert out['p_model'] > out['p_elo'] > 0.5
    assert out['training_games'] == 1
    assert out['training_cutoff_utc'] == '2026-12-04T14:17:31.956776+00:00'


def test_earliest_frozen_capture_wins_and_is_idempotent(tmp_path):
    def row(gid, created, tip='2026-12-05T20:00:00+00:00'):
        return {'game_id': gid, 'created_at': created, 'start_utc': tip}
    old = row(1, '2026-12-04T14:00:00+00:00')
    later = row(1, '2026-12-05T13:00:00+00:00')
    new = row(2, '2026-12-05T13:00:00+00:00')
    path = tmp_path/'forward.jsonl'
    assert m.append_earliest(path, [old], [later, new]) == 2
    assert m.append_earliest(path, [old], [later, new]) == 0
    rows = m.read_captures(path)
    assert rows == [old, new]
    with pytest.raises(ValueError, match='not pre-tip'):
        m.append_earliest(path, [], [row(3, '2026-12-05T21:00:00+00:00')])


def test_existing_later_capture_fails_closed(tmp_path):
    path = tmp_path/'forward.jsonl'
    row = {'game_id': 1, 'created_at': '2026-12-05T14:00:00+00:00', 'start_utc': '2026-12-05T20:00:00+00:00'}
    path.write_text(json.dumps(row)+'\n')
    earlier = dict(row, created_at='2026-12-04T14:00:00+00:00')
    with pytest.raises(ValueError, match='later than'):
        m.append_earliest(path, [earlier], [])
    assert m.read_captures(path) == [row]


def test_runner_reads_schedule_columns_only_and_skips_tipped(tmp_path, monkeypatch):
    future = pd.DataFrame([game(2, '2026-12-05T20:00:00Z'), game(3, '2026-12-05T10:00:00Z')])
    calls = []
    def fake_read(path, columns, **kwargs):
        calls.append((path, columns, kwargs))
        return future[columns]
    monkeypatch.setattr(m, 'checked_inputs', lambda: None)
    monkeypatch.setattr(m, 'load_state', lambda: (defaultdict(lambda:1500.), defaultdict(lambda:1500.), {}, 0, 0, 2027))
    monkeypatch.setattr(m.pd, 'read_parquet', fake_read)
    monkeypatch.setattr(m, 'read_captures', lambda path: [])
    out = tmp_path/'out.jsonl'
    n = m.run(date(2026,12,5), Path('schedule'), out, datetime(2026,12,5,12,tzinfo=timezone.utc))
    assert n == 1
    assert len(calls) == 1
    assert 'home_score' not in calls[0][1] and 'final' not in calls[0][1]
    assert json.loads(out.read_text())['game_id'] == 2
    with pytest.raises(ValueError, match='Dec 5'):
        m.run(date(2026,12,4), Path('schedule'), out, datetime.now(timezone.utc))


def test_matches_existing_freeze_without_reading_outcomes():
    m.checked_inputs()
    state = m.load_state()
    existing = [x for x in m.read_captures(m.FROZEN) if x['slate_pt'] == '2026-12-05']
    assert existing
    for x in existing:
        z = next(pd.DataFrame([dict(game_id=x['game_id'], season=x['season'], start_utc=pd.Timestamp(x['start_utc']),
                                   neutral=x['neutral'], home_id=x['home_id'], away_id=x['away_id'],
                                   home_display=x['home'], away_display=x['away'])]).itertuples(index=False))
        actual = m.make_forecast(z, state, datetime.fromisoformat(x['created_at']))
        for key in ['p_model', 'p_elo', 'p_home_rate', 'mean_margin']:
            assert actual[key] == pytest.approx(x[key], abs=1e-12)
        assert actual['training_games'] == x['training_games']
