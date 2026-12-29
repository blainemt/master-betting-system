import json
import socket
import sqlite3

import pytest

from scripts import confident_picks_rebuild as pipeline

DAY = '2026-10-28'


@pytest.fixture
def inputs(tmp_path, monkeypatch):
    import daily_top50 as d
    from scripts import dump_confident_tickets as dump
    monkeypatch.setattr(dump, "wave_dir", lambda day: tmp_path / "wave17")
    from engine import placeable
    db = tmp_path / 'master.db'
    rows = [dict(event_id=str(i), market='moneyline', selection='home', p_model=.94, ask=.85) for i in range(2)]
    rows.append(dict(event_id='bad', market='moneyline', p_model=.50, ask=.85))
    for row in rows:
        row['start_utc'] = '2099-10-29T02:00:00+00:00'
    with sqlite3.connect(db) as conn:
        d.ensure(conn)
        conn.execute('INSERT INTO list_snapshots(tag,list_date,version,created_at,content_sha,n,rows_json,params_json) VALUES(?,?,?,?,?,?,?,?)',
                     ('list:daily_top50', DAY, 1, 'frozen', 'original', len(rows), json.dumps(rows), '{}'))
    def cached(conn, recorder, day, **kwargs):
        with pytest.raises(sqlite3.OperationalError):
            conn.execute('CREATE TABLE forbidden(x)')
        result = placeable.select([])
        return dict(result, model_excluded={}, near_misses=[])
    monkeypatch.setattr(placeable, 'build', cached)
    monkeypatch.setattr(socket, 'create_connection', lambda *a, **kw: pytest.fail('network forbidden'))
    return db, tmp_path / 'absent-recorder.db'


def test_dry_run_writes_nothing(inputs, tmp_path):
    db, recorder = inputs
    before = db.read_bytes()
    output = tmp_path / 'reports'
    result = pipeline.rebuild(DAY, db, recorder, dry_run=True, write_placeable=True, output_dir=output)
    assert len(result['admitted_legs']) == result['hc']['admitted'] == 2
    assert len(result['paper_tickets']) == 1
    assert result['failure_counters']['placeable']
    assert db.read_bytes() == before
    assert not recorder.exists() and not output.exists()


def test_report_and_append_only_idempotence(inputs, tmp_path):
    db, recorder = inputs
    first = pipeline.rebuild(DAY, db, recorder, output_dir=tmp_path, write_placeable=True)
    second = pipeline.rebuild(DAY, db, recorder, output_dir=tmp_path, write_placeable=True)
    assert first['snapshot']['created'] and not second['snapshot']['created']
    saved = json.loads((tmp_path / f'confident_board_{DAY}.json').read_text())
    assert saved['paper'] and saved['offline']
    assert saved['readiness']['status'] == 'NOT-READY'
    assert saved['quote_freshness']['max_quote_age_minutes'] == 5
    assert saved['readiness']['orders_placed'] is False
    assert saved['paper_tickets']
    text = (tmp_path / 'TICKETS_READY.md').read_text()
    assert 'Status: NOT-READY' in text and '0.88360000' in text
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT content_sha FROM list_snapshots WHERE tag='list:daily_top50'").fetchone()[0] == 'original'
        assert conn.execute("SELECT count(*) FROM list_snapshots WHERE tag='list:placeable'").fetchone()[0] == 1
    assert not list(tmp_path.glob('*.tmp'))


def test_missing_master_does_not_create(tmp_path):
    with pytest.raises(sqlite3.OperationalError):
        pipeline.rebuild(DAY, tmp_path / 'missing.db', tmp_path / 'recorder.db', dry_run=True)
    assert not list(tmp_path.iterdir())


def test_lineup_stamps_copies_with_explicit_cache(inputs, tmp_path, monkeypatch):
    from engine import blowout
    db, recorder = inputs
    seen = []
    def stamp(row, conn):
        seen.append(conn)
        return dict(row, lineup_evidence_source='fixture')
    monkeypatch.setattr(blowout, 'freeze_lineup', stamp)
    result = pipeline.rebuild(DAY, db, recorder, dry_run=True)
    assert seen and all(conn is not None for conn in seen)
    assert result['lineup']['changed'] == 3
    with sqlite3.connect(db) as conn:
        assert 'fixture' not in conn.execute('SELECT rows_json FROM list_snapshots').fetchone()[0]


