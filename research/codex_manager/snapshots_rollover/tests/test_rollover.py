import importlib.util
import json
import subprocess
import sqlite3
import sys
import threading
import time
from pathlib import Path

import pytest

import rollover
from conftest import REPO, SCRATCH, count, digest, make_src, run_cli, ts_for

PATCH = Path(__file__).resolve().parents[1] / 'patches' / 'rollover_support.patch'


@pytest.fixture
def patched_tree(work):
    """repo files + patch applied in a scratch tree (never in the repo)."""
    tree = work / 'tree'
    for f in ('recorder/storage.py', 'recorder/__init__.py', 'sqlite_support.py', 'models/__init__.py',
              'models/history_freshness.py', 'models/history_freshness_nhl.py', 'models/pick_tracking.py', 'recorder/kalshi_alt_review.py'):
        (tree / f).parent.mkdir(parents=True, exist_ok=True)
        (tree / f).write_text((REPO / f).read_text())
    subprocess.run(['git', 'apply', str(PATCH)], cwd=tree, check=True)
    return tree


def load(tree, relpath, name):
    sys.path.insert(0, str(tree))
    spec = importlib.util.spec_from_file_location(name, tree / relpath, submodule_search_locations=None)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m



CUT = ts_for(100)          # rows with ts < CUT, i.e. ids 1..99 (id i has ts_for(i)), move
BIG = ('kalshi_ladder_snapshot', 'news_lag', 'kalshi_offer_page')
ALL = ','.join(rollover.TABLE_TS)


def snap(path):
    return {t: digest(path, t) for t in rollover.TABLE_TS}


def sha_file(p):
    return rollover.file_sha256(p)


# ------------------------------------------------------------------ dry-run
def test_dry_run_is_default_and_writes_nothing(work, capsys):
    src = make_src(work / 'snapshots.db')
    before_main, before = sha_file(src), snap(src)
    arch = work / 'arch.db'
    assert run_cli('--src', src, '--archive', arch, '--cutoff', CUT) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan['mode'] == 'dry-run'
    for t in BIG:
        e = plan['tables'][t]
        assert e['status'] == 'ok' and e['cutoff_id'] == 99 and e['rows'] == 99 and e['est_bytes'] > 0
        assert e['boundary_ts'] < CUT and e['nonmonotone_samples'] == 0
    assert not arch.exists() and not list(work.glob('*.manifest.json'))
    assert snap(src) == before                      # row data identical
    assert sha_file(src) == before_main             # main db file byte-identical (WAL not checkpointed by us)


def test_dry_run_reports_blocked_apply_for_strict_triggers(work, capsys):
    src = make_src(work / 's.db', strict=True)
    run_cli('--src', src, '--cutoff', CUT)
    plan = json.loads(capsys.readouterr().out)
    assert 'refused' in plan['apply_blocked_by'] and 'install-gate' in plan['apply_blocked_by']
    assert plan['tables']['news_lag']['trigger'] == 'strict'


def test_dry_run_rejects_src_writes_even_if_archive_given(work):
    src = make_src(work / 's.db')
    c = sqlite3.connect(f'file:{src}?mode=ro', uri=True)
    with pytest.raises(sqlite3.OperationalError):
        c.execute('CREATE TABLE x(a)')               # the connection the script uses is genuinely read-only


def test_cutoff_edge_cases(work):
    src = make_src(work / 's.db', n=50)
    c = rollover.open_ro(src)
    assert rollover.find_cutoff_id(c, 'news_lag', 'as_of', ts_for(1))[0] is None                 # nothing strictly older
    assert rollover.find_cutoff_id(c, 'news_lag', 'as_of', ts_for(2))[0] == 1
    assert rollover.find_cutoff_id(c, 'news_lag', 'as_of', ts_for(1000))[0] == 50                 # everything older
    assert rollover.find_cutoff_id(c, 'news_lag', 'as_of', ts_for(31))[0] == 30


def test_cutoff_with_id_gaps(work):
    src = make_src(work / 's.db', n=60, tables=('news_lag',))
    w = sqlite3.connect(src, isolation_level=None)
    w.execute('DROP TRIGGER immutable_news_lag_DELETE')
    w.execute('DELETE FROM news_lag WHERE id % 3 = 0 OR id BETWEEN 20 AND 24')
    w.close()
    c = rollover.open_ro(src)
    cid = rollover.find_cutoff_id(c, 'news_lag', 'as_of', ts_for(30))[0]
    assert cid == 29 and c.execute('SELECT count(*) FROM news_lag WHERE id<=? AND as_of<?', (cid, ts_for(30))).fetchone()[0] == c.execute(
        'SELECT count(*) FROM news_lag WHERE as_of<?', (ts_for(30),)).fetchone()[0]


