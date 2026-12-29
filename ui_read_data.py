"""Bounded, closed read handles and stat-invalidated saved JSON for GET views."""
from contextlib import contextmanager
from functools import lru_cache
import json
from pathlib import Path
import sqlite3
import time


@contextmanager
def read_db(path, *, budget=.15):
    # sqlite's connection context manager commits/rolls back; it does NOT close.
    # Bound both lock waits and VM work, and release handles on every exit.
    conn = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro',
                           uri=True, timeout=.025)
    deadline = time.monotonic() + budget
    conn.set_progress_handler(lambda: time.monotonic() >= deadline, 1000)
    try:
        yield conn
    finally:
        conn.close()


@lru_cache(maxsize=64)
def _json_version(path, modified, changed, inode, size):
    return json.loads(Path(path).read_text())


def saved_json(path):
    """Reuse parsed readiness JSON until the producer replaces/updates the file.

    Callers treat the returned value as read-only. Failed/partial writes are never
    cached; callers retain their existing unavailable-data handling.
    """
    path = Path(path).resolve()
    stat = path.stat()
    return _json_version(str(path), stat.st_mtime_ns, stat.st_ctime_ns, stat.st_ino, stat.st_size)
