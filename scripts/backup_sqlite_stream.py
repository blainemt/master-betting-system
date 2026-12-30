#!/usr/bin/env python3
"""Write a consistent SQLite snapshot to stdout without an uncompressed disk copy.

Opens the source read-only and holds one read transaction. Includes committed WAL pages.
Usage: backup_sqlite_stream.py SRC > snapshot.db
"""
import os
import sys
import sqlite3
from pathlib import Path

def main():
    if len(sys.argv) != 2:
        sys.exit("usage: backup_sqlite_stream.py SRC")
    src = Path(os.path.abspath(sys.argv[1]))
    con = sqlite3.connect(src.as_uri() + "?mode=ro", uri=True, timeout=300)
    out = sys.stdout.buffer
    try:
        con.execute("PRAGMA query_only=ON")
        con.execute("BEGIN")
        page_size = int(con.execute("PRAGMA page_size").fetchone()[0])
        page_count = int(con.execute("PRAGMA page_count").fetchone()[0])
        seen = 0
        cur = con.execute("SELECT pgno, data FROM sqlite_dbpage")
        while True:
            rows = cur.fetchmany(256)
            if not rows:
                break
            buf = bytearray()
            for pgno, data in rows:
                seen += 1
                if pgno != seen or data is None or len(data) != page_size:
                    raise RuntimeError(f"bad SQLite page {pgno}, expected {seen}")
                buf.extend(data)
            out.write(buf)
        if seen != page_count:
            raise RuntimeError(f"streamed {seen} pages, expected {page_count}")
        out.flush()
        con.execute("COMMIT")
        print(f"{src}: streamed {seen * page_size} bytes", file=sys.stderr)
    finally:
        con.close()

if __name__ == "__main__":
    main()