# ------------------------------------------------------------------ copy-only
def test_copy_only_copies_verifies_and_never_touches_src(work, capsys):
    src = make_src(work / 's.db')
    before = snap(src)
    arch = work / 'arch.db'
    assert run_cli('--src', src, '--archive', arch, '--cutoff', CUT, '--copy-only', '--batch', 40, '--seal') == 0
    assert snap(src) == before
    man = json.loads((work / 'arch.manifest.json').read_text())
    assert man['sealed'] and man['file_sha256'] == sha_file(arch)
    for t in BIG:
        m = man['tables'][t]
        assert (m['lo_id'], m['hi_id'], m['rows'], m['batches'], m['deleted']) == (1, 99, 99, 3, 0)
        assert digest(arch, t) == digest(src, t, 'id<=99')
        assert count(arch, t) == 99
    assert 'sqlite_autoindex_kalshi_ladder_snapshot_1' in {r[0] for r in sqlite3.connect(arch).execute('select name from sqlite_master')}
    assert count(arch, 'event_snapshot') == 0 if 'event_snapshot' in {r[0] for r in sqlite3.connect(arch).execute('select name from sqlite_master')} else True


def test_archive_schema_matches_source_incl_indexes_and_triggers(work):
    src = make_src(work / 's.db')
    arch = work / 'arch.db'
    assert run_cli('--src', src, '--archive', arch, '--cutoff', CUT, '--copy-only', '--tables', ALL) == 0
    s, a = sqlite3.connect(src), sqlite3.connect(arch)
    q = "select name, replace(sql, 'IF NOT EXISTS ', '') from sqlite_master where sql is not null and type in ('table','index') and name not like 'sqlite_%'"
    src_objs = dict(s.execute(q).fetchall())
    arc_objs = dict(a.execute(q).fetchall())
    for name, sql in arc_objs.items():
        if name != 'rollover_batch':
            assert src_objs[name] == sql
    for t in rollover.TABLE_TS:   # tables with no rows < cutoff still get a schema
        assert t in arc_objs
    trig = {r[0] for r in a.execute("select name from sqlite_master where type='trigger'")}
    assert 'immutable_raw_blob_DELETE' in trig and 'immutable_raw_blob_UPDATE' in trig


def test_copy_is_idempotent_and_resumable(work):
    src = make_src(work / 's.db')
    arch = work / 'arch.db'
    for _ in range(2):
        assert run_cli('--src', src, '--archive', arch, '--cutoff', CUT, '--copy-only', '--batch', 25) == 0
    assert count(arch, 'news_lag') == 99 and digest(arch, 'news_lag') == digest(src, 'news_lag', 'id<=99')


def test_verify_failure_blocks_delete(work, capsys):
    src = make_src(work / 's.db', strict=False)
    arch = work / 'arch.db'
    run_cli('--src', src, '--archive', arch, '--cutoff', CUT, '--copy-only', '--max-batches', 1)       # seed archive
    a = sqlite3.connect(arch, isolation_level=None)
    a.execute('DROP TRIGGER immutable_kalshi_ladder_snapshot_DELETE')
    a.execute('DELETE FROM kalshi_ladder_snapshot WHERE id=5')
    a.execute("INSERT INTO kalshi_ladder_snapshot(id,source,payload_hash) VALUES(5,'tampered','tamper')")   # same id, wrong content
    a.close()
    before = snap(src)
    assert run_cli('--src', src, '--archive', arch, '--cutoff', CUT, '--apply') == rollover.EXIT_VERIFY
    assert 'verify FAILED' in capsys.readouterr().err
    assert snap(src) == before                              # nothing deleted anywhere


# ------------------------------------------------------------------ triggers / gate
def test_apply_refused_with_strict_triggers(work, capsys):
    src = make_src(work / 's.db', strict=True)
    before = snap(src)
    assert run_cli('--src', src, '--archive', work / 'a.db', '--cutoff', CUT, '--apply') == rollover.EXIT_TRIGGER
    err = capsys.readouterr().err
    assert 'append-only DELETE trigger' in err and 'rollover_support.patch' in err and '--install-gate' in err
    assert snap(src) == before and not (work / 'a.db').exists()


def test_install_gate_needs_apply_and_keeps_strictness(work, capsys):
    src = make_src(work / 's.db', strict=True)
    assert run_cli('--src', src, '--install-gate') == rollover.EXIT_ERR      # dry-run default: refuses to write
    c = sqlite3.connect(src)
    assert rollover.trigger_state(c, 'news_lag') == 'strict'
    c.close()
    assert run_cli('--src', src, '--install-gate', '--apply', '--tables', 'all') == 0
    c = sqlite3.connect(src, isolation_level=None)
    for t in rollover.TABLE_TS:
        assert rollover.trigger_state(c, t) == 'gated'
        assert c.execute("select count(*) from sqlite_master where name=?", (f'immutable_{t}_UPDATE',)).fetchone()[0] == 1
    with pytest.raises(sqlite3.IntegrityError, match='append only'):
        c.execute('DELETE FROM news_lag WHERE id=1')                          # still append-only for everybody else
    with pytest.raises(sqlite3.IntegrityError, match='append only'):
        c.execute("UPDATE news_lag SET book='x' WHERE id=1")
    assert c.execute('select count(*) from news_lag').fetchone()[0] == 240
    assert run_cli('--src', src, '--install-gate', '--apply', '--tables', 'all') == 0    # idempotent


