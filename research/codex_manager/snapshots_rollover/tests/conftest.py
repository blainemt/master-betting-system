import hashlib
import json
import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import rollover  # noqa: E402

REPO = HERE.parents[3]
SCRATCH = Path('/workspace/tmp')
SCHEMA = (HERE / 'real_schema.sql').read_text()
T0 = rollover.dt.datetime(2026, 11, 1, tzinfo=rollover.dt.timezone.utc)


def ts_for(i, step_min=60):
    return (T0 + rollover.dt.timedelta(minutes=step_min * i)).isoformat()


def make_src(path, n=240, tables=None, strict=True, wal=True, step_min=60):
    """Synthetic snapshots.db built from the REAL schema (tests/real_schema.sql). n rows per table, hourly."""
    c = sqlite3.connect(str(path), isolation_level=None)
    if wal:
        c.execute('PRAGMA journal_mode=WAL')
    c.executescript(SCHEMA)
    if not strict:  # gated triggers (what the recorder patch / --install-gate produce)
        c.execute(rollover.GATE_DDL)
        for t in rollover.TABLE_TS:
            c.execute(f'DROP TRIGGER immutable_{t}_DELETE')
            c.execute(rollover.gated_trigger_sql(t))
    for t, ts_col in rollover.TABLE_TS.items():
        if tables and t not in tables:
            continue
        cols = [r[1] for r in c.execute(f'PRAGMA table_info({t})') if r[1] != 'id']
        types = {r[1]: r[2].upper() for r in c.execute(f'PRAGMA table_info({t})')}
        c.execute('BEGIN')
        for i in range(1, n + 1):
            row = {}
            for col in cols:
                ty = types[col]
                if col == 'payload_hash':
                    row[col] = hashlib.sha256(f'{t}:{i}'.encode()).hexdigest()
                elif col == ts_col:
                    row[col] = ts_for(i, step_min)
                elif col == 'status' and t == 'goalie_snapshot':
                    row[col] = 'confirmed'
                elif 'INT' in ty:
                    row[col] = i
                elif ty == 'REAL':
                    row[col] = i + .25
                elif ty == 'BLOB':
                    row[col] = (b'blob%d-' % i) * (1 + i % 5)
                else:
                    row[col] = f'{t}.{col}.{i}' + ('é' if i % 7 == 0 else '')
            if t == 'news_lag':
                row['news_event_id'] = i
            c.execute(f"INSERT INTO {t}(id,{','.join(row)}) VALUES(?,{','.join('?' for _ in row)})", (i, *row.values()))
        c.execute('COMMIT')
    c.close()
    return path


def digest(path, t, where='1'):
    c = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    try:
        cols = [r[1] for r in c.execute(f'PRAGMA table_info({t})')]
        return rollover.rows_digest(c.execute(f'SELECT {",".join(cols)} FROM {t} WHERE {where} ORDER BY id'))
    finally:
        c.close()


def count(path, t, where='1'):
    c = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    try:
        return c.execute(f'SELECT count(*) FROM {t} WHERE {where}').fetchone()[0]
    finally:
        c.close()


@pytest.fixture
def work():
    SCRATCH.mkdir(exist_ok=True)
    d = Path(tempfile.mkdtemp(prefix='snaproll_test_', dir=SCRATCH))
    yield d
    shutil.rmtree(d, ignore_errors=True)


def run_cli(*argv):
    return rollover.main([str(a) for a in argv])
