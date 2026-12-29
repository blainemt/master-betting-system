from scripts import nhl_neartip_capture as capture
from scripts import confident_picks_rebuild as pipeline


def test_handoff_uses_canonical_report_and_one_guarded_rebuild(monkeypatch):
    calls = []
    def rebuild(*args, **kwargs):
        calls.append((args, kwargs))
        return {'admitted_legs': []}
    monkeypatch.setattr(pipeline, 'rebuild', rebuild)
    assert capture.rebuild('2026-10-28') == {'admitted_legs': []}
    assert len(calls) == 1
    assert calls[0][1] == {'write_placeable': True, 'output_dir': capture.WAVE}


def test_repeat_capture_uses_stable_daily_slot(monkeypatch):
    from datetime import datetime, timezone, timedelta
    from recorder import sources, storage, http
    slots = []
    class Connection:
        def close(self):
            pass
    class Sources:
        def __init__(self, conn, client, now, slot):
            slots.append(slot)
        def nhl_published_lines(self, events):
            return 0
    monkeypatch.setattr(storage, 'connect', Connection)
    monkeypatch.setattr(http, 'Client', lambda **kw: __import__('types').SimpleNamespace())
    monkeypatch.setattr(sources, 'Sources', Sources)
    now = datetime(2026, 10, 28, 20, tzinfo=timezone.utc)
    capture.capture([], now)
    capture.capture([], now + timedelta(minutes=3))
    assert slots == ['neartip-2026-10-28'] * 2


def test_evidence_key_ignores_repeat_fetch_but_detects_player_change():
    import sqlite3
    with sqlite3.connect(':memory:') as conn:
        conn.execute('CREATE TABLE lineup_snapshot(source,league,event_id,team,player,starter,status,fetched_at,slot)')
        row = ('published', 'nhl', 'game', 'team', 'Player', 1, 'confirmed')
        conn.execute('INSERT INTO lineup_snapshot VALUES(?,?,?,?,?,?,?,?,?)', (*row, 'first', 'slot1'))
        first = capture.evidence_key(conn, ['game'])
        conn.execute('INSERT INTO lineup_snapshot VALUES(?,?,?,?,?,?,?,?,?)', (*row, 'later', 'slot2'))
        assert capture.evidence_key(conn, ['game']) == first
        conn.execute("UPDATE lineup_snapshot SET player='Another player'")
        assert capture.evidence_key(conn, ['game']) != first



import json
import sqlite3
import fcntl
import pytest


@pytest.fixture
def lineup_db():
    with sqlite3.connect(':memory:') as conn:
        conn.execute('CREATE TABLE lineup_snapshot(source,league,event_id,team,player,starter,status)')
        conn.execute("INSERT INTO lineup_snapshot VALUES('published','nhl','game','team','Skater',1,'projected')")
        yield conn


def test_projected_then_confirmed_triggers_every_poll(lineup_db, tmp_path, monkeypatch):
    monkeypatch.setattr(capture, 'WAVE', tmp_path)
    calls = []
    def rebuild(day):
        calls.append(day)
        return dict(admitted_legs=[{}], paper_tickets=[{'legs': [1, 2]}], snapshot={'created': True})
    monkeypatch.setattr(capture, 'rebuild', rebuild)
    def poll():
        confirmed = sum(r[3] for r in capture.counts(lineup_db, ['game'])
                        if r[1] == 'confirmed' and r[2] == 1)
        return capture.handoff('2026-10-28', capture.evidence_key(lineup_db, ['game']), confirmed)
    assert poll()['status'] == 'WAITING'
    assert calls == []
    lineup_db.execute("UPDATE lineup_snapshot SET status='confirmed', starter=0")
    assert poll()['status'] == 'WAITING'  # scratches cannot establish IN
    lineup_db.execute('UPDATE lineup_snapshot SET starter=1')
    assert poll()['status'] == 'READY'
    assert poll()['status'] == 'READY'  # same evidence must still rebuild
    assert len(calls) == 2
    history = [json.loads(line) for line in (tmp_path / 'neartip_rebuilds_2026-10-28.jsonl').read_text().splitlines()]
    assert len(history) == 2 and history[0]['tickets'] == [{'legs': [1, 2]}]
    assert history[0]['orders_placed'] is False


