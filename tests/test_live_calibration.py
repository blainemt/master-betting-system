import json
import socket

import pytest

from research.live_snipe import calibration, dry_run


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('Calibration must stay offline')
    monkeypatch.setattr(socket, 'socket', forbidden)


def test_accumulates_nights_and_preserves_rejections(tmp_path):
    fixture = dry_run.demo_fixture()
    row = fixture['scan_rows'][0]
    row.update(accepted=True, order_ready=True)
    first = calibration.append_night(tmp_path, '2026-10-21', [row], fixture['now'], 'fixture')
    assert calibration.append_night(tmp_path, '2026-10-21', [row], fixture['now'], 'fixture') == first
    second = calibration.append_night(tmp_path, '2026-10-22', [row], fixture['now'] + 86400, 'fixture')
    board = json.loads(second.read_text())
    assert board['observations'][0]['scan_ts'] == row['scan_ts']
    assert board['observations'][0]['shadow_placeable'] is False
    assert board['observations'][0]['accepted'] is False
    report = calibration.report(tmp_path)
    assert report['night_count'] == 2
    assert report['observation_count'] == 2
    assert report['groups']['admitted']['observations'] == 1
    assert report['groups']['rejected']['pending'] == 1
    assert report['status'] == 'NOT-READY'
    assert report['order_ready'] is report['accepted'] is False


def test_grade_links_exact_observation_without_rewriting_scan(tmp_path):
    fixture = dry_run.demo_fixture()
    path = calibration.append_night(tmp_path, '2026-10-21', fixture['scan_rows'], fixture['now'], 'fixture')
    original = path.read_text()
    oid = json.loads(original)['observations'][0]['observation_id']
    calibration.append_grade(tmp_path, oid, 'win', 'final settlement fixture', fixture['now'] + 3600)
    assert path.read_text() == original
    report = calibration.report(tmp_path)
    assert report['groups']['admitted']['graded'] == 1
    assert report['groups']['admitted']['brier'] == pytest.approx(.0001)
    with pytest.raises(ValueError, match='Conflicting'):
        calibration.append_grade(tmp_path, oid, 'loss', 'different result', fixture['now'] + 3601)
    with pytest.raises(ValueError, match='Unknown'):
        calibration.append_grade(tmp_path, 'unknown', 'win', 'fixture', fixture['now'])


def test_empty_report_and_cli(tmp_path, capsys):
    assert calibration.report(tmp_path)['night_count'] == 0
    source = tmp_path / 'rows.json'
    source.write_text('[{"ticker":"legacy"}]')
    calibration.main(['--root', str(tmp_path / 'archive'), 'append', '--night', '2026-10-21',
                      '--input', str(source), '--observed-at', '1792636070', '--source', 'legacy'])
    capsys.readouterr()
    calibration.main(['--root', str(tmp_path / 'archive'), 'report'])
    report = json.loads(capsys.readouterr().out)
    assert report['groups']['rejected']['pending'] == 1


def test_multi_night_readiness_and_final_hooks(tmp_path):
    fixture = dry_run.demo_fixture()
    policy = dict(min_nights=2, min_settled_markets=2, max_brier=.01,
                  review_source='test-only reviewed policy')
    assert calibration.report(tmp_path, policy)['nights_remaining'] == 2
    finals = []
    for index, night in enumerate(('2026-10-21', '2026-10-22')):
        row = dict(fixture['scan_rows'][0], ticker=f'fixture-{index}',
                   side='no' if index else 'yes')
        calibration.append_night(tmp_path, night, [row, row], fixture['now'], 'fixture')
        finals.append(dict(ticker=row['ticker'], status='final',
                           yes_outcome='loss' if index else 'win',
                           source='retained exact-market settlement', graded_at=fixture['now'] + 3600))
    assert calibration.report(tmp_path, policy)['status'] == 'NOT-READY'
    assert calibration.grade_finals(tmp_path, [dict(finals[0], status='in')]) == []
    paths = calibration.grade_finals(tmp_path, finals)
    assert len(paths) == 4
    assert calibration.grade_finals(tmp_path, finals) == paths
    result = calibration.report(tmp_path, policy)
    assert result['status'] == 'READY'
    assert result['settled_markets'] == 2
    assert result['nights_remaining'] == 0
    assert result['accepted'] is result['order_ready'] is False
    assert calibration.report(tmp_path)['status'] == 'NOT-READY'
    assert calibration.report(tmp_path, dict(policy, max_brier=0))['status'] == 'NOT-READY'
    with pytest.raises(ValueError, match='review_source'):
        calibration.report(tmp_path, dict(policy, review_source=''))
    with pytest.raises(ValueError, match='Conflicting'):
        calibration.grade_finals(tmp_path, [finals[0], dict(finals[0], yes_outcome='loss')])


def test_final_hook_requires_side_and_void_does_not_qualify(tmp_path):
    fixture = dry_run.demo_fixture()
    row = dict(fixture['scan_rows'][0], side='yes')
    calibration.append_night(tmp_path, '2026-10-21', [row, dict(row, side=None)], fixture['now'], 'fixture')
    final = dict(ticker=row['ticker'], status='final', yes_outcome='void',
                 source='settlement', graded_at=fixture['now'] + 3600)
    assert len(calibration.grade_finals(tmp_path, [final])) == 1
    result = calibration.report(tmp_path, dict(min_nights=1, min_settled_markets=1,
                                             max_brier=1, review_source='test'))
    assert result['settled_markets'] == 0
    assert result['status'] == 'NOT-READY'