def test_gate_is_never_visible_outside_its_transaction(work):
    src = make_src(work / 's.db', strict=False)
    a = sqlite3.connect(src, isolation_level=None)
    b = sqlite3.connect(src, isolation_level=None, timeout=0.05)
    a.execute('BEGIN IMMEDIATE')
    a.execute("INSERT INTO rollover_gate(tbl,lo_id,hi_id) VALUES('news_lag',1,10)")
    assert b.execute('select count(*) from rollover_gate').fetchone()[0] == 0     # others only see committed state
    with pytest.raises(sqlite3.OperationalError, match='locked'):
        b.execute('DELETE FROM news_lag WHERE id=1')                               # cannot ride on the open gate
    a.execute('ROLLBACK')
    assert b.execute('select count(*) from rollover_gate').fetchone()[0] == 0
    with pytest.raises(sqlite3.IntegrityError, match='append only'):
        b.execute('DELETE FROM news_lag WHERE id=1')


def test_gate_only_opens_for_its_table_and_range(work):
    src = make_src(work / 's.db', strict=False)
    c = sqlite3.connect(src, isolation_level=None)
    c.execute('BEGIN IMMEDIATE')
    c.execute("INSERT INTO rollover_gate(tbl,lo_id,hi_id) VALUES('news_lag',1,10)")
    c.execute('DELETE FROM news_lag WHERE id BETWEEN 1 AND 10')
    with pytest.raises(sqlite3.IntegrityError):
        c.execute('DELETE FROM news_lag WHERE id=11')                 # outside the range
    with pytest.raises(sqlite3.IntegrityError):
        c.execute('DELETE FROM raw_blob WHERE id=1')                  # other table
    c.execute('ROLLBACK')
    assert c.execute('select count(*) from news_lag').fetchone()[0] == 240


# ------------------------------------------------------------------ apply
def union_digest(tree, src, t):
    sa = load(tree, 'models/snapshot_archive.py', 'snapshot_archive_loaded')
    c = sa.connect_ro(src)
    try:
        cols = [r[1] for r in c.execute(f'PRAGMA main.table_info({t})')]
        return rollover.rows_digest(c.execute(f'SELECT {",".join(cols)} FROM {t} ORDER BY id'))
    finally:
        c.close()


def test_apply_end_to_end(work, patched_tree):
    src = make_src(work / 'snapshots.db', strict=False)
    full = snap(src)
    arch = work / 'snapshots_archive' / 'seg1.db'
    assert run_cli('--src', src, '--archive', arch, '--cutoff', CUT, '--apply', '--batch', 30, '--delete-chunk', 7, '--pause-ms', 0, '--seal') == 0
    for t in BIG:
        assert count(src, t) == 240 - 99 and count(src, t, 'id<=99') == 0           # moved rows are gone
        assert count(arch, t) == 99
    for t in rollover.TABLE_TS:
        if t not in BIG:
            assert digest(src, t) == full[t]                                         # untouched tables identical
    c = sqlite3.connect(src)
    assert c.execute('select count(*) from rollover_gate').fetchone()[0] == 0        # gate closed
    assert all(rollover.trigger_state(c, t) == 'gated' for t in rollover.TABLE_TS)   # triggers still in place
    man = json.loads((arch.parent / 'seg1.manifest.json').read_text())
    assert man['mode'] == 'apply' and man['tables']['news_lag']['deleted'] == 99
    for t in BIG:                                                                    # reader view == original table, in id order
        assert union_digest(patched_tree, src, t) == full[t]


def test_reader_view_never_duplicates_during_copy_before_delete(work, patched_tree):
    src = make_src(work / 'snapshots.db', strict=False)
    full = snap(src)
    arch = work / 'snapshots_archive' / 'seg1.db'
    assert run_cli('--src', src, '--archive', arch, '--cutoff', CUT, '--copy-only', '--seal') == 0     # copied, NOT deleted
    for t in BIG:
        assert union_digest(patched_tree, src, t) == full[t]


def test_reader_since_skips_old_segments_and_missing_is_loud(work, patched_tree):
    src = make_src(work / 'snapshots.db', strict=False)
    arch = work / 'snapshots_archive' / 'seg1.db'
    run_cli('--src', src, '--archive', arch, '--cutoff', CUT, '--apply', '--pause-ms', 0, '--seal')
    sa = load(patched_tree, 'models/snapshot_archive.py', 'snapshot_archive_loaded2')
    c = sa.connect_ro(src, since=ts_for(150))                  # window entirely inside the hot part: archive not attached
    assert [r[1] for r in c.execute('pragma database_list')] == ['main']
    c.close()
    c = sa.connect_ro(src, since=ts_for(10))
    assert c.execute('select count(*) from news_lag').fetchone()[0] == 240
    assert c.execute('select min(id), max(id) from news_lag').fetchone() == (1, 240)
    assert c.execute('select count(*) from event_snapshot').fetchone()[0] == 240     # unrolled tables untouched
    with pytest.raises(sqlite3.OperationalError):
        c.execute('delete from news_lag')                                           # still read-only (view and main)
    c.close()
    arch.rename(work / 'gone.db')
    with pytest.raises(sa.ArchiveMissingError):
        sa.connect_ro(src, since=ts_for(10))
    assert sa.connect_ro(src, since=ts_for(150)).execute('select count(*) from news_lag').fetchone()[0] == 141   # not needed -> fine
    with pytest.warns(RuntimeWarning):
        c = sa.connect_ro(src, since=ts_for(10), allow_missing=True)
    assert c.execute('select count(*) from news_lag').fetchone()[0] == 141