def test_failed_rebuild_retries_without_success_receipt(tmp_path, monkeypatch):
    monkeypatch.setattr(capture, 'WAVE', tmp_path)
    def fail(day):
        raise RuntimeError('offline failure')
    monkeypatch.setattr(capture, 'rebuild', fail)
    with pytest.raises(RuntimeError):
        capture.handoff('2026-10-28', 'same', 1)
    receipt = json.loads((tmp_path / 'neartip_handoff_2026-10-28.json').read_text())
    assert receipt['status'] == 'ERROR'
    assert receipt['orders_placed'] is False
    assert not list(tmp_path.glob('*.jsonl'))
    monkeypatch.setattr(capture, 'rebuild', lambda day: {})
    assert capture.handoff('2026-10-28', 'same', 1)['status'] == 'EMPTY'


def test_instance_lock_contention_safe(tmp_path, monkeypatch):
    monkeypatch.setattr(capture.Path, 'glob', lambda *args: iter(()))
    path = tmp_path / 'poller.lock'
    with capture.instance_lock(path) as acquired:
        assert acquired
        with capture.instance_lock(path) as second:
            assert not second
    with capture.instance_lock(path) as acquired:
        assert acquired


@pytest.mark.parametrize('minutes,expected', [(136,900),(120,180),(119.9,180),(61,60),(60,180),(31,60),(30,60),(16,60),(15,30),(0,30)])
def test_poll_cadence(minutes, expected):
    assert capture.poll_delay(minutes) == expected


@pytest.mark.parametrize('minutes', [120.1, 60.1, 30.1, 15.1])
def test_poll_wakes_at_faster_cadence_boundary(minutes):
    assert capture.poll_delay(minutes) == pytest.approx(6)


@pytest.mark.parametrize('interval', [30, 180, 300, 900, 1800])
@pytest.mark.parametrize('minutes', [120, 119.9, 90, 60.1, 60, 30, 15, 0, -5])
def test_poll_cadence_capped_within_two_hours(minutes, interval):
    assert 0 < capture.poll_delay(minutes, interval) <= 300


@pytest.mark.parametrize('minutes,expected', [(136,900),(120.1,6),(120,300),(119.9,300),(65,300),(60,180)])
def test_poll_cadence_two_hour_boundary_with_long_interval(minutes, expected):
    assert capture.poll_delay(minutes, interval=900) == pytest.approx(expected)


def test_wave17_rebuild_destination(tmp_path, monkeypatch):
    destination = tmp_path / 'wave17'
    monkeypatch.setattr(capture, 'WAVE', destination)
    calls = []
    def rebuild(*args, **kwargs):
        calls.append(kwargs)
        return {'admitted_legs': [], 'paper_tickets': []}
    monkeypatch.setattr(pipeline, 'rebuild', rebuild)
    capture.handoff('2026-10-28', 'confirmed', 1)
    assert calls[0]['output_dir'] == destination
    receipt = json.loads((destination / 'neartip_handoff_2026-10-28.json').read_text())
    assert receipt['report'] == str(destination / 'confident_board_2026-10-28.json')
    assert (destination / 'neartip_rebuilds_2026-10-28.jsonl').exists()


def test_legacy_process_blocks_new_poller(tmp_path, monkeypatch):
    process = tmp_path / '987654' / 'cmdline'
    process.parent.mkdir()
    process.write_bytes(b'python3\0scripts/nhl_neartip_capture.py\0--interval\0180\0')
    monkeypatch.setattr(capture.Path, 'glob', lambda *args: iter([process]))
    with capture.instance_lock(tmp_path / 'poller.lock') as acquired:
        assert not acquired


@pytest.mark.parametrize('minutes,expected', [(60.5,30),(30.5,30),(15.5,30),(-5,30)])
def test_poll_cadence_boundary_and_post_tip(minutes, expected):
    assert capture.poll_delay(minutes) == expected


def test_failed_handoff_replaces_stale_ready_and_recovers(tmp_path, monkeypatch):
    monkeypatch.setattr(capture, 'WAVE', tmp_path)
    monkeypatch.setattr(capture, 'rebuild', lambda day: dict(
        admitted_legs=[{}, {}], paper_tickets=[dict(n_legs=2)]))
    assert capture.handoff('2026-10-28', 'same', 2)['tickets_ready']
    def fail(day):
        raise RuntimeError('database busy')
    monkeypatch.setattr(capture, 'rebuild', fail)
    with pytest.raises(RuntimeError):
        capture.handoff('2026-10-28', 'same', 2)
    target = tmp_path / 'neartip_handoff_2026-10-28.json'
    assert json.loads(target.read_text())['status'] == 'ERROR'
    monkeypatch.setattr(capture, 'rebuild', lambda day: dict(admitted_legs=[{}]))
    recovered = capture.handoff('2026-10-28', 'same', 2)
    assert recovered['status'] == 'READY'
    assert recovered['tickets_ready'] is False
