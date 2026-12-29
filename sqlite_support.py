"""Bounded SQLite waits and explicitly read-only research connections."""
import sqlite3
import time
from pathlib import Path

BUSY_MS = 5000


def retry_busy(fn, attempts=4, sleep=time.sleep):
    """Retry only lock errors; callers must supply an atomic/idempotent operation.

    BUSY_SNAPSHOT needs a new transaction, so never retry it inside execute().
    """
    for attempt in range(attempts):
        try:
            return fn()
        except sqlite3.OperationalError as exc:
            code = getattr(exc, 'sqlite_errorcode', None)
            if (code == getattr(sqlite3, 'SQLITE_BUSY_SNAPSHOT', 517)
                    or not any(s in str(exc).lower() for s in ('locked', 'busy'))
                    or attempt == attempts - 1):
                raise
            sleep(.25 * 2 ** attempt)


class Connection(sqlite3.Connection):
    def execute(self, *args, **kwargs):
        return retry_busy(lambda: super(Connection, self).execute(*args, **kwargs))

    def executemany(self, *args, **kwargs):
        # A generator may already be consumed and some rows written: do not replay.
        return super().executemany(*args, **kwargs)

    def commit(self):
        return retry_busy(super().commit)


class ClosingConnection(Connection):
    """Unlike sqlite3's context manager, also release the connection/read handles."""
    def __exit__(self, kind, value, tb):
        try:
            if kind is None:
                try:
                    self.commit()
                except Exception:
                    self.rollback()
                    raise
            else:
                self.rollback()
        finally:
            self.close()


def writable(filename, *, factory=Connection, isolation_level='DEFERRED'):
    c = sqlite3.connect(str(filename), timeout=BUSY_MS / 1000,
                        factory=factory, isolation_level=isolation_level)
    try:
        c.row_factory = sqlite3.Row
        c.execute(f'PRAGMA busy_timeout={BUSY_MS}')
        # WAL persists. Avoid repeatedly asking SQLite to change journal modes.
        if c.execute('PRAGMA journal_mode').fetchone()[0].lower() != 'wal':
            c.execute('PRAGMA journal_mode=WAL')
        c.execute('PRAGMA synchronous=FULL')
        c.execute('PRAGMA wal_autocheckpoint=1000')
        return c
    except Exception:
        c.close()
        raise


def readonly(filename):
    """Use for live DBs; autocommit prevents accidental long read transactions.

    Fetch the needed rows and close before CPU/network work. Long single SELECTs
    can still pin WAL pages; use a private backup for a full research scan.
    """
    c = sqlite3.connect(Path(filename).resolve().as_uri() + '?mode=ro', uri=True,
                        timeout=BUSY_MS / 1000, factory=ClosingConnection,
                        isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute(f'PRAGMA busy_timeout={BUSY_MS}')
    c.execute('PRAGMA query_only=ON')
    return c