def test_reader_without_manifests_is_a_plain_ro_connection(work, patched_tree):
    src = make_src(work / 'snapshots.db', n=10)
    sa = load(patched_tree, 'models/snapshot_archive.py', 'snapshot_archive_loaded3')
    c = sa.connect_ro(src)
    assert [r[1] for r in c.execute('pragma database_list')] == ['main']
    assert c.execute('select count(*) from news_lag').fetchone()[0] == 10


def test_apply_with_missing_trigger_table_deletes_without_gate(work):
    src = make_src(work / 's.db', strict=False)
    c = sqlite3.connect(src, isolation_level=None)
    c.execute('DROP TRIGGER immutable_news_lag_DELETE')
    c.close()
    assert run_cli('--src', src, '--archive', work / 'a.db', '--cutoff', CUT, '--apply', '--tables', 'news_lag', '--pause-ms', 0) == 0
    assert count(src, 'news_lag') == 141


def test_apply_resumes_after_interruption(work):
    src = make_src(work / 's.db', strict=False)
    full = snap(src)
    arch = work / 'arch.db'
    for _ in range(3):
        assert run_cli('--src', src, '--archive', arch, '--cutoff', CUT, '--apply', '--batch', 20, '--max-batches', 2, '--pause-ms', 0) == 0
    assert run_cli('--src', src, '--archive', arch, '--cutoff', CUT, '--apply', '--batch', 20, '--pause-ms', 0) == 0
    for t in BIG:
        assert count(src, t, 'id<=99') == 0 and count(arch, t) == 99
        assert digest(arch, t) == digest(src, t, 'id<=0') or digest(arch, t)[0] == 99
    assert run_cli('--src', src, '--archive', arch, '--cutoff', CUT, '--apply', '--pause-ms', 0) == 0   # nothing left: no-op
    m = json.loads((work / 'arch.manifest.json').read_text())
    assert m['tables']['news_lag']['rows'] == 99


def test_delete_failure_rolls_back_chunk_and_closes_gate(work, capsys):
    src = make_src(work / 's.db', strict=False, tables=('news_lag',))
    c = sqlite3.connect(src, isolation_level=None)
    c.execute("CREATE TRIGGER sabotage BEFORE DELETE ON news_lag WHEN OLD.id=8 BEGIN SELECT RAISE(ABORT,'sabotage'); END")
    c.close()
    rc = run_cli('--src', src, '--archive', work / 'a.db', '--cutoff', CUT, '--apply', '--tables', 'news_lag', '--delete-chunk', 5, '--pause-ms', 0)
    assert rc == rollover.EXIT_ERR and 'sabotage' in capsys.readouterr().err
    assert count(src, 'news_lag', 'id<=5') == 0 and count(src, 'news_lag', 'id BETWEEN 6 AND 10') == 5    # chunk 1 committed, chunk 2 rolled back whole
    assert count(src, 'rollover_gate') == 0


def test_recorder_can_write_between_delete_chunks(work):
    src = make_src(work / 's.db', n=600, strict=False, tables=('news_lag',))
    errs, done = [], []

    def recorder():
        c = sqlite3.connect(src, timeout=5, isolation_level=None)
        i = 10_000
        while not done:
            i += 1
            try:
                c.execute("INSERT OR IGNORE INTO news_lag(id,news_event_id,payload_hash) VALUES(?,?,?)", (i, i, f'rec{i}'))
            except sqlite3.Error as e:
                errs.append(e)
            time.sleep(0.002)
        done.append(i)
    th = threading.Thread(target=recorder)
    th.start()
    time.sleep(.05)
    rc = run_cli('--src', src, '--archive', work / 'a.db', '--cutoff', ts_for(400), '--apply', '--tables', 'news_lag',
                 '--batch', 100, '--delete-chunk', 20, '--pause-ms', 20)
    n_before = len(done)
    done.append('x')
    th.join()
    assert rc == 0 and not errs
    assert count(src, 'news_lag', 'id>10000') > 20                     # the recorder kept inserting during the rollover
    assert count(src, 'news_lag', 'id<=399') == 0 and count(src, 'news_lag', 'id BETWEEN 400 AND 600') == 201


def test_disk_floor_stops_before_touching_anything(work, capsys):
    src = make_src(work / 's.db', strict=False)
    before = snap(src)
    rc = run_cli('--src', src, '--archive', work / 'a.db', '--cutoff', CUT, '--apply', '--min-free-bytes', 1 << 60)
    assert rc == rollover.EXIT_DISK
    assert snap(src) == before


def test_archive_larger_than_free_space_demands_segments(work, capsys, monkeypatch):
    src = make_src(work / 's.db', strict=False)
    monkeypatch.setattr(rollover, 'free_bytes', lambda p: 50_000)
    rc = run_cli('--src', src, '--archive', work / 'a.db', '--cutoff', CUT, '--copy-only', '--min-free-bytes', 1)
    assert rc == rollover.EXIT_DISK and '--max-bytes' in capsys.readouterr().err