def test_cli_real_cached_builder_offline(tmp_path):
    import subprocess
    import sys
    db = tmp_path / 'empty.db'
    with sqlite3.connect(db) as conn:
        conn.execute('CREATE TABLE events(event_id,league,start_utc,home,away,home_abbr,away_abbr)')
        conn.execute('CREATE TABLE pick_log(event_id,ranking_source,shown_at,start_utc)')
    output = tmp_path / 'reports'
    command = [sys.executable, str(pipeline.ROOT / 'scripts/confident_picks_rebuild.py'),
               '--date', DAY, '--db', str(db), '--recorder-db', str(tmp_path / 'missing.db'),
               '--output-dir', str(output)]
    run = subprocess.run(command, text=True, capture_output=True, timeout=30)
    assert run.returncode == 0, run.stderr
    report = json.loads(run.stdout)
    assert report['admitted_legs'] == report['paper_tickets'] == []
    assert (output / f'confident_board_{DAY}.json').exists()


def test_empty_write_requested_appends_expiration(inputs, tmp_path, monkeypatch):
    import hc_scanner
    db, recorder = inputs
    monkeypatch.setattr(hc_scanner, 'load_frozen', lambda *args: ([], []))
    result = pipeline.rebuild(DAY, db, recorder, output_dir=tmp_path, write_placeable=True)
    assert result['admitted_legs'] == [] and result['snapshot']['created']
    assert result['readiness']['status'] == 'EMPTY'
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT count(*) FROM list_snapshots WHERE tag='list:placeable'").fetchone()[0] == 1


def test_optional_shadow_hook_and_lock_failure(inputs, tmp_path, monkeypatch):
    db, recorder = inputs
    shadow = tmp_path / 'shadow.sqlite3'
    monkeypatch.setenv('MB_LIVE_SHADOW_LEDGER', '1')
    monkeypatch.setenv('MB_LIVE_SHADOW_LEDGER_PATH', str(shadow))
    pipeline.rebuild(DAY, db, recorder, dry_run=True)
    assert not shadow.exists()
    result = pipeline.rebuild(DAY, db, recorder, output_dir=tmp_path)
    assert result['shadow_ledger']['created']
    with sqlite3.connect(shadow) as conn:
        payload = json.loads(conn.execute('SELECT payload FROM shadow_runs').fetchone()[0])
        assert len(payload['admitted_legs']) == 2
        assert payload['proposals']['tickets'][0]['n_legs'] == 2
        conn.execute('BEGIN EXCLUSIVE')
        locked = pipeline.rebuild(DAY, db, recorder, output_dir=tmp_path)
        assert locked['shadow_ledger'] == dict(created=False, error='OperationalError')
        assert locked['readiness']['admitted'] == 2


def test_shadow_hook_default_off(inputs, tmp_path, monkeypatch):
    db, recorder = inputs
    monkeypatch.delenv('MB_LIVE_SHADOW_LEDGER', raising=False)
    result = pipeline.rebuild(DAY, db, recorder, output_dir=tmp_path)
    assert 'shadow_ledger' not in result


def test_tip_expires_confirmed_frozen_legs_and_appends_empty(inputs, tmp_path):
    from datetime import datetime
    db, recorder = inputs
    before = datetime.fromisoformat('2099-10-29T01:59:59+00:00')
    tip = datetime.fromisoformat('2099-10-29T02:00:00+00:00')
    ready = pipeline.rebuild(DAY, db, recorder, output_dir=tmp_path, write_placeable=True, now=before)
    assert len(ready['admitted_legs']) == 2 and ready['paper_tickets']
    expired = pipeline.rebuild(DAY, db, recorder, output_dir=tmp_path, write_placeable=True, now=tip)
    assert expired['admitted_legs'] == expired['paper_tickets'] == []
    assert expired['snapshot']['version'] == ready['snapshot']['version'] + 1
    assert 'Status: EMPTY' in (tmp_path / 'TICKETS_READY.md').read_text()
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT n FROM list_snapshots WHERE tag='list:placeable' ORDER BY version DESC LIMIT 1").fetchone()[0] == 0
