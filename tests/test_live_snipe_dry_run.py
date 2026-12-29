import json
import socket

import pytest

from research.live_snipe import dry_run


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('Offline pipeline attempted network access')
    monkeypatch.setattr(socket, 'socket', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)


def test_happy_path_records_exact_plan_without_order():
    fixture = dry_run.demo_fixture()
    before = json.dumps(fixture, sort_keys=True)
    result = dry_run.run(fixture)
    assert result['would_accept'] is True
    assert result['accepted'] is False
    assert [e['stage'] for e in result['events']] == [
        'scan', 'select', 'rescan', 'freshness_check', 'accept_stub']
    record = result['events'][-1]
    assert record['tickers'] == [fixture['plan']['legs'][0]['ticker']]
    assert record['yes_price'] == .95 and record['amount'] == 10
    assert "Blaine's explicit yes on exact legs/price/amount" in result['authorization']
    assert json.dumps(fixture, sort_keys=True) == before


@pytest.mark.parametrize('changes,reason', [
    ({'scan_ts': 1_792_620_000 - 61}, 'live state stale'),
    ({'ask': .92}, 'ask moved'),
    ({'est_stale': True}, 'Model % not recomputed'),
    ({'fouls': 4}, 'Four or more fouls'),
])
def test_rescan_aborts_before_stub(changes, reason):
    fixture = dry_run.demo_fixture()
    fixture['fresh_rows'][0].update(changes)
    result = dry_run.run(fixture)
    assert result['would_accept'] is False
    assert any(reason in r for r in result['reasons'])
    assert not any(e['stage'] == 'accept_stub' for e in result['events'])


def test_selection_cannot_silently_drop_planned_leg():
    fixture = dry_run.demo_fixture()
    fixture['scan_rows'][0]['starter'] = False
    result = dry_run.run(fixture)
    assert not result['would_accept']
    assert 'exact planned legs' in result['reasons'][0]


def test_missing_rescan_fails_closed():
    fixture = dry_run.demo_fixture()
    fixture['fresh_rows'] = []
    result = dry_run.run(fixture)
    assert not result['would_accept']
    assert 'no fresh rescan' in result['reasons'][0]


def test_cli_loads_fixture(tmp_path, capsys):
    path = tmp_path / 'plan_fixture.json'
    path.write_text(json.dumps(dry_run.demo_fixture()))
    assert dry_run.main(['--fixture', str(path)]) == 0
    assert json.loads(capsys.readouterr().out)['would_accept'] is True
