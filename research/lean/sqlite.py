"""Read-only, bounded SQLite scans. Never migrate or write the input database."""
from contextlib import closing
from pathlib import Path
import sqlite3


def read_connection(path, cache_kib=2048):
    conn = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True,
                           isolation_level=None, timeout=5)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA query_only=ON')
        conn.execute(f'PRAGMA cache_size=-{int(cache_kib)}')
        conn.execute('PRAGMA temp_store=FILE')
        return conn
    except BaseException:
        conn.close()
        raise


def sqlite_batches(path, sql, params=(), *, batch_size=2048):
    """Yield at most batch_size rows. Close the generator if stopping early.

    SQL/identifiers must be trusted code; bind values in params. Push columns,
    dates and event IDs into the SELECT. A single long scan can pin the WAL:
    use a private snapshot for large research scans against a busy database.
    """
    if batch_size < 1:
        raise ValueError('batch_size must be positive')
    with closing(read_connection(path)) as conn:
        with closing(conn.execute(sql, params)) as cursor:
            while rows := cursor.fetchmany(batch_size):
                yield rows


def identifier(name):
    return '"' + str(name).replace('"', '""') + '"'


class SQLiteRows:
    """Repeatable iterable with a frozen ID ceiling for append-only tables.

    Each iteration opens/closes its own read handle. No rows are retained.
    Explicit ORDER BY id preserves the old INTEGER PRIMARY KEY scan order.
    """
    def __init__(self, path, table, *, columns=None, max_id=None,
                 where='1', params=(), batch_size=256):
        self.path, self.table = Path(path), table
        self.columns, self.batch_size = columns, batch_size
        self.where, self.params = where, tuple(params)
        if max_id is None:
            with closing(read_connection(path)) as conn:
                max_id = conn.execute(f'SELECT coalesce(max(id),0) FROM {identifier(table)}').fetchone()[0]
        self.max_id = max_id

    def filtered(self, where, params=()):
        return SQLiteRows(self.path, self.table, columns=self.columns,
                          max_id=self.max_id, where=f'({self.where}) AND ({where})',
                          params=(*self.params, *params), batch_size=self.batch_size)

    def __iter__(self):
        columns = '*' if self.columns is None else ','.join(map(identifier, self.columns))
        query = (f'SELECT {columns} FROM {identifier(self.table)} '
                 f'WHERE id<=? AND ({self.where}) ORDER BY id')
        for batch in sqlite_batches(self.path, query, (self.max_id, *self.params),
                                    batch_size=self.batch_size):
            for row in batch:
                yield dict(row)
