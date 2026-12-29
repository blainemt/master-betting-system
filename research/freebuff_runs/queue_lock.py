#!/usr/bin/env python3
"""Atomic, serialized access to research/freebuff_runs/queue/queue.json (zero dependencies).

Why: several writers touch queue.json (opencode_daemon.py, opencode_cron.py, github_code_scout.py,
Ideas / Freebuff bots and ad-hoc agent scripts). Some of them lock queue/.claim.lock, some lock nothing,
and read-modify-write without a shared lock loses updates.

Protocol
- Writers take an exclusive fcntl.flock on queue/.queue.lock AND on the legacy queue/.claim.lock, always in
  the order .claim.lock -> .queue.lock. So this helper is mutually exclusive with both new users of
  .queue.lock and legacy code that only locks .claim.lock.
- Re-entrancy: flock is per open-file-description, so a process that already holds .claim.lock (e.g.
  opencode_daemon's ClaimLock) would deadlock against itself. Before locking .claim.lock we check
  /proc/locks: if this PID already holds a FLOCK WRITE on .claim.lock, we skip it (the outer holder keeps
  it). Nested calls inside this module are counted per thread.
- Writes are atomic: unique tmp file in the same directory -> flush + fsync -> os.replace. Canonical format
  is json.dumps(q, indent=2) with ensure_ascii=True and no trailing newline (the current on-disk format).
- save() refuses to overwrite queue.json if the file changed on disk since this lock context loaded it
  (optimistic check against writers that ignore every lock), raising StaleQueueError.

Library usage
    import queue_lock
    with queue_lock.locked() as q:          # q is the parsed queue dict
        q["items"].append({...})
        queue_lock.save(q)                   # only writes if you call save
    q = queue_lock.read()                    # consistent snapshot under a shared lock
    queue_lock.update(lambda q: ...)         # read-modify-write; saves unless the callback returns False

CLI
    python3 queue_lock.py show [--id FBQ-001]
    python3 queue_lock.py set-status FBQ-001 done_opencode [key=value ...]
    python3 queue_lock.py check              # validate JSON + canonical formatting (read-only)
"""
import contextlib
import fcntl
import json
import os
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
QUEUE_DIR = os.path.join(HERE, "queue")
QJSON = os.path.join(QUEUE_DIR, "queue.json")
QUEUE_LOCK = os.path.join(QUEUE_DIR, ".queue.lock")
CLAIM_LOCK = os.path.join(QUEUE_DIR, ".claim.lock")
LOCK_TIMEOUT = float(os.environ.get("QUEUE_LOCK_TIMEOUT", "120"))

_tl = threading.local()


class StaleQueueError(RuntimeError):
    pass


class QueueLockTimeout(TimeoutError):
    pass


def dumps(q):
    """Canonical serialization used by every writer."""
    return json.dumps(q, indent=2)


def _pid_holds_flock(path):
    """True if this process already holds a BSD flock on path (via /proc/locks)."""
    try:
        st = os.stat(path)
    except OSError:
        return False
    want = "%02x:%02x:%d" % (os.major(st.st_dev), os.minor(st.st_dev), st.st_ino)
    me = str(os.getpid())
    try:
        with open("/proc/locks") as f:
            for line in f:
                parts = line.split()
                # held:  "12: FLOCK ADVISORY WRITE <pid> maj:min:ino 0 EOF"
                # waiter: "12: -> FLOCK ADVISORY WRITE <pid> ..."
                if len(parts) >= 6 and parts[1] == "FLOCK" and parts[4] == me and parts[5] == want:
                    return True
    except OSError:
        return False
    return False


def _flock_ex(path, deadline):
    f = open(path, "a+")
    while True:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return f
        except BlockingIOError:
            if time.monotonic() > deadline:
                f.close()
                raise QueueLockTimeout("timed out waiting for %s" % path)
            time.sleep(0.05)


def _sig(path):
    try:
        st = os.stat(path)
        return (st.st_ino, st.st_mtime_ns, st.st_size)
    except OSError:
        return None


class _Ctx:
    def __init__(self):
        self.loaded_sig = None
        self.queue = None


