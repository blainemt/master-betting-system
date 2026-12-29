"""CLA-038 read-only inventory: locate files that mention Kalshi Protected Picks (*PROT) tickers.

Scans text-like derived files (json/jsonl/md/csv/txt/py) under the given roots for the regex
KX[A-Z0-9]+PROT. Never opens *.db / -wal / -shm / sqlite files. Prints path, size, hit count.
Usage: python3 q00_find_prot.py <max_mb> <root> [<root> ...]
"""
import os
import re
import sys

ROOT = '/workspace/master-betting'
PAT = re.compile(rb'KX[A-Z0-9]{3,20}PROT')
SKIP_EXT = ('.db', '-wal', '-shm', '.sqlite', '.sqlite3', '.parquet', '.pkl', '.joblib', '.png', '.jpg',
            '.gz', '.zip', '.zst', '.npy', '.npz', '.pt', '.bin', '.pyc', '.lock', '.xz', '.bz2')
SKIP_DIR = {'__pycache__', '.git', 'node_modules', '.venv', 'venv'}

max_mb = float(sys.argv[1])
roots = sys.argv[2:]
hits = []
nfiles = 0
for base in roots:
    bp = os.path.join(ROOT, base)
    if os.path.isfile(bp):
        walker = [(os.path.dirname(bp), [], [os.path.basename(bp)])]
    else:
        walker = os.walk(bp)
    for dp, dn, fn in walker:
        dn[:] = [d for d in dn if d not in SKIP_DIR and not d.startswith('_guardian')]
        for f in fn:
            if f.lower().endswith(SKIP_EXT):
                continue
            p = os.path.join(dp, f)
            try:
                sz = os.path.getsize(p)
            except OSError:
                continue
            if sz > max_mb * 1e6 or sz == 0:
                continue
            nfiles += 1
            try:
                with open(p, 'rb') as fh:
                    data = fh.read()
            except OSError:
                continue
            m = PAT.findall(data)
            if m:
                hits.append((len(m), sz, os.path.relpath(p, ROOT), sorted({x.decode() for x in m})[:8]))
hits.sort(reverse=True)
print(f'scanned {nfiles} files; {len(hits)} with PROT tickers')
for n, sz, p, ex in hits[:400]:
    print(f'{n:7d} hits {sz/1e6:8.2f}MB {p} :: {",".join(ex)}')
