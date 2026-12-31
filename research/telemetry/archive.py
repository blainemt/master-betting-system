"""Lossless compression of completed telemetry days after they are fully indexed."""
from __future__ import annotations

import datetime as dt
import fcntl
import gzip
import hashlib
import os
import re
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

ARCHIVE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.(\d+)\.(\d+)\.jsonl\.gz$")
FIRST_DAY = "2026-12-30"


@contextmanager
def index_lock(events_dir):
    d = Path(events_dir)
    if not d.exists():
        yield
        return
    with open(d / ".archive.lock", "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def event_files(edir):
    d = Path(edir)
    return sorted(list(d.glob("*.jsonl")) + [p for p in d.glob("*.jsonl.gz") if ARCHIVE.match(p.name)])


def logical_size(p):
    m = ARCHIVE.match(Path(p).name)
    return int(m.group(3)) if m else Path(p).stat().st_size


def archive_indexed(events_dir, db_path, today=None):
    from .schema import now_pt
    d = Path(events_dir)
    if not d.exists() or not Path(db_path).exists():
        return {"archived": 0, "bytes_before": 0, "bytes_after": 0}
    today = today or now_pt().date()
    cutoff = (today - dt.timedelta(days=1)).isoformat()
    result = {"archived": 0, "bytes_before": 0, "bytes_after": 0}
    with index_lock(d):
        conn = sqlite3.connect(str(db_path), timeout=30)
        try:
            for p in sorted(d.glob("*.jsonl")):
                day = p.name[:-6]
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) or day < FIRST_DAY or day >= cutoff:
                    continue
                with open(p, "rb") as src:
                    fcntl.flock(src, fcntl.LOCK_EX)
                    size = os.fstat(src.fileno()).st_size
                    row = conn.execute("SELECT byte_offset FROM ingest_state WHERE file_name=?", (p.name,)).fetchone()
                    if not size or not row or row[0] != size:
                        continue
                    src.seek(-1, os.SEEK_END)
                    if src.read(1) != b"\n":
                        continue
                    src.seek(0)
                    name = f"{day}.{time.time_ns()}.{size}.jsonl.gz"
                    dst = d / name
                    tmp = d / (name + ".tmp")
                    h = hashlib.sha256()
                    try:
                        with open(tmp, "wb") as raw:
                            with gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=5) as gz:
                                while True:
                                    chunk = src.read(1024 * 1024)
                                    if not chunk:
                                        break
                                    h.update(chunk)
                                    gz.write(chunk)
                            raw.flush()
                            os.fsync(raw.fileno())
                        check = hashlib.sha256()
                        with gzip.open(tmp, "rb") as gz:
                            for chunk in iter(lambda: gz.read(1024 * 1024), b""):
                                check.update(chunk)
                        if check.digest() != h.digest():
                            raise OSError("compressed telemetry verification failed")
                        os.replace(tmp, dst)
                    finally:
                        if tmp.exists():
                            tmp.unlink()
                    with conn:
                        conn.execute(
                            "INSERT OR REPLACE INTO ingest_state(file_name,byte_offset,updated_at) VALUES (?,?,CURRENT_TIMESTAMP)",
                            (name, size),
                        )
                        conn.execute("DELETE FROM ingest_state WHERE file_name=?", (p.name,))
                    p.unlink()
                    result["archived"] += 1
                    result["bytes_before"] += size
                    result["bytes_after"] += dst.stat().st_size
        finally:
            conn.close()
    return result