def test_segments_max_bytes(work):
    src = make_src(work / 's.db', strict=False)
    a1, a2 = work / 'seg1.db', work / 'seg2.db'
    assert run_cli('--src', src, '--archive', work / 'probe.db', '--cutoff', CUT, '--copy-only', '--max-batches', 0) == 0
    base = (work / 'probe.db').stat().st_size                       # schema-only archive size
    assert run_cli('--src', src, '--archive', a1, '--cutoff', CUT, '--apply', '--max-bytes', base + 8192, '--batch', 10, '--seal', '--pause-ms', 0) == 0
    assert run_cli('--src', src, '--archive', a2, '--cutoff', CUT, '--apply', '--batch', 50, '--seal', '--pause-ms', 0) == 0
    for t in BIG:
        n1, n2 = count(a1, t), count(a2, t)
        assert n1 + n2 == 99
        assert count(src, t, 'id<=99') == 0
    assert 0 < count(a1, 'kalshi_ladder_snapshot') < 99          # segment 1 stopped early (only the first table, partly)
    m1 = json.loads((work / 'seg1.manifest.json').read_text())
    assert m1['sealed'] and m1['tables']['kalshi_ladder_snapshot']['hi_id'] < json.loads((work / 'seg2.manifest.json').read_text())['tables']['kalshi_ladder_snapshot']['lo_id']


def test_vacuum_plan_reports_without_vacuuming(work, capsys):
    src = make_src(work / 's.db', strict=False)
    before = sha_file(src)
    run_cli('--src', src, '--archive', work / 'a.db', '--cutoff', CUT, '--apply', '--pause-ms', 0)
    capsys.readouterr()
    sz = Path(src).stat().st_size
    assert run_cli('--src', src, '--vacuum-plan') == 0
    r = json.loads(capsys.readouterr().out)
    assert r['auto_vacuum'] == 'NONE' and r['incremental_vacuum_reclaims_bytes'] == 0 and 'NO-OP' in r['incremental_vacuum_note']
    assert r['freelist_bytes'] > 0 and r['full_vacuum_would_reclaim_bytes'] == r['freelist_bytes']
    assert r['full_vacuum_needs_free_bytes'] > 0
    assert Path(src).stat().st_size == sz                           # not vacuumed


def test_vacuum_plan_incremental(work, capsys):
    src = work / 'i.db'
    c = sqlite3.connect(src, isolation_level=None)
    c.execute('PRAGMA auto_vacuum=2')
    c.execute('CREATE TABLE t(a)')
    c.execute('INSERT INTO t VALUES(zeroblob(200000))')
    c.execute('DELETE FROM t')
    c.close()
    assert run_cli('--src', src, '--vacuum-plan') == 0
    r = json.loads(capsys.readouterr().out)
    assert r['auto_vacuum'] == 'INCREMENTAL' and r['incremental_vacuum_reclaims_bytes'] == r['freelist_bytes'] > 0


def test_args_validation(work, capsys):
    src = make_src(work / 's.db', n=5)
    assert run_cli('--src', src, '--apply', '--dry-run', '--cutoff', '1d') == 1
    assert run_cli('--src', src, '--cutoff', '1d', '--tables', 'nope') == 1
    assert run_cli('--src', src, '--cutoff', CUT, '--copy-only') == 1     # --archive required
    assert run_cli('--src', src, '--cutoff', CUT, '--copy-only', '--archive', src) == 1   # archive must not be src


def test_relative_cutoff():
    now = rollover.dt.datetime(2026, 12, 8, tzinfo=rollover.dt.timezone.utc)
    assert rollover.parse_cutoff('14d', now) == '2026-11-24T00:00:00+00:00'
    assert rollover.parse_cutoff('2026-11-25', now) == '2026-11-25T00:00:00+00:00'


# ------------------------------------------------------------------ real schema / recorder patch
def test_fixture_schema_matches_live_schema_if_available():
    live = REPO / 'data/snapshots.db'
    if not live.exists():
        pytest.skip('no live db')
    c = sqlite3.connect(f'file:{live}?mode=ro', uri=True)      # read-only, sqlite_master only
    live_sql = {r[0]: r[1] for r in c.execute("select name, sql from sqlite_master where sql is not null")}
    fx = sqlite3.connect(':memory:')
    fx.executescript((Path(__file__).parent / 'real_schema.sql').read_text())
    fx_sql = {r[0]: r[1] for r in fx.execute("select name, sql from sqlite_master where sql is not null")}
    assert fx_sql == live_sql, 'schema drifted: regenerate tests/real_schema.sql'


