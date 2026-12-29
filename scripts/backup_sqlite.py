#!/usr/bin/env python3
"""Consistent, compacted copy of a live SQLite DB for backups: VACUUM INTO from a read-only
connection (one read transaction, includes committed WAL pages; never writes the source).
Falls back to the online backup API if VACUUM INTO fails for a reason other than a full disk.
Runs PRAGMA quick_check on the copy only (never on the live DB).
usage: backup_sqlite.py SRC DST   (exit 1 if the copy fails quick_check; exit 2 on disk full)"""
import os, sqlite3, sys
src, dst = sys.argv[1], sys.argv[2]
os.makedirs(os.path.dirname(os.path.abspath(dst)) or ".", exist_ok=True)
if os.path.exists(dst): os.remove(dst)

def _disk_full(err):
    msg = str(err).lower()
    return "disk is full" in msg or "database or disk is full" in msg

def _rm(path):
    if os.path.exists(path):
        try: os.remove(path)
        except OSError: pass

s = sqlite3.connect(f"file:{os.path.abspath(src)}?mode=ro", uri=True, timeout=300)
s.execute("PRAGMA busy_timeout=300000")
how = None
try:
    try:
        s.execute("VACUUM INTO ?", (dst,)); how = "vacuum"
    except sqlite3.Error as e:
        _rm(dst)
        if _disk_full(e):
            s.close()
            print(f"{src} -> FAIL disk full during vacuum: {e}", file=sys.stderr)
            sys.exit(2)
        d = sqlite3.connect(dst)
        try:
            s.backup(d, pages=20000)
        except sqlite3.Error as e2:
            d.close(); _rm(dst); s.close()
            if _disk_full(e2):
                print(f"{src} -> FAIL disk full during backup-api: {e2}", file=sys.stderr)
                sys.exit(2)
            raise
        d.close(); how = "backup-api"
finally:
    s.close()
d = sqlite3.connect(dst); ok = d.execute("PRAGMA quick_check").fetchone()[0]; d.close()
print(f"{src} -> {how} {os.path.getsize(dst)} bytes quick_check={ok}")
sys.exit(0 if ok == "ok" else 1)
