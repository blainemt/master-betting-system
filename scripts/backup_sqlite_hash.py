#!/usr/bin/env python3
"""Hash a streamed SQLite snapshot, or verify a decompressed snapshot from stdin."""
import hashlib
import subprocess
import sys
from pathlib import Path

def verify():
    expected_n, expected_h = int(sys.argv[2]), sys.argv[3]
    h = hashlib.sha256()
    n = 0
    header = b""
    while True:
        b = sys.stdin.buffer.read(1 << 20)
        if not b:
            break
        if len(header) < 16:
            header += b[:16-len(header)]
        h.update(b)
        n += len(b)
    ok = n == expected_n and h.hexdigest() == expected_h and (n == 0 or header == b"SQLite format 3\x00")
    sys.exit(0 if ok else 3)

def main():
    if sys.argv[1] == "--verify":
        verify()
    src, record = sys.argv[1:]
    p = subprocess.Popen([sys.executable, str(Path(__file__).with_name("backup_sqlite_stream.py")), src],
                         stdout=subprocess.PIPE)
    h = hashlib.sha256()
    n = 0
    try:
        while True:
            b = p.stdout.read(1 << 20)
            if not b:
                break
            h.update(b)
            n += len(b)
            sys.stdout.buffer.write(b)
        sys.stdout.buffer.flush()
    finally:
        p.stdout.close()
        rc = p.wait()
    if rc:
        sys.exit(rc)
    Path(record).write_text(f"{n} {h.hexdigest()}\n")

if __name__ == "__main__":
    main()