def test_patch_applies_check_against_repo():
    r = subprocess.run(['git', 'apply', '--check', str(PATCH)], cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_patched_storage_trigger_text_equals_rollover(patched_tree, work):
    st = load(patched_tree, 'recorder/storage.py', 'storage_patched')
    for t in st.SCHEMAS:
        assert st.delete_trigger_sql(t) == rollover.gated_trigger_sql(t)
    c = st.connect(str(work / 'fresh.db'))
    for t in st.SCHEMAS:
        assert rollover.trigger_state(c, t) == 'gated'
    assert st.insert(c, 'news_event', sport='nba', event_id='1', first_seen_at='x') == 1      # recorder insert path unchanged
    with pytest.raises(sqlite3.IntegrityError, match='append only'):
        c.execute('DELETE FROM news_event')
    with pytest.raises(sqlite3.IntegrityError, match='append only'):
        c.execute("UPDATE news_event SET sport='x'")
    c.close()


def test_patched_storage_migrates_legacy_db_atomically_and_idempotently(patched_tree, work):
    src = make_src(work / 's.db', strict=True)
    st = load(patched_tree, 'recorder/storage.py', 'storage_patched2')
    c = st.connect(str(src))
    assert all(rollover.trigger_state(c, t) == 'gated' for t in st.SCHEMAS)
    assert {r[0] for r in c.execute("select name from sqlite_master where type='trigger' and name like '%UPDATE'")} >= {f'immutable_{t}_UPDATE' for t in st.SCHEMAS}
    c.close()
    c = st.connect(str(src))                                                          # second connect: no-op
    assert all(rollover.trigger_state(c, t) == 'gated' for t in st.SCHEMAS)
    with pytest.raises(sqlite3.IntegrityError, match='append only'):
        c.execute('DELETE FROM raw_blob WHERE id=1')
    c.close()


def test_unpatched_recorder_leaves_gated_triggers_alone(work):
    """Old recorder code (CREATE TRIGGER IF NOT EXISTS) running against an already-gated DB must not revert it."""
    src = make_src(work / 's.db', strict=False)
    spec = importlib.util.spec_from_file_location('storage_orig', REPO / 'recorder/storage.py')
    sys.path.insert(0, str(REPO))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    c = m.connect(str(src))
    assert all(rollover.trigger_state(c, t) == 'gated' for t in m.SCHEMAS)
    c.close()
    assert run_cli('--src', src, '--archive', work / 'a.db', '--cutoff', CUT, '--apply', '--pause-ms', 0) == 0
    assert count(src, 'news_lag', 'id<=99') == 0


def test_end_to_end_legacy_db_via_install_gate_then_reader_patch(patched_tree, work):
    """legacy strict DB -> --install-gate -> --apply -> patched history_freshness reads identical finals from the archive."""
    import json as j, zlib
    src = make_src(work / 'snapshots.db', strict=True, n=30, tables=('raw_blob',))
    w = sqlite3.connect(src, isolation_level=None)
    # replace synthetic raw_blob rows with ESPN-scoreboard-looking rows: one completed NBA game per row
    w.execute('DROP TRIGGER immutable_raw_blob_DELETE'); w.execute('DROP TRIGGER immutable_raw_blob_UPDATE')
    w.execute('DELETE FROM raw_blob')
    for i in range(1, 31):
        ev = {'events': [{'id': str(1000 + i), 'date': ts_for(i), 'season': {'type': 2},
                          'competitions': [{'status': {'type': {'completed': True}}, 'neutralSite': False, 'competitors': [
                              {'homeAway': 'home', 'score': '100', 'team': {'id': '1', 'abbreviation': 'BOS'}},
                              {'homeAway': 'away', 'score': '90', 'team': {'id': '2', 'abbreviation': 'NYK'}}]}]}]}
        w.execute("INSERT INTO raw_blob(id,source,league,url,body,sha256,fetched_at,slot,payload_hash) VALUES(?,?,?,?,?,?,?,?,?)",
                  (i, 'ESPN scoreboard', 'nba', 'u', zlib.compress(j.dumps(ev).encode()), 's', ts_for(i), 'x', f'h{i}'))
    w.execute("CREATE TRIGGER immutable_raw_blob_DELETE BEFORE DELETE ON raw_blob BEGIN SELECT RAISE(ABORT,'append only'); END")
    w.execute("CREATE TRIGGER immutable_raw_blob_UPDATE BEFORE UPDATE ON raw_blob BEGIN SELECT RAISE(ABORT,'append only'); END")
    w.close()
    sys.path.insert(0, str(patched_tree))
    for k in [k for k in sys.modules if k == 'models' or k.startswith('models.')]:
        del sys.modules[k]
    from models import history_freshness as hf
    assert str(patched_tree) in hf.__file__
    asof = ts_for(40)
    before = hf.recorder_finals(asof, db=src, since='2026-10-01')
    assert len(before) == 30
    assert run_cli('--src', src, '--archive', work / 'snapshots_archive' / 'seg1.db', '--cutoff', ts_for(20), '--apply', '--tables', 'raw_blob') == rollover.EXIT_TRIGGER
    assert run_cli('--src', src, '--install-gate', '--apply', '--tables', 'raw_blob') == 0
    assert run_cli('--src', src, '--archive', work / 'snapshots_archive' / 'seg1.db', '--cutoff', ts_for(20), '--apply', '--tables', 'raw_blob',
                   '--seal', '--pause-ms', 0) == 0
    assert count(src, 'raw_blob') == 11                                         # ids 20..30 remain (19 moved)
    after = hf.recorder_finals(asof, db=src, since='2026-10-01')                # reader finds the archive next to the db
    assert after == before
    # offloaded to Drive -> loud, never silently stale
    (work / 'snapshots_archive' / 'seg1.db').rename(work / 'seg1.offloaded')
    from models import snapshot_archive
    with pytest.raises(snapshot_archive.ArchiveMissingError, match='seg1.db'):
        hf.recorder_finals(asof, db=src, since='2026-10-01')


# ------------------------------------------------------------------ rollback
def test_restore_puts_every_row_back_and_is_dry_run_by_default(work, capsys):
    src = make_src(work / 'snapshots.db', strict=False)
    full = snap(src)
    arch = work / 'snapshots_archive' / 'seg1.db'
    assert run_cli('--src', src, '--archive', arch, '--cutoff', CUT, '--apply', '--pause-ms', 0, '--seal') == 0
    assert count(src, 'news_lag') == 141
    capsys.readouterr()
    assert run_cli('--src', src, '--archive', arch, '--restore') == 0            # dry-run: nothing written
    r = json.loads(capsys.readouterr().out)
    assert r['applied'] is False and r['restore']['news_lag']['archive_rows'] == 99 and count(src, 'news_lag') == 141
    assert run_cli('--src', src, '--archive', arch, '--restore', '--apply', '--pause-ms', 0) == 0
    for t in BIG:
        assert digest(src, t) == full[t]                                           # bit-for-bit as before the rollover
    assert not (arch.parent / 'seg1.manifest.json').exists() and (arch.parent / 'seg1.manifest.json.restored').exists()
    assert run_cli('--src', src, '--archive', arch, '--restore', '--apply', '--pause-ms', 0) == 0      # idempotent
    assert count(src, 'news_lag') == 240


def test_reader_allow_missing_warns(work, patched_tree):
    src = make_src(work / 'snapshots.db', strict=False)
    arch = work / 'snapshots_archive' / 'seg1.db'
    run_cli('--src', src, '--archive', arch, '--cutoff', CUT, '--apply', '--pause-ms', 0, '--seal')
    arch.rename(work / 'gone.db')
    sa = load(patched_tree, 'models/snapshot_archive.py', 'snapshot_archive_loaded4')
    with pytest.warns(RuntimeWarning, match='INCOMPLETE'):
        sa.connect_ro(src, allow_missing=True)


def test_wal_backlog_guard_stops_cleanly(work, monkeypatch, capsys):
    src = make_src(work / 's.db', strict=False)
    monkeypatch.setattr(rollover, 'wal_backlog_bytes', lambda con, ps: 10 ** 9)       # a reader that never lets the WAL drain
    rc = run_cli('--src', src, '--archive', work / 'a.db', '--cutoff', CUT, '--apply', '--delete-chunk', 5, '--checkpoint-chunks', 1,
                 '--wal-wait-s', 0, '--pause-ms', 0, '--max-wal-bytes', 1000)
    assert rc == rollover.EXIT_DISK and 'WAL backlog' in capsys.readouterr().err
    assert count(src, 'rollover_gate') == 0
    # whatever was deleted is fully archived: union view loses nothing
    for t in BIG:
        assert count(src, t) + count(work / 'a.db', t, 'id>0') >= 240


def test_real_wal_checkpoint_keeps_backlog_small_during_apply(work):
    src = make_src(work / 's.db', n=400, strict=False, tables=('kalshi_ladder_snapshot',))
    rc = run_cli('--src', src, '--archive', work / 'a.db', '--cutoff', ts_for(350), '--apply', '--tables', 'kalshi_ladder_snapshot',
                 '--delete-chunk', 20, '--checkpoint-chunks', 2, '--pause-ms', 0)
    assert rc == 0
    c = sqlite3.connect(src, isolation_level=None)
    busy, log, ckpt = c.execute('PRAGMA wal_checkpoint(PASSIVE)').fetchone()
    assert busy == 0 and log == ckpt                                      # fully backfilled at the end


# ------------------------------------------------------------------ findings from the independent Codex review
def test_manifest_is_published_before_rows_are_deleted(work, patched_tree, monkeypatch):
    src = make_src(work / 'snapshots.db', strict=False)
    full = snap(src)
    arch = work / 'snapshots_archive' / 'seg1.db'
    real, calls = rollover.delete_chunk, []

    def crash_second(*a, **k):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError('simulated crash mid-batch')
        return real(*a, **k)
    monkeypatch.setattr(rollover, 'delete_chunk', crash_second)
    with pytest.raises(RuntimeError):
        run_cli('--src', src, '--archive', arch, '--cutoff', CUT, '--apply', '--tables', 'news_lag', '--batch', 40, '--delete-chunk', 5, '--pause-ms', 0)
    man = json.loads((arch.parent / 'seg1.manifest.json').read_text())
    assert man['tables']['news_lag']['hi_id'] >= 40                  # batch was announced before its first delete
    assert count(src, 'news_lag', 'id<=5') == 0 and count(src, 'news_lag', 'id BETWEEN 6 AND 40') == 35
    assert union_digest(patched_tree, src, 'news_lag') == full['news_lag']      # readers lose nothing at the crash point


def test_never_empties_a_table(work, capsys):
    src = make_src(work / 'snapshots.db', strict=False, n=30, tables=('news_lag',))
    assert run_cli('--src', src, '--archive', work / 'a.db', '--cutoff', ts_for(1000), '--apply', '--tables', 'news_lag', '--pause-ms', 0) == 0
    assert count(src, 'news_lag') == 1 and count(src, 'news_lag', 'id=30') == 1        # newest row stays: rowids keep counting up
    assert count(work / 'a.db', 'news_lag') == 29


def test_moved_set_is_a_prefix_of_rows_all_older_than_cutoff(work):
    src = make_src(work / 'snapshots.db', strict=False, n=100, tables=('news_lag',))
    w = sqlite3.connect(src, isolation_level=None)
    w.execute('DROP TRIGGER immutable_news_lag_UPDATE')
    w.execute('UPDATE news_lag SET as_of=? WHERE id=40', (ts_for(500),))            # one late-stamped row inside the prefix
    w.close()
    assert run_cli('--src', src, '--archive', work / 'a.db', '--cutoff', ts_for(80), '--apply', '--tables', 'news_lag', '--pause-ms', 0) == 0
    assert count(src, 'news_lag', 'id<=39') == 0 and count(src, 'news_lag', 'id>=40') == 61   # stopped at the first row that is not < cutoff
    assert count(work / 'a.db', 'news_lag', "as_of >= '%s'" % ts_for(80)) == 0


def test_overlapping_segments_are_counted_once(work, patched_tree):
    src = make_src(work / 'snapshots.db', strict=False)
    full = snap(src)
    d = work / 'snapshots_archive'
    for n in ('seg1', 'seg2'):                                                      # two copy-only runs copy the same prefix
        assert run_cli('--src', src, '--archive', d / f'{n}.db', '--cutoff', CUT, '--copy-only', '--seal') == 0
    assert run_cli('--src', src, '--archive', d / 'seg3.db', '--cutoff', CUT, '--apply', '--seal', '--pause-ms', 0) == 0
    for t in BIG:
        assert union_digest(patched_tree, src, t) == full[t]


def test_partial_restore_keeps_other_segments_visible(work, patched_tree):
    src = make_src(work / 'snapshots.db', strict=False)
    full = snap(src)
    d = work / 'snapshots_archive'
    assert run_cli('--src', src, '--archive', d / 'seg1.db', '--cutoff', ts_for(50), '--apply', '--seal', '--pause-ms', 0) == 0
    assert run_cli('--src', src, '--archive', d / 'seg2.db', '--cutoff', CUT, '--apply', '--seal', '--pause-ms', 0) == 0
    assert run_cli('--src', src, '--archive', d / 'seg1.db', '--restore', '--apply', '--pause-ms', 0) == 0     # restore ONLY the older segment
    for t in BIG:
        assert count(src, t, 'id<50') == 49 and count(src, t, 'id BETWEEN 50 AND 99') == 0
        assert union_digest(patched_tree, src, t) == full[t]                        # seg2 rows (ids 50..99) still visible, nothing doubled


def test_reader_errors_are_loud(work, patched_tree):
    src = make_src(work / 'snapshots.db', strict=False)
    d = work / 'snapshots_archive'
    assert run_cli('--src', src, '--archive', d / 'seg1.db', '--cutoff', CUT, '--apply', '--seal', '--pause-ms', 0) == 0
    sa = load(patched_tree, 'models/snapshot_archive.py', 'snapshot_archive_loaded5')
    (d / 'bad.manifest.json').write_text('{not json')
    with pytest.raises(sa.ArchiveError, match='unreadable'):
        sa.connect_ro(src)
    with pytest.warns(RuntimeWarning, match='unreadable'):
        sa.connect_ro(src, allow_missing=True).close()
    (d / 'bad.manifest.json').unlink()
    import shutil
    m = json.loads((d / 'seg1.manifest.json').read_text())
    for i in range(2, 13):                                                        # 12 segments > MAX_ATTACH
        shutil.copy(d / 'seg1.db', d / f'seg{i:02d}.db')
        (d / f'seg{i:02d}.manifest.json').write_text(json.dumps(m))
    with pytest.raises(sa.ArchiveError, match='at most'):
        sa.connect_ro(src)


def test_reader_tolerates_schema_drift(work, patched_tree):
    src = make_src(work / 'snapshots.db', strict=False)
    d = work / 'snapshots_archive'
    run_cli('--src', src, '--archive', d / 'seg1.db', '--cutoff', CUT, '--apply', '--seal', '--pause-ms', 0)
    w = sqlite3.connect(src, isolation_level=None)
    w.execute('ALTER TABLE news_lag ADD COLUMN extra TEXT')                         # recorder gains a column after the segment was sealed
    w.close()
    sa = load(patched_tree, 'models/snapshot_archive.py', 'snapshot_archive_loaded6')
    c = sa.connect_ro(src)
    assert c.execute('select count(*), sum(extra is null) from news_lag').fetchone() == (240, 240)


def test_two_phase_flow_copy_only_then_apply_same_segment(work):
    src = make_src(work / 'snapshots.db', strict=False)
    arch = work / 'snapshots_archive' / 'seg1.db'
    assert run_cli('--src', src, '--archive', arch, '--cutoff', CUT, '--copy-only', '--batch', 30) == 0
    assert run_cli('--src', src, '--archive', arch, '--cutoff', CUT, '--apply', '--batch', 45, '--seal', '--pause-ms', 0) == 0
    man = json.loads((arch.parent / 'seg1.manifest.json').read_text())
    for t in BIG:
        m = man['tables'][t]
        assert m['rows'] == 99 and (m['lo_id'], m['hi_id']) == (1, 99)             # exact after seal despite the re-copied batches
        assert m['content_sha256'] == digest(arch, t)[1]
        assert count(src, t, 'id<=99') == 0
