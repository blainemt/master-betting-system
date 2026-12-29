import datetime as dt
import io
import json
import os
from pathlib import Path

import pytest

from models.v2.nba import data

UTC = dt.timezone.utc
ROOT = Path(__file__).resolve().parents[1]


def injury(day, name):
    path = ROOT / 'data/raw/nba_v2/injuries' / (day + '.json')
    obj = json.loads(path.read_text())
    return next(row for team in obj['injuries'] for row in team['injuries']
                if row.get('athlete', {}).get('displayName') == name)


@pytest.mark.parametrize('day,name', [
    ('2026-12-01', 'Tyrese Haliburton'),
    ('2026-11-27', 'Austin Reaves'),
    ('2026-11-28', 'Grayson Allen'),
])
def test_real_false_out_examples(day, name):
    row = injury(day, name)
    assert row['status'] == 'Out'
    assert data.effective_status(row) == 'Questionable'


@pytest.mark.parametrize('comment,expected', [
    ('He is doubtful but questionable for the next game.', 'Questionable'),
    ('He is cleared and available.', 'Questionable'),
    ('He will play.', 'Questionable'),
    ('He is expected to play.', 'Questionable'),
    ('He is ruled out for the game despite being previously probable.', 'Out'),
    ('He will not play.', 'Out'),
    ('He is out for the season.', 'Out'),
    ('He suffered a season-ending injury.', 'Out'),
    ('He is recovering.', 'Out'),
])
def test_status_wording(comment, expected):
    assert data.effective_status({'status': 'Out', 'shortComment': comment}) == expected


def test_fetch_refreshes_near_tip_and_preserves_audit(tmp_path, monkeypatch):
    monkeypatch.setattr(data, 'RAW', tmp_path)
    directory = tmp_path / 'injuries'
    directory.mkdir()
    audit = directory / '2026-12-01.json'
    audit.write_text('{"old": true}')
    now = dt.datetime(2026, 12, 2, 0, 0, tzinfo=UTC)
    os.utime(audit, ((now-dt.timedelta(hours=20)).timestamp(),)*2)
    calls = []
    def urlopen(request, timeout):
        calls.append(request.full_url)
        return io.BytesIO(b'{"injuries": []}')
    monkeypatch.setattr(data.urllib.request, 'urlopen', urlopen)
    events = [{'date': '2026-12-02T01:00:00Z'}]
    result, name, fetched = data.fetch_injuries_fresh('2026-12-01', events, now)
    assert result == {'injuries': []}
    assert name == '2026-12-01_T1600.json'
    assert dt.datetime.fromisoformat(fetched) == now
    assert audit.read_text() == '{"old": true}'
    assert len(calls) == 1
    assert data.fetch_injuries_fresh('2026-12-01', events, now + dt.timedelta(minutes=5))[1:] == (name, fetched)
    assert len(calls) == 1
    data.fetch_injuries_fresh('2026-12-01', events, now + dt.timedelta(minutes=91))
    assert len(calls) == 2


def test_fresh_within_three_hours_is_refetched_at_tip_window(tmp_path, monkeypatch):
    monkeypatch.setattr(data, 'RAW', tmp_path)
    directory = tmp_path / 'injuries'
    directory.mkdir()
    now = dt.datetime(2026, 12, 2, 0, 30, tzinfo=UTC)
    audit = directory / '2026-12-01.json'
    audit.write_text('{}')
    os.utime(audit, ((now-dt.timedelta(minutes=45)).timestamp(),)*2)
    calls = []
    monkeypatch.setattr(data.urllib.request, 'urlopen', lambda *a, **kw: (calls.append(1) or io.BytesIO(b'{}')))
    event = [{'date': '2026-12-02T02:00:00Z'}]
    data.fetch_injuries_fresh('2026-12-01', event, now)
    assert calls == [1]


def test_later_window_requires_its_own_tip_boundary(tmp_path, monkeypatch):
    monkeypatch.setattr(data, 'RAW', tmp_path)
    directory = tmp_path / 'injuries'
    directory.mkdir()
    now = dt.datetime(2026, 12, 2, 3, 45, tzinfo=UTC)
    old = directory / '2026-12-01_T1600.json'
    old.write_text('{}')
    stamp = dt.datetime(2026, 12, 2, 0, 0, tzinfo=UTC)
    os.utime(old, (stamp.timestamp(), stamp.timestamp()))
    calls = []
    monkeypatch.setattr(data.urllib.request, 'urlopen', lambda *a, **kw: (calls.append(1) or io.BytesIO(b'{}')))
    events = [{'date': '2026-12-02T01:00:00Z'}, {'date': '2026-12-02T05:00:00Z'}]
    _, _, fetched = data.fetch_injuries_fresh('2026-12-01', events, now)
    assert dt.datetime.fromisoformat(fetched) == now
    assert calls == [1]


def test_open_later_tip_invalidates_recent_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(data, 'RAW', tmp_path)
    directory = tmp_path / 'injuries'
    directory.mkdir()
    now = dt.datetime(2026, 12, 2, 2, 0, tzinfo=UTC)
    old = directory / '2026-12-01.json'
    old.write_text('{}')
    stamp = now - dt.timedelta(minutes=30)
    os.utime(old, (stamp.timestamp(), stamp.timestamp()))
    calls = []
    monkeypatch.setattr(data.urllib.request, 'urlopen', lambda *a, **kw: (calls.append(1) or io.BytesIO(b'{}')))
    events = [{'date': '2026-12-02T02:30:00Z'}, {'date': '2026-12-02T03:15:00Z'}]
    data.fetch_injuries_fresh('2026-12-01', events, now)
    assert calls == [1]
