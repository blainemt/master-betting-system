import json
import os
from pathlib import Path
import sqlite3
import threading
import time
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

import ops_runtime
from sqlite_support import ClosingConnection, readonly, retry_busy, writable
from research.ops import disk_maintenance as disk
from research.ops.readers import immutable_copy, snapshot
from research.ops.watchdog import check


@pytest.fixture(autouse=True)
def ops_folder(tmp_path, monkeypatch):
    monkeypatch.setenv('MB_OPS_DIR', str(tmp_path / 'ops'))


def test_wal_readonly_reader_and_concurrent_writer(tmp_path):
    path = tmp_path / 'live.db'
    with writable(path, factory=ClosingConnection) as c:
        c.execute('CREATE TABLE t(x)')
        c.execute('INSERT INTO t VALUES(1)')
        assert c.execute('PRAGMA busy_timeout').fetchone()[0] == 5000
    with readonly(path) as reader:
        assert reader.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
        cursor = reader.execute('SELECT * FROM t')
        with writable(path, factory=ClosingConnection) as writer:
            writer.execute('INSERT INTO t VALUES(2)')
        assert cursor.fetchall()[0][0] == 1
        with pytest.raises(sqlite3.OperationalError, match='readonly'):
            reader.execute('INSERT INTO t VALUES(3)')
    with pytest.raises(sqlite3.ProgrammingError, match='closed'):
        reader.execute('SELECT 1')


def test_writer_retries_real_lock_and_does_not_hide_errors(tmp_path):
    path = tmp_path / 'locked.db'
    blocker = sqlite3.connect(path, check_same_thread=False)
    blocker.execute('CREATE TABLE t(x)')
    writer = writable(path)
    writer.execute('PRAGMA busy_timeout=10')
    blocker.execute('BEGIN IMMEDIATE')
    released = threading.Timer(.08, blocker.rollback)
    released.start()
    try:
        writer.execute('INSERT INTO t VALUES(1)')
        writer.commit()
        assert writer.execute('SELECT count(*) FROM t').fetchone()[0] == 1
    finally:
        released.join()
        blocker.close()
        writer.close()
    calls = []
    def fail():
        calls.append(1)
        raise sqlite3.OperationalError('no such table')
    with pytest.raises(sqlite3.OperationalError, match='no such table'):
        retry_busy(fail, sleep=lambda _: pytest.fail('unexpected retry'))
    assert len(calls) == 1


def test_busy_snapshot_requires_new_transaction():
    def fail():
        exc = sqlite3.OperationalError('database is locked')
        exc.sqlite_errorcode = sqlite3.SQLITE_BUSY_SNAPSHOT
        raise exc
    with pytest.raises(sqlite3.OperationalError):
        retry_busy(fail, sleep=lambda _: pytest.fail('retrying stale transaction'))


def test_private_snapshot_includes_wal_and_rejects_live_immutable(tmp_path):
    live = tmp_path / 'live.db'
    c = writable(live)
    c.execute('CREATE TABLE t(x)')
    c.execute('INSERT INTO t VALUES(17)')
    c.commit()
    with pytest.raises(ValueError):
        immutable_copy(live)
    private = snapshot(live, tmp_path / 'copies' / 'private.db')
    with immutable_copy(private) as copy:
        assert copy.execute('SELECT x FROM t').fetchone()[0] == 17
        with pytest.raises(sqlite3.OperationalError):
            copy.execute('DELETE FROM t')
    with pytest.raises(FileExistsError):
        snapshot(live, private)
    c.close()


def test_failed_tick_has_traceback_and_completion_without_db(tmp_path):
    pulse = ops_runtime.Pulse('scheduler')
    def fail():
        pulse.stage('freeze')
        raise sqlite3.OperationalError('database is locked')
    assert pulse.run(fail) == (False, None)
    folder = tmp_path / 'ops'
    state = json.loads((folder / 'scheduler.heartbeat.json').read_text())
    assert state['status'] == 'error' and state['completed_at']
    row = json.loads((folder / 'scheduler_errors.jsonl').read_text())
    assert row['stage'] == 'freeze' and 'Traceback' in row['traceback']
    assert pulse.run(lambda: 3) == (True, 3)
    assert pulse.state['last_success_at'] and pulse.state['error'] is None