@contextlib.contextmanager
def locked(shared=False, timeout=None):
    """Hold the queue locks. Yields the parsed queue.json (dict) — or None if unreadable."""
    depth = getattr(_tl, "depth", 0)
    if depth:  # nested in this thread: reuse
        _tl.depth = depth + 1
        try:
            yield _tl.ctx.queue
        finally:
            _tl.depth -= 1
        return
    deadline = time.monotonic() + (LOCK_TIMEOUT if timeout is None else timeout)
    claim_f = queue_f = None
    try:
        if not _pid_holds_flock(CLAIM_LOCK):
            claim_f = _flock_ex(CLAIM_LOCK, deadline)
        queue_f = open(QUEUE_LOCK, "a+")
        while True:
            try:
                fcntl.flock(queue_f, (fcntl.LOCK_SH if shared else fcntl.LOCK_EX) | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() > deadline:
                    raise QueueLockTimeout("timed out waiting for %s" % QUEUE_LOCK)
                time.sleep(0.05)
        ctx = _Ctx()
        ctx.loaded_sig = _sig(QJSON)
        try:
            with open(QJSON) as f:
                ctx.queue = json.load(f)
        except Exception:
            ctx.queue = None
        _tl.ctx, _tl.depth = ctx, 1
        try:
            yield ctx.queue
        finally:
            _tl.depth = 0
            _tl.ctx = None
    finally:
        if queue_f is not None:
            try:
                fcntl.flock(queue_f, fcntl.LOCK_UN)
            finally:
                queue_f.close()
        if claim_f is not None:
            try:
                fcntl.flock(claim_f, fcntl.LOCK_UN)
            finally:
                claim_f.close()


def read():
    with locked(shared=True) as q:
        return q


def save(q, stamp=True, force=False):
    """Atomically write q to queue.json in canonical format. Must be called inside locked()."""
    ctx = getattr(_tl, "ctx", None)
    if not getattr(_tl, "depth", 0) or ctx is None:
        with locked():
            return save(q, stamp=stamp, force=force)
    if not isinstance(q, dict) or not isinstance(q.get("items"), list):
        raise ValueError("refusing to write queue.json: expected dict with an 'items' list")
    if not force and ctx.loaded_sig is not None and _sig(QJSON) != ctx.loaded_sig:
        raise StaleQueueError("queue.json changed on disk since it was loaded under the lock "
                              "(a writer bypassed queue_lock); not overwriting")
    if stamp:
        q["updated_pt"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    data = dumps(q)
    fd, tmp = tempfile.mkstemp(prefix=".queue.json.", suffix=".tmp", dir=QUEUE_DIR)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.chmod(tmp, os.stat(QJSON).st_mode & 0o777)
        except OSError:
            pass
        os.replace(tmp, QJSON)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise
    ctx.loaded_sig = _sig(QJSON)
    ctx.queue = q
    return q


def update(fn, stamp=True):
    """Locked read-modify-write. fn(q) mutates q; return False to skip saving. Returns fn's result."""
    with locked() as q:
        if q is None:
            raise RuntimeError("queue.json unreadable; refusing to update")
        res = fn(q)
        if res is not False:
            save(q, stamp=stamp)
        return res


def update_item(item_id, stamp=True, **fields):
    """Set fields on the item with this id. Returns True if the item was found."""
    def _fn(q):
        hit = False
        for it in q.get("items", []):
            if it.get("id") == item_id:
                it.update(fields)
                hit = True
        return hit if hit else False
    return bool(update(_fn, stamp=stamp))


def _main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd = argv[0]
    if cmd == "show":
        q = read()
        if len(argv) >= 3 and argv[1] == "--id":
            q = [it for it in (q or {}).get("items", []) if it.get("id") == argv[2]]
        print(dumps(q))
        return 0
    if cmd == "check":
        raw = open(QJSON).read()
        q = json.loads(raw)
        ids = [it.get("id") for it in q.get("items", [])]
        dup = sorted({i for i in ids if ids.count(i) > 1})
        print(json.dumps({"items": len(ids), "canonical": raw == dumps(q), "duplicate_ids": dup}))
        return 1 if dup else 0
    if cmd == "set-status" and len(argv) >= 3:
        fields = {"status": argv[2]}
        for kv in argv[3:]:
            k, _, v = kv.partition("=")
            fields[k] = v
        ok = update_item(argv[1], **fields)
        print("updated" if ok else "id not found", argv[1])
        return 0 if ok else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
