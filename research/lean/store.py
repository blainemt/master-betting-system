"""Disk-backed game labels for engine/backtest callers (no full label dictionary)."""
from contextlib import closing
from pathlib import Path
import json
import sqlite3

from .frames import new_artifact
from .sqlite import read_connection


class GameRecords:
    """Immutable JSON record index, preserving per-game row/insertion order.

    build() accepts an iterator; for_game() retains one game's labels. Stats,
    identifiers and float64 values roundtrip through Python JSON unchanged.
    Source/version hashes belong in metadata so callers can reject stale inputs.
    """
    def __init__(self, path):
        self.path = Path(path)

    @classmethod
    def build(cls, records, target, *, metadata=None):
        with new_artifact(target) as partial:
            with closing(sqlite3.connect(partial)) as conn:
                conn.execute('PRAGMA cache_size=-2048')
                conn.execute('PRAGMA temp_store=FILE')
                conn.execute('CREATE TABLE records(seq INTEGER PRIMARY KEY,sport TEXT,gid TEXT,body TEXT)')
                conn.execute('CREATE TABLE metadata(body TEXT)')
                conn.execute('INSERT INTO metadata VALUES(?)',(json.dumps(metadata or {}),))
                for n, row in enumerate(records, 1):
                    conn.execute('INSERT INTO records VALUES(?,?,?,?)',
                                 (n,str(row['sport']),str(row['gid']),json.dumps(row)))
                    if n % 4096 == 0:
                        conn.commit()
                conn.execute('CREATE INDEX by_game ON records(sport,gid,seq)')
                conn.commit()
        return cls(target)

    def for_game(self, sport, gid):
        with closing(read_connection(self.path)) as conn:
            return [json.loads(r[0]) for r in conn.execute(
                'SELECT body FROM records WHERE sport=? AND gid=? ORDER BY seq', (sport,str(gid)))]

    @property
    def metadata(self):
        with closing(read_connection(self.path)) as conn:
            return json.loads(conn.execute('SELECT body FROM metadata').fetchone()[0])