def test_watchdog_uses_completion_and_keeps_recovered_alert(tmp_path):
    now = datetime.now(timezone.utc)
    folder = tmp_path / 'ops'
    for name in ('scheduler', 'direct-feeds', 'recorder'):
        ops_runtime.write_json(folder / f'{name}.heartbeat.json',
            dict(completed_at=(now-timedelta(seconds=601)).isoformat(),
                 updated_at=now.isoformat(), status='running', stage='stuck'))
    state = check(folder, now=now, disk_root=tmp_path)
    assert len([s for s in state['issues'] if 'no completed tick' in s]) == 3
    for name in ('scheduler', 'direct-feeds', 'recorder'):
        ops_runtime.write_json(folder / f'{name}.heartbeat.json',
                               dict(completed_at=now.isoformat(), status='ok'))
    with patch('research.ops.watchdog.shutil.disk_usage', return_value=type('D', (), {'free': 20_000_000_000})()):
        assert not check(folder, now=now, disk_root=tmp_path)['active']
    assert (folder / 'scheduler.alert.json').exists()


def make_raw(tmp_path):
    raw = tmp_path / 'data/raw'
    raw.mkdir(parents=True)
    old = raw / 'older/capture.json'
    old.parent.mkdir()
    old.write_text('{"capture": "' + 'a' * 10000 + '"}')
    now = time.time() + disk.AGE + 100
    fresh = raw / 'fresh.json'
    fresh.write_text('fresh')
    os.utime(fresh, (now, now))
    protected = tmp_path / 'data/lists/frozen.json'
    protected.parent.mkdir()
    protected.write_text('protected')
    (raw / 'linked.json').symlink_to(protected)
    (raw / 'live.db').write_text('never archive database')
    (raw / 'capture.lock').write_text('control')
    for i in range(3):
        p = tmp_path / 'data' / f'master.db.bak-{i}'
        p.write_text('backup')
        os.utime(p, (now-i, now-i))
    return raw, old, fresh, protected, now


def test_maintenance_dry_run_then_apply_is_safe_and_idempotent(tmp_path):
    raw, old, fresh, protected, now = make_raw(tmp_path)
    result = disk.maintain(tmp_path, now=now)
    assert result['raw_eligible_files'] == 1
    assert old.exists() and not (tmp_path / 'data/ops').exists()
    assert not (raw / disk.ARCHIVES).exists()
    result = disk.maintain(tmp_path, apply=True, now=now)
    assert old.exists()
    assert fresh.read_text() == 'fresh' and protected.read_text() == 'protected'
    assert (raw / 'live.db').exists() and (raw / 'capture.lock').exists()
    assert result['backups_removed'] == []
    assert len(list((tmp_path / 'data').glob('master.db.bak-*'))) == 3
    assert result['archives'][0]['removed_files'] == 0
    assert disk.verify_archive(Path(result['archives'][0]['archive']))[0]['path'] == 'older/capture.json'
    second = disk.maintain(tmp_path, apply=True, now=now)
    assert second['raw_eligible_files'] == 1 and not second['backups_removed']
    assert second['archives'][0]['archive'] == result['archives'][0]['archive']
    assert len(list((raw / disk.ARCHIVES).glob('*.tar.gz'))) == 1


def test_old_runtime_inputs_survive_maintenance(tmp_path):
    raw, old, fresh, protected, now = make_raw(tmp_path)
    paths = ('nhl_names.json', 'nfl_week_2020.csv', 'nfl_games.csv',
             'games_v2/nba_archive_10Y.json', 'nhl_box/2026020001.json')
    for name in paths:
        p = raw / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('runtime input')
    result = disk.maintain(tmp_path, apply=True, now=now)
    assert all((raw / name).read_text() == 'runtime input' for name in paths)
    assert all(r['removed_files'] == r['original_bytes_removed'] == 0
               for r in result['archives'])


