import copy
import json
import socket

import pytest

from research.live_snipe import dry_run, shadow, freshness


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('Unexpected network access')
    monkeypatch.setattr(socket, 'socket', forbidden)


def test_board_retains_evidence_and_never_renews_it():
    fixture = dry_run.demo_fixture()
    rows = fixture['scan_rows']
    before = copy.deepcopy(rows)
    board = shadow.build_board(rows, fixture['now'])
    assert len(board['candidates']) == 1
    assert board['accepted'] is False and board['order_ready'] is False
    assert rows == before
    assert not shadow.build_board(rows, fixture['now'] + 61)['candidates']


@pytest.mark.parametrize('field', shadow.REQUIRED_FIELDS + ('market_status',))
@pytest.mark.parametrize('value', [None, 'missing'])
def test_missing_evidence_is_archived_but_not_placeable(field, value):
    fixture = dry_run.demo_fixture()
    row = fixture['scan_rows'][0]
    if value == 'missing':
        row.pop(field)
    else:
        row[field] = None
    board = shadow.build_board([row], fixture['now'])
    assert not board['candidates']
    assert all(key in board['observations'][0] for key in shadow.REQUIRED_FIELDS)
    assert not dry_run.run(fixture)['would_accept']


@pytest.mark.parametrize('timestamp', [True, float('nan'), float('inf'), 1792620006, 1792619939])
def test_invalid_model_timestamp_fails_closed(timestamp):
    fixture = dry_run.demo_fixture()
    fixture['fresh_rows'][0]['model_ts'] = timestamp
    assert not dry_run.run(fixture)['would_accept']


def test_cli_writes_local_json_without_refresh(tmp_path):
    source, output = tmp_path / 'input.json', tmp_path / 'board.json'
    source.write_text(json.dumps({'cands': [{'ticker': 'legacy'}]}))
    assert shadow.main(['--input', str(source), '--output', str(output)]) == 0
    board = json.loads(output.read_text())
    assert board['observations'][0]['scan_ts'] is None
    assert board['candidates'] == []


def test_live_mode_uses_only_public_rescanner(tmp_path, monkeypatch):
    fixture = dry_run.demo_fixture()
    source, ids, output = [tmp_path / name for name in ('input.json', 'ids.json', 'out.json')]
    source.write_text(json.dumps(fixture['scan_rows']))
    ids.write_text(json.dumps({'OFFLINE-A@B': '123'}))
    calls = []
    def rescan(rows, mapping):
        calls.append((rows, mapping))
        return rows
    monkeypatch.setattr(freshness, 'rescan_public', rescan)
    shadow.main(['--input', str(source), '--espn', str(ids), '--output', str(output)])
    assert len(calls) == 1
    assert calls[0][1] == {'OFFLINE-A@B': '123'}
