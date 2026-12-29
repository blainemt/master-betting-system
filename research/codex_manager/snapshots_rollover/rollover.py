#!/usr/bin/env python3
"""snapshots.db rollover: move old rows of the big append-only tables into a sealed archive DB.

Design, disk math, run plan and rollback: DESIGN.md (same folder).  Modes (strictly increasing power):

  (default) --dry-run   read-only plan.  Opens --src with mode=ro, writes NOTHING (no archive, no manifest).
  --copy-only           copies + verifies batches into --archive (INSERT OR IGNORE).  --src stays read-only.
  --apply               copy + verify, then deletes each verified batch from --src in small transactions.
  --install-gate --apply  one-time migration: replaces the strict `immutable_<t>_DELETE` triggers by the
                        gate-aware equivalent (see "Triggers" below).  Needed before the first --apply.
  --restore --archive A  rollback: put an archive's rows back into --src (INSERT OR IGNORE; dry-run unless --apply)
  --vacuum-plan         report what incremental_vacuum / VACUUM would reclaim (never runs either).

Triggers.  recorder/storage.py recreates (CREATE TRIGGER IF NOT EXISTS) a `BEFORE DELETE ... RAISE(ABORT,'append
only')` trigger on every history table at each connect.  This script never drops, disables or bypasses that
trigger.  The legitimate route is a gate-aware DELETE trigger that is identical in effect except that it lets a
delete through when a row in table `rollover_gate` covers OLD.id for that table.  The gate row is inserted and
removed INSIDE the same transaction as the DELETE, so no other connection can ever see it open (the recorder only
sees committed state), and a failed/rolled-back batch leaves nothing behind.  If the strict legacy trigger is still
in place the script REFUSES (exit 4) and says how to install the gate.  UPDATE triggers are never touched.

Never run --apply against the live data/snapshots.db without Blaine's explicit words.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import time
from pathlib import Path

VERSION = 1
# table -> timestamp column used for the cutoff (ISO strings, UTC; lexical order == time order)
TABLE_TS = {
    'event_snapshot': 'fetched_at', 'goalie_snapshot': 'fetched_at', 'injury_snapshot': 'fetched_at',
    'kalshi_ladder_snapshot': 'fetched_at', 'kalshi_offer_capture': 'fetched_at', 'kalshi_offer_page': 'fetched_at',
    'line_snapshot': 'fetched_at', 'lineup_snapshot': 'fetched_at', 'news_event': 'first_seen_at',
    'news_lag': 'as_of', 'raw_blob': 'fetched_at', 'snapshot_run': 'started_at',
}
# ~80% of the bytes, and not read by the NBA/NHL history_freshness path (raw_blob) or by pick_tracking (line_snapshot)
DEFAULT_TABLES = ('kalshi_ladder_snapshot', 'news_lag', 'kalshi_offer_page')
GATE_DDL = ('CREATE TABLE IF NOT EXISTS rollover_gate(tbl TEXT NOT NULL, lo_id INTEGER NOT NULL, '
            'hi_id INTEGER NOT NULL, batch_sha TEXT, opened_at TEXT)')
EXIT_OK, EXIT_ERR, EXIT_VERIFY, EXIT_TRIGGER, EXIT_DISK = 0, 1, 3, 4, 5


class RolloverError(Exception):
    def __init__(self, msg, code=EXIT_ERR):
        super().__init__(msg)
        self.code = code


def legacy_trigger_sql(t):
    return f"CREATE TRIGGER immutable_{t}_DELETE BEFORE DELETE ON {t} BEGIN SELECT RAISE(ABORT,'append only'); END"


def gated_trigger_sql(t):
    # keep byte-identical with recorder/storage.py (patches/rollover_support.patch); a test asserts it
    return (f"CREATE TRIGGER immutable_{t}_DELETE BEFORE DELETE ON {t} WHEN NOT EXISTS "
            f"(SELECT 1 FROM rollover_gate g WHERE g.tbl='{t}' AND OLD.id BETWEEN g.lo_id AND g.hi_id) "
            f"BEGIN SELECT RAISE(ABORT,'append only'); END")


def _norm(sql):
    return re.sub(r'\s+', ' ', (sql or '').strip()).rstrip(';')


# ----------------------------------------------------------------------------- connections
def uri(path, mode):
    return Path(path).resolve().as_uri() + f'?mode={mode}'


def open_ro(path, timeout=30):
    c = sqlite3.connect(uri(path, 'ro'), uri=True, timeout=timeout)
    c.execute('PRAGMA busy_timeout=%d' % (timeout * 1000))
    return c


def open_rw(path, timeout=30):
    c = sqlite3.connect(str(path), timeout=timeout, isolation_level=None)
    c.execute('PRAGMA busy_timeout=%d' % (timeout * 1000))
    return c


def parse_cutoff(s, now=None):
    """'2026-11-25T00:00:00+00:00' | '2026-11-25' | '14d' | '36h' -> ISO UTC string comparable with fetched_at."""
    now = now or dt.datetime.now(dt.timezone.utc)
    m = re.fullmatch(r'(\d+)\s*([dh])', s.strip())
    if m:
        delta = dt.timedelta(days=int(m[1])) if m[2] == 'd' else dt.timedelta(hours=int(m[1]))
        return (now - delta).isoformat()
    d = dt.datetime.fromisoformat(s.strip().replace('Z', '+00:00'))
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.astimezone(dt.timezone.utc).isoformat()


def free_bytes(path):
    p = Path(path)
    while not p.exists():
        p = p.parent
    return shutil.disk_usage(p).free


# ----------------------------------------------------------------------------- schema / triggers
def tables_in(con):
    return {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def columns(con, t):
    return [r[1] for r in con.execute(f'PRAGMA table_info({t})')]


def trigger_state(con, t):
    """'strict' | 'gated' | 'missing' | 'other' for the DELETE trigger of table t."""
    r = con.execute("SELECT sql FROM sqlite_master WHERE type='trigger' AND name=?", (f'immutable_{t}_DELETE',)).fetchone()
    if not r:
        return 'missing'
    s = _norm(r[0])
    if s == _norm(legacy_trigger_sql(t)):
        return 'strict'
    if s == _norm(gated_trigger_sql(t)):
        return 'gated'
    return 'other'


def gate_instructions():
    return ("Install the gate first, one of two ways (both need Blaine's explicit words for the live DB):\n"
            "  (a) apply patches/rollover_support.patch (recorder/storage.py migrates the trigger on next connect), or\n"
            "  (b) python3 rollover.py --src data/snapshots.db --install-gate --apply  (one transaction, UPDATE "
            "triggers untouched, strictness unchanged for every row outside an open gate).")


def install_gate(src, tables):
    con = open_rw(src)
    try:
        con.execute('BEGIN IMMEDIATE')
        con.execute(GATE_DDL)
        for t in tables:
            st = trigger_state(con, t)
            if st == 'other':
                raise RolloverError(f'immutable_{t}_DELETE has unexpected SQL; refusing to replace it', EXIT_TRIGGER)
            if st == 'strict':
                con.execute(f'DROP TRIGGER immutable_{t}_DELETE')
                con.execute(gated_trigger_sql(t))
        con.execute('COMMIT')
    except Exception:
        if con.in_transaction:
            con.execute('ROLLBACK')
        raise
    finally:
        con.close()
    return {t: 'gated' for t in tables}


def create_archive_schema(src_ro, arch, tables):
    """Same CREATE TABLE / CREATE INDEX text as the source (so identical columns, UNIQUE, CHECKs), plus the
    strict append-only triggers; the archive is immutable too."""
    arch.execute('BEGIN')
    arch.execute('CREATE TABLE IF NOT EXISTS rollover_batch(tbl TEXT, lo_id INTEGER, hi_id INTEGER, n INTEGER, '
                 'sha256 TEXT, copied_at TEXT, PRIMARY KEY(tbl, lo_id))')
    for t in tables:
        sql = src_ro.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()[0]
        arch.execute(re.sub(r'^CREATE TABLE ', 'CREATE TABLE IF NOT EXISTS ', sql, count=1))
        for (isql,) in src_ro.execute("SELECT sql FROM sqlite_master WHERE type='index' AND tbl_name=? AND sql IS NOT NULL", (t,)):
            arch.execute(re.sub(r'^CREATE (UNIQUE )?INDEX ', lambda m: f'CREATE {m.group(1) or ""}INDEX IF NOT EXISTS ', isql, count=1))
        for action in ('UPDATE', 'DELETE'):
            arch.execute(f"CREATE TRIGGER IF NOT EXISTS immutable_{t}_{action} BEFORE {action} ON {t} "
                         f"BEGIN SELECT RAISE(ABORT,'append only'); END")
    arch.execute('COMMIT')


# ----------------------------------------------------------------------------- hashing / sizing
def _ser(v):
    if v is None:
        return b'N'
    if isinstance(v, int):
        return b'I' + str(v).encode()
    if isinstance(v, float):
        return b'F' + v.hex().encode()
    if isinstance(v, str):
        b = v.encode('utf-8', 'surrogatepass')
        return b'S' + str(len(b)).encode() + b':' + b
    b = bytes(v)
    return b'B' + str(len(b)).encode() + b':' + b


def rows_digest(rows):
    h = hashlib.sha256()
    n = 0
    for r in rows:
        for v in r:
            h.update(_ser(v))
            h.update(b'\x1f')
        h.update(b'\x1e')
        n += 1
    return n, h.hexdigest()


def row_bytes(r):
    return sum(len(v) if isinstance(v, (str, bytes)) else 8 for v in r if v is not None) + len(r)


def find_cutoff_id(con, t, ts_col, cutoff):
    """Largest id whose ts < cutoff, assuming ts is non-decreasing in id (checked by sample_monotone). None if none."""
    lo, hi = con.execute(f'SELECT min(id), max(id) FROM {t}').fetchone()
    if lo is None:
        return None, None, None

    def ts(i):  # nearest existing row at or after i (ids are dense, so normally exact)
        r = con.execute(f'SELECT id, {ts_col} FROM {t} WHERE id>=? ORDER BY id LIMIT 1', (i,)).fetchone()
        return r
    first = ts(lo)
    if first[1] is None or first[1] >= cutoff:
        return None, lo, hi
    a, b = first[0], hi   # invariant: ts(a) < cutoff <= ts(rows at or after b); answer is the last existing id in [a, b)
    last = con.execute(f'SELECT {ts_col} FROM {t} WHERE id=?', (hi,)).fetchone()[0]
    if last is not None and last < cutoff:
        return hi, lo, hi
    while b - a > 1:
        mid = (a + b) // 2
        r = ts(mid)
        if r is None or r[1] is None or r[1] >= cutoff:
            b = mid
        else:
            a = r[0]
    return a, lo, hi


def sample_monotone(con, t, ts_col, cutoff, cutoff_id, hi, k=200, skew_hours=36):
    """Sample ids above the boundary; return how many carry a ts older than cutoff - skew (non-monotone evidence)."""
    import random
    if cutoff_id is None or cutoff_id >= hi:
        return 0
    rnd = random.Random(7)
    bad = 0
    limit = (dt.datetime.fromisoformat(cutoff) - dt.timedelta(hours=skew_hours)).isoformat()
    for _ in range(k):
        i = rnd.randint(cutoff_id + 1, hi)
        r = con.execute(f'SELECT {ts_col} FROM {t} WHERE id>=? ORDER BY id LIMIT 1', (i,)).fetchone()
        if r and r[0] and r[0] < limit:
            bad += 1
    return bad


def estimate_bytes(con, t, lo, hi, k=400):
    """(avg payload bytes/row, {index_name: avg key bytes}) from k evenly spread ids in [lo, hi]
    (random point reads; no table or index scan)."""
    cols = [c for c in columns(con, t) if c != 'id']
    idx = {}
    for name, in con.execute("SELECT name FROM sqlite_master WHERE type='index' AND tbl_name=?", (t,)):
        idx[name] = [r[2] for r in con.execute(f'PRAGMA index_info({name})') if r[2]]
    expr = ','.join(['+'.join(f'coalesce(length(CAST({c} AS BLOB)),0)' for c in cols)] +
                    ['+'.join(f'coalesce(length(CAST({c} AS BLOB)),0)' for c in ic) for ic in idx.values()])
    n = hi - lo + 1
    if n <= 0:
        return 0.0, {}
    step = max(1, n // k)
    tot = [0.0] * (1 + len(idx))
    cnt = 0
    for i in range(lo, hi + 1, step):
        r = con.execute(f'SELECT {expr} FROM {t} WHERE id>=? ORDER BY id LIMIT 1', (i,)).fetchone()
        if r:
            tot = [a + b for a, b in zip(tot, r)]
            cnt += 1
    if not cnt:
        return 0.0, {}
    return tot[0] / cnt + len(cols) + 8, {name: v / cnt + 10 for name, v in zip(idx, tot[1:])}


PAGE_USABLE = 4056


def file_bytes_estimate(n, avg_row, idx_keys, page_size=4096):
    """Bytes the rows occupy in a 4 KiB-page SQLite file.  Rows are page-packed, not byte-packed: a 2.7 KB row
    leaves a 1.3 KB hole, so the file cost is ~1.5x the payload.  Index b-trees are ~70% full."""
    if n <= 0:
        return 0
    cell = avg_row + 4
    if cell <= PAGE_USABLE:
        pages = -(-n // max(1, int(PAGE_USABLE // cell)))
    else:  # overflow chain: ~4 KB local + (page-4)-byte overflow pages
        pages = n * (1 + -(-int(cell - 1000) // (page_size - 4)))
    for key in idx_keys.values():
        pages += -(-int(n * (key + 2) / (PAGE_USABLE * 0.7)) // 1)
    return pages * page_size


# ----------------------------------------------------------------------------- plan
def build_plan(src, tables, cutoff, sample=400):
    con = open_ro(src)
    try:
        have = tables_in(con)
        page_size = con.execute('PRAGMA page_size').fetchone()[0]
        page_count = con.execute('PRAGMA page_count').fetchone()[0]
        free_pages = con.execute('PRAGMA freelist_count').fetchone()[0]
        plan = dict(src=str(src), cutoff=cutoff, page_size=page_size, db_bytes=page_size * page_count,
                    freelist_bytes=page_size * free_pages, tables={})
        for t in tables:
            if t not in have:
                plan['tables'][t] = dict(status='absent')
                continue
            ts_col = TABLE_TS[t]
            cid, lo, hi = find_cutoff_id(con, t, ts_col, cutoff)
            if cid is not None and cid >= hi:
                cid = hi - 1 if hi > lo else None   # never empty a table: SQLite would reuse archived ids (INTEGER PRIMARY KEY, no AUTOINCREMENT)
            ent = dict(ts_col=ts_col, min_id=lo, max_id=hi, trigger=trigger_state(con, t))
            if cid is None:
                ent.update(status='nothing_older', cutoff_id=None, rows=0, est_bytes=0)
            else:
                avg, idx_keys = estimate_bytes(con, t, lo, cid, sample)
                nrows = cid - lo + 1   # exact when ids are dense (append-only, never deleted before the first rollover)
                ent.update(status='ok', cutoff_id=cid, rows=nrows, rows_total=hi - lo + 1, avg_row_bytes=round(avg, 1),
                           est_bytes=int(nrows * avg), est_file_bytes=file_bytes_estimate(nrows, avg, idx_keys, page_size),
                           oldest_ts=con.execute(f'SELECT {ts_col} FROM {t} WHERE id=?', (lo,)).fetchone()[0],
                           boundary_ts=con.execute(f'SELECT {ts_col} FROM {t} WHERE id=?', (cid,)).fetchone()[0],
                           nonmonotone_samples=sample_monotone(con, t, ts_col, cutoff, cid, hi))
            plan['tables'][t] = ent
        plan['est_payload_bytes'] = sum(e.get('est_bytes', 0) for e in plan['tables'].values())
        plan['est_archive_file_bytes'] = sum(e.get('est_file_bytes', 0) for e in plan['tables'].values())
        return plan
    finally:
        con.close()


def vacuum_plan(src):
    con = open_ro(src)
    try:
        ps = con.execute('PRAGMA page_size').fetchone()[0]
        pc = con.execute('PRAGMA page_count').fetchone()[0]
        fl = con.execute('PRAGMA freelist_count').fetchone()[0]
        av = con.execute('PRAGMA auto_vacuum').fetchone()[0]
    finally:
        con.close()
    live = (pc - fl) * ps
    wal = Path(str(src) + '-wal')
    return dict(
        db_bytes=pc * ps, freelist_bytes=fl * ps, auto_vacuum={0: 'NONE', 1: 'FULL', 2: 'INCREMENTAL'}.get(av, av),
        wal_bytes=wal.stat().st_size if wal.exists() else 0, free_disk_bytes=free_bytes(src),
        incremental_vacuum_reclaims_bytes=(fl * ps if av == 2 else 0),
        incremental_vacuum_note=('works: file shrinks by the freelist (only freelist pages at any position are released)' if av == 2 else
                                 'NO-OP while auto_vacuum=NONE: switching to INCREMENTAL needs one full VACUUM first'),
        full_vacuum_needs_free_bytes=live + (wal.stat().st_size if wal.exists() else 0),
        full_vacuum_would_reclaim_bytes=fl * ps,
        note='VACUUM rewrites the live content into a temp copy (needs ~live bytes free) and blocks all writers; '
             'this script never runs it.  Rolled-over rows land on the freelist, so the file stays the same size but '
             'stops growing until the freelist is consumed (DESIGN.md).')


# ----------------------------------------------------------------------------- rollover
def log(msg):
    print(f'[{dt.datetime.now(dt.timezone.utc).strftime("%H:%M:%S")}Z] {msg}', flush=True)


def preflight(args, plan):
    """Raises RolloverError(EXIT_TRIGGER) when deletes would be blocked."""
    if not args.apply:
        return
    bad = {t: e['trigger'] for t, e in plan['tables'].items() if e.get('status') == 'ok' and e['trigger'] in ('strict', 'other')}
    if bad:
        raise RolloverError('refusing --apply: the append-only DELETE trigger blocks deleting archived rows for '
                            f'{bad}. {gate_instructions()}', EXIT_TRIGGER)


def delete_chunk(src, t, ids, trigger, sha, sleep_s):
    """Delete ids (consecutive rows of one verified batch) in ONE transaction; gate open only inside it."""
    lo, hi = ids[0], ids[-1]
    src.execute('BEGIN IMMEDIATE')
    try:
        if trigger == 'gated':
            src.execute('INSERT INTO rollover_gate(tbl,lo_id,hi_id,batch_sha,opened_at) VALUES(?,?,?,?,?)',
                        (t, lo, hi, sha, dt.datetime.now(dt.timezone.utc).isoformat()))
        cur = src.execute(f'DELETE FROM {t} WHERE id BETWEEN ? AND ?', (lo, hi))
        if cur.rowcount != len(ids):
            raise RolloverError(f'{t}: delete of {lo}..{hi} removed {cur.rowcount} rows, expected {len(ids)}; rolled back', EXIT_VERIFY)
        if trigger == 'gated':
            src.execute('DELETE FROM rollover_gate WHERE tbl=?', (t,))
        src.execute('COMMIT')
    except Exception:
        if src.in_transaction:
            src.execute('ROLLBACK')
        raise
    if sleep_s:
        time.sleep(sleep_s)


def wal_backlog_bytes(con, page_size):
    """Un-checkpointed WAL bytes (frames in the log minus frames already backfilled) after a PASSIVE checkpoint attempt."""
    busy, log, ckpt = con.execute('PRAGMA wal_checkpoint(PASSIVE)').fetchone()
    return max(0, log - ckpt) * (page_size + 24) if log > 0 else 0


def drain_wal(con, page_size, max_backlog, tries=30, sleep_s=2.0):
    """Keep the WAL small: deleting a row dirties ~3 pages (data + indexes), ~12 KB of WAL per 2.7 KB ladder row.
    Checkpoint passively (never blocks the recorder) and wait while a long reader pins the log."""
    for _ in range(tries):
        if wal_backlog_bytes(con, page_size) <= max_backlog:
            return
        time.sleep(sleep_s)
    raise RolloverError(f'WAL backlog stays above {max_backlog:,} B (a long-running reader is pinning it?); stopping cleanly between '
                        'chunks. Nothing is half-done: re-run later.', EXIT_DISK)


def write_manifest(path, man):
    tmp = Path(str(path) + '.tmp')
    tmp.write_text(json.dumps(man, indent=2, sort_keys=True))
    os.replace(tmp, path)


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def run(args, out=print):
    src_path, tables = Path(args.src), args.tables
    cutoff = parse_cutoff(args.cutoff) if args.cutoff else None
    if args.vacuum_plan:
        return EXIT_OK, vacuum_plan(src_path)
    if args.restore:
        if not args.archive:
            raise RolloverError('--restore needs --archive', EXIT_ERR)
        return restore(args, out)
    if args.install_gate:
        if not args.apply:
            raise RolloverError('--install-gate writes to --src and needs --apply (dry-run default).', EXIT_ERR)
        return EXIT_OK, install_gate(src_path, [t for t in tables if t in tables_in(open_ro(src_path))])
    if cutoff is None:
        raise RolloverError('--cutoff is required (ISO time or e.g. 14d)', EXIT_ERR)
    plan = build_plan(src_path, tables, cutoff, args.sample)
    plan['mode'] = 'apply' if args.apply else ('copy-only' if args.copy_only else 'dry-run')
    plan['free_disk_bytes'] = free_bytes(args.archive or src_path)
    if plan['mode'] == 'dry-run':
        preflight_note = None
        strict = {t: e['trigger'] for t, e in plan['tables'].items() if e.get('status') == 'ok' and e['trigger'] in ('strict', 'other')}
        if strict:
            preflight_note = f'--apply would be refused today: {strict}. {gate_instructions()}'
        plan['apply_blocked_by'] = preflight_note
        return EXIT_OK, plan
    if not args.archive:
        raise RolloverError('--archive is required for --copy-only/--apply', EXIT_ERR)
    preflight(args, plan)
    arch_path = Path(args.archive)
    if arch_path.resolve() == src_path.resolve():
        raise RolloverError('--archive must not be --src', EXIT_ERR)
    man_path = Path(str(arch_path)[:-3] + '.manifest.json') if str(arch_path).endswith('.db') else Path(str(arch_path) + '.manifest.json')
    if args.max_bytes is None and plan['est_archive_file_bytes'] > plan['free_disk_bytes'] - args.min_free_bytes:
        raise RolloverError(f"archive would need ~{plan['est_archive_file_bytes']:,} B but only {plan['free_disk_bytes']:,} B are free "
                            f"(floor {args.min_free_bytes:,}). Re-run with --max-bytes to move one segment at a time "
                            f'(Backup Bot ships each sealed segment to Drive).', EXIT_DISK)
    arch_path.parent.mkdir(parents=True, exist_ok=True)
    work = [t for t in tables if plan['tables'].get(t, {}).get('status') == 'ok']
    src_ro = open_ro(src_path)
    arch = open_rw(arch_path)
    arch.execute('PRAGMA synchronous=FULL')
    src_rw = open_rw(src_path) if args.apply else None
    if src_rw is not None:
        src_rw.execute('PRAGMA journal_size_limit=%d' % (256 << 20))   # this connection only: trim WAL high-water after checkpoints
    man = json.loads(man_path.read_text()) if man_path.exists() else dict(
        version=VERSION, src=str(src_path), created_at=dt.datetime.now(dt.timezone.utc).isoformat(), tables={}, sealed=False)
    if man.get('sealed'):
        raise RolloverError(f'{man_path} is sealed; use a new --archive for the next segment', EXIT_ERR)
    man.update(cutoff=cutoff, mode=plan['mode'], drive=man.get('drive'))
    moved = 0
    run_batches = 0
    stats = {}
    try:
        create_archive_schema(src_ro, arch, work)
        for t in work:
            ent = plan['tables'][t]
            cols = columns(src_ro, t)
            collist = ','.join(cols)
            ph = ','.join('?' for _ in cols)
            ts_i = cols.index(TABLE_TS[t])
            last = ent['min_id'] - 1
            trig = ent['trigger']
            st = stats.setdefault(t, dict(rows=0, bytes=0, batches=0, deleted=0, lo_id=None, hi_id=None, max_ts=''))
            if man['tables'].get(t):  # continuing a segment: restore running totals
                m = man['tables'][t]
                st.update(rows=m['rows'], bytes=m['bytes'], batches=m['batches'], deleted=m.get('deleted', 0),
                          lo_id=m['lo_id'], hi_id=m['hi_id'], max_ts=m['max_ts'])
            while True:
                if free_bytes(arch_path) < args.min_free_bytes:
                    raise RolloverError(f'free disk {free_bytes(arch_path):,} B below floor {args.min_free_bytes:,} B; stopping cleanly '
                                        'between batches (re-run later)', EXIT_DISK)
                if args.max_bytes is not None and arch_path.exists() and arch_path.stat().st_size >= args.max_bytes:
                    break
                if args.max_batches is not None and run_batches >= args.max_batches:
                    break
                cur = src_ro.execute(f'SELECT {collist} FROM {t} WHERE id>? AND id<=? ORDER BY id LIMIT ?',
                                     (last, ent['cutoff_id'], args.batch))
                rows, size = [], 0
                for r in cur:
                    rows.append(r)
                    size += row_bytes(r)
                    if size >= args.batch_bytes:
                        break
                cur.close()
                # the moved set is the maximal id-prefix whose rows ALL have ts < cutoff: stop at the first row that does not
                cut_at = next((j for j, r in enumerate(rows) if r[ts_i] is None or r[ts_i] >= cutoff), None)
                table_done = cut_at is not None
                if table_done:
                    rows = rows[:cut_at]
                if not rows:
                    break
                size = sum(row_bytes(r) for r in rows)
                lo, hi = rows[0][0], rows[-1][0]
                n_src, sha_src = rows_digest(rows)
                # 1. copy (idempotent), commit durably
                arch.execute('BEGIN')
                arch.executemany(f'INSERT OR IGNORE INTO {t}({collist}) VALUES({ph})', rows)
                arch.execute('INSERT OR REPLACE INTO rollover_batch VALUES(?,?,?,?,?,?)',
                             (t, lo, hi, n_src, sha_src, dt.datetime.now(dt.timezone.utc).isoformat()))
                arch.execute('COMMIT')
                # 2. verify: re-read the archive, compare count + checksum with what the source returned
                n_arc, sha_arc = rows_digest(arch.execute(f'SELECT {collist} FROM {t} WHERE id BETWEEN ? AND ? ORDER BY id', (lo, hi)))
                if (n_arc, sha_arc) != (n_src, sha_src):
                    raise RolloverError(f'{t} ids {lo}..{hi}: archive verify FAILED (src {n_src} rows {sha_src[:12]} vs archive '
                                        f'{n_arc} rows {sha_arc[:12]}); nothing was deleted from the source', EXIT_VERIFY)
                st['rows'] += n_src
                st['bytes'] += size
                st['batches'] += 1
                st['lo_id'] = lo if st['lo_id'] is None else st['lo_id']
                st['hi_id'] = hi
                st['max_ts'] = max(st['max_ts'], max((r[ts_i] or '') for r in rows))
                moved += size
                run_batches += 1
                last = hi
                man['tables'][t] = dict(lo_id=st['lo_id'], hi_id=st['hi_id'], rows=st['rows'], bytes=st['bytes'], batches=st['batches'],
                                        deleted=st['deleted'], max_ts=st['max_ts'], cutoff_id=ent['cutoff_id'])
                write_manifest(man_path, man)       # publish BEFORE deleting, so readers always know where the rows went
                # 3. delete from the source only with --apply, in small gated transactions
                if args.apply:
                    ids = [r[0] for r in rows]
                    for k, i in enumerate(range(0, len(ids), args.delete_chunk), 1):
                        delete_chunk(src_rw, t, ids[i:i + args.delete_chunk], trig, sha_src, args.pause_ms / 1000)
                        if k % args.checkpoint_chunks == 0:
                            drain_wal(src_rw, plan['page_size'], args.max_wal_bytes, sleep_s=args.wal_wait_s)
                            if free_bytes(src_path) < args.min_free_bytes:
                                raise RolloverError(f'free disk below floor {args.min_free_bytes:,} B mid-batch; stopped between delete chunks', EXIT_DISK)
                    st['deleted'] += len(ids)
                    drain_wal(src_rw, plan['page_size'], args.max_wal_bytes, sleep_s=args.wal_wait_s)
                    man['tables'][t]['deleted'] = st['deleted']
                    write_manifest(man_path, man)
                out(f"{t}: batch {lo}..{hi} n={n_src} verified" + (' + deleted' if args.apply else ' (copy only)') + f"  segment so far {moved:,} B")
                if table_done:
                    break
        if args.seal:
            for t in list(man['tables']):    # exact, batching-independent figures for the manifest Backup Bot / restore verify against
                cols_t = columns(arch, t)
                n_t, sha_t = rows_digest(arch.execute(f'SELECT {",".join(cols_t)} FROM {t} ORDER BY id'))
                lo_t, hi_t = arch.execute(f'SELECT min(id), max(id) FROM {t}').fetchone()
                man['tables'][t].update(rows=n_t, content_sha256=sha_t, lo_id=lo_t, hi_id=hi_t)
            man['sealed'] = True
        arch.execute('PRAGMA optimize')
        if man['sealed']:
            arch.close()
            arch = None
            c2 = open_rw(arch_path)
            c2.execute('PRAGMA journal_mode=DELETE')
            c2.close()
            man['file_sha256'] = file_sha256(arch_path)
            man['file_bytes'] = arch_path.stat().st_size
        man['updated_at'] = dt.datetime.now(dt.timezone.utc).isoformat()
        write_manifest(man_path, man)
    finally:
        for c in (src_ro, arch, src_rw):
            if c is not None:
                try:
                    c.close()
                except Exception:
                    pass
    summary = dict(plan=plan, moved_payload_bytes=moved, manifest=str(man_path),
                   tables=stats)
    return EXIT_OK, summary


def restore(args, out=print):
    """Rollback: copy every archived row back into --src (INSERT OR IGNORE, ids preserved), verify checksums.
    Dry-run by default; --apply writes --src (inserts only: the append-only triggers do not block inserts)."""
    arch_path = Path(args.archive)
    man_path = Path(str(arch_path)[:-3] + '.manifest.json') if str(arch_path).endswith('.db') else Path(str(arch_path) + '.manifest.json')
    arch = open_ro(arch_path)
    src = open_rw(args.src) if args.apply else open_ro(args.src)
    res = {}
    try:
        for t in sorted(tables_in(arch) & set(TABLE_TS)):
            if t not in tables_in(src):
                raise RolloverError(f'{t} missing from --src', EXIT_ERR)
            cols = columns(arch, t)
            if cols != columns(src, t):
                raise RolloverError(f'{t}: archive/source column mismatch', EXIT_ERR)
            collist, ph = ','.join(cols), ','.join('?' for _ in cols)
            n_arch = arch.execute(f'SELECT count(*) FROM {t}').fetchone()[0]
            n_back = 0
            last = -1
            while n_arch:
                rows = arch.execute(f'SELECT {collist} FROM {t} WHERE id>? ORDER BY id LIMIT ?', (last, args.batch)).fetchall()
                if not rows:
                    break
                size = sum(row_bytes(r) for r in rows)
                lo, hi = rows[0][0], rows[-1][0]
                if args.apply:
                    src.execute('BEGIN IMMEDIATE')
                    src.executemany(f'INSERT OR IGNORE INTO {t}({collist}) VALUES({ph})', rows)
                    src.execute('COMMIT')
                    got = rows_digest(src.execute(f'SELECT {collist} FROM {t} WHERE id BETWEEN ? AND ? ORDER BY id', (lo, hi)))
                    if got != rows_digest(rows):
                        raise RolloverError(f'{t} {lo}..{hi}: restore verify FAILED', EXIT_VERIFY)
                n_back += len(rows)
                last = hi
                time.sleep(args.pause_ms / 1000 if args.apply else 0)
            res[t] = dict(archive_rows=n_arch, restored=n_back if args.apply else 0)
    finally:
        arch.close()
        src.close()
    if args.apply and man_path.exists():
        os.replace(man_path, str(man_path) + '.restored')
    return EXIT_OK, dict(restore=res, applied=bool(args.apply))


def parser():
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--src', required=True, help='snapshots.db (opened mode=ro unless --apply)')
    p.add_argument('--archive', help='archive segment DB to create/extend (needed for --copy-only/--apply)')
    p.add_argument('--cutoff', help="rows older than this move: ISO time or '14d'/'36h' relative to now (UTC)")
    p.add_argument('--tables', default=','.join(DEFAULT_TABLES), help="comma list or 'all' (default: %(default)s)")
    p.add_argument('--dry-run', action='store_true', help='plan only (the default)')
    p.add_argument('--copy-only', action='store_true', help='copy + verify into the archive; never write --src')
    p.add_argument('--apply', action='store_true', help='copy, verify, then delete from --src (needs the gate)')
    p.add_argument('--batch', type=int, default=5000, help='max rows per batch (default %(default)s)')
    p.add_argument('--batch-bytes', type=int, default=48 << 20, help='max payload bytes per batch (default 48 MiB)')
    p.add_argument('--delete-chunk', type=int, default=500, help='rows per delete transaction (default %(default)s)')
    p.add_argument('--pause-ms', type=int, default=250, help='sleep between delete transactions so the recorder can write')
    p.add_argument('--max-bytes', type=int, help='stop starting new batches once the archive FILE is >= this many bytes (one segment; overshoots by <= one batch)')
    p.add_argument('--max-batches', type=int, help='stop after N batches (testing / slow start)')
    p.add_argument('--checkpoint-chunks', type=int, default=10, help='PASSIVE checkpoint every N delete chunks (default %(default)s)')
    p.add_argument('--max-wal-bytes', type=int, default=256 << 20, help='un-checkpointed WAL backlog tolerated between chunks (default 256 MiB)')
    p.add_argument('--wal-wait-s', type=float, default=2.0, help='sleep between checkpoint retries when a reader pins the WAL')
    p.add_argument('--min-free-bytes', type=int, default=2 << 30, help='stop between batches if free disk drops below this')
    p.add_argument('--sample', type=int, default=400, help='row-size samples per table for the estimate')
    p.add_argument('--seal', action='store_true', help='mark the segment sealed (journal_mode=DELETE, file sha256) for upload')
    p.add_argument('--install-gate', action='store_true', help='one-time: swap strict DELETE triggers for gate-aware ones (needs --apply)')
    p.add_argument('--restore', action='store_true', help='rollback: insert every row of --archive back into --src (dry-run unless --apply)')
    p.add_argument('--vacuum-plan', action='store_true', help='report reclaim numbers; never vacuums')
    p.add_argument('--json', action='store_true')
    return p


def main(argv=None):
    a = parser().parse_args(argv)
    if a.apply and a.dry_run:
        print('--apply and --dry-run are mutually exclusive', file=sys.stderr)
        return EXIT_ERR
    if a.apply and a.copy_only:
        print('--apply already copies; drop --copy-only', file=sys.stderr)
        return EXIT_ERR
    a.tables = list(TABLE_TS) if a.tables == 'all' else [t.strip() for t in a.tables.split(',') if t.strip()]
    unknown = [t for t in a.tables if t not in TABLE_TS]
    if unknown:
        print(f'unknown table(s): {unknown}', file=sys.stderr)
        return EXIT_ERR
    try:
        code, res = run(a, out=log)
    except RolloverError as e:
        print(f'ERROR: {e}', file=sys.stderr)
        return e.code
    except sqlite3.Error as e:
        print(f'SQLITE ERROR: {e}', file=sys.stderr)
        return EXIT_ERR
    print(json.dumps(res, indent=2, default=str) if a.json or isinstance(res, dict) else res)
    return code


if __name__ == '__main__':
    sys.exit(main())