def test_archive_verification_failure_preserves_every_original(tmp_path):
    raw, old, fresh, protected, now = make_raw(tmp_path)
    with patch.object(disk, 'verify_archive', side_effect=ValueError('corrupt archive')):
        with pytest.raises(ValueError, match='corrupt archive'):
            disk.maintain(tmp_path, apply=True, now=now)
    assert old.exists()
    assert len(list((tmp_path / 'data').glob('master.db.bak-*'))) == 3


def test_real_archive_corruption_is_detected(tmp_path):
    raw, old, fresh, protected, now = make_raw(tmp_path)
    result = disk.maintain(tmp_path, apply=True, now=now)
    archive = Path(result['archives'][0]['archive'])
    content = bytearray(archive.read_bytes())
    content[-8] ^= 1  # Damage the gzip CRC, after the tar end markers.
    archive.write_bytes(content)
    with pytest.raises((OSError, ValueError, __import__('tarfile').TarError)):
        disk.verify_archive(archive)


def test_changed_capture_is_kept_after_verification(tmp_path):
    raw, old, fresh, protected, now = make_raw(tmp_path)
    original = disk.verify_archive
    def change(path):
        rows = original(path)
        if str(path).endswith('.tar.gz'):
            old.write_text('changed concurrently')
        return rows
    with patch.object(disk, 'verify_archive', side_effect=change):
        result = disk.maintain(tmp_path, apply=True, now=now)
    assert old.read_text() == 'changed concurrently'
    assert result['archives'][0]['changed_files_kept'] == [str(old)]


def test_low_disk_alert(tmp_path):
    make_raw(tmp_path)
    with patch.object(disk.shutil, 'disk_usage', return_value=type('D', (), {'free': 14_999_999_999})()):
        result = disk.maintain(tmp_path, apply=True)
    assert result['low_disk_alert']
    assert json.loads((tmp_path / 'data/ops/disk.alert.json').read_text())['active']


def test_slow_news_worker_is_single_and_does_not_block_slot_loop(tmp_path):
    from recorder import run
    from recorder.storage import connect
    c = connect(tmp_path / 'snapshots.db')
    entered, release = threading.Event(), threading.Event()
    def blocked(*args):
        entered.set()
        release.wait(2)
    with patch.object(run, '_BACKGROUND', None), patch.object(run, 'run_background', blocked):
        assert run.launch_background(c, [], datetime.now(timezone.utc))
        assert entered.wait(1)
        assert not run.launch_background(c, [], datetime.now(timezone.utc))
        release.set()
        run._BACKGROUND.join(1)
    c.close()


def test_core_news_failure_cannot_prevent_minute_pregame_loop():
    import app
    import feeds
    callbacks = []
    class Thread:
        def __init__(self, target, **kwargs):
            callbacks.append(target)
        def start(self):
            pass
    with patch.object(app.threading, 'Thread', Thread), patch.object(app.time, 'sleep'), \
         patch.object(app, 'ops_loop') as minute_loop, patch('pregame_freeze.run') as freeze:
        app.scheduler_loop()
        component, fn = minute_loop.call_args.args
        with patch.object(app, 'slog'):
            fn()
    assert component == 'scheduler' and minute_loop.call_args.kwargs['interval'] == 60
    freeze.assert_called_once_with(app, include_paper=False, raise_errors=True)
    assert len(callbacks) == 2


def test_t3_payload_is_saved_before_slow_sources_and_deduplicates():
    from recorder import run
    from recorder.storage import connect
    now = datetime.now(timezone.utc)
    e = dict(event_id='g', league='nhl', start_utc=(now+timedelta(seconds=160)).isoformat())
    c = connect(':memory:')
    with patch.object(run, 'Sources') as source:
        source.return_value.summary.return_value = None
        run.capture_urgent(c, object(), [e], now)
        run.capture_urgent(c, object(), [e], now)
        source.return_value.summary.assert_called_once_with(e)
    saved = c.execute("SELECT slot,status,source FROM snapshot_run").fetchone()
    assert tuple(saved) == ('T-3m', 'ok', 'ESPN pregame')
    c.close()
