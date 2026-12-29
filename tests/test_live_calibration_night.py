import json
import socket

import pytest

from research.live_snipe import calibration, dry_run, night, shadow


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('Night intake must remain offline')
    monkeypatch.setattr(socket, 'socket', forbidden)


def test_original_time_idempotency_and_settlement(tmp_path):
    fixture = dry_run.demo_fixture()
    rows = [dict(fixture['scan_rows'][0], side='yes')]
    board = shadow.build_board(rows, now=fixture['now'])
    board['observations'][0].update(accepted=True, order_ready=True)
    source = tmp_path / 'board.json'
    source.write_text(json.dumps(board))
    root = tmp_path / 'archive'
    receipt = night.intake(root, '2026-10-28', source)
    assert night.intake(root, '2026-10-28', source) == receipt
    assert receipt['observed_at'] == fixture['now']
    assert receipt['admitted'] == 1
    assert receipt['accepted'] is receipt['order_ready'] is False
    report = calibration.report(root)
    assert report['observation_count'] == 1
    assert report['groups']['admitted']['pending'] == 1
    assert report['status'] == 'NOT-READY'
    calibration.grade_finals(root, [dict(ticker=rows[0]['ticker'], status='final',
        yes_outcome='win', source='test settlement', graded_at=fixture['now'] + 3600)])
    assert calibration.report(root)['groups']['admitted']['graded'] == 1


def test_stale_board_does_not_trust_saved_admission(tmp_path):
    fixture = dry_run.demo_fixture()
    board = shadow.build_board(fixture['scan_rows'][:1], now=fixture['now'])
    board['generated_at'] += 86400
    source = tmp_path / 'stale.json'
    source.write_text(json.dumps(board))
    receipt = night.intake(tmp_path / 'archive', '2026-10-28', source)
    assert receipt['admitted'] == 0
    assert receipt['rejected'] == 1
    assert any('stale' in reason for reason in receipt['rejection_reasons'])


@pytest.mark.parametrize('payload', [[], {}, {'mode': 'shadow', 'observations': []},
    {'mode': 'shadow', 'observations': [1], 'generated_at': 123}])
def test_invalid_board_writes_no_evidence(tmp_path, payload):
    source = tmp_path / 'bad.json'
    source.write_text(json.dumps(payload))
    root = tmp_path / 'archive'
    with pytest.raises(ValueError):
        night.intake(root, '2026-10-28', source)
    assert not root.exists()


def test_empty_night_cli_is_not_qualifying(tmp_path, capsys):
    source = tmp_path / 'empty.json'
    source.write_text(json.dumps(shadow.build_board([], now=123)))
    night.main(['--root', str(tmp_path / 'archive'), '--night', '2026-10-28',
                '--input', str(source)])
    result = json.loads(capsys.readouterr().out)
    assert result['receipt']['observations'] == 0
    assert result['calibration']['qualifying_nights'] == []
    assert result['calibration']['status'] == 'NOT-READY'
