"""CLA-037 read-only inventory: names and sizes of derived files only. Opens no database."""
import collections
import os
import sys

root = '/workspace/master-betting'
mode = sys.argv[1] if len(sys.argv) > 1 else 'parquet'

if mode == 'parquet':
    agg = collections.defaultdict(lambda: [0, 0, []])
    for dp, dn, fn in os.walk(os.path.join(root, 'research')):
        dn[:] = [d for d in dn if d not in ('__pycache__', '.git', 'node_modules')]
        for f in fn:
            if f.endswith('.parquet'):
                p = os.path.join(dp, f)
                try:
                    s = os.path.getsize(p)
                except OSError:
                    continue
                a = agg[os.path.relpath(dp, root)]
                a[0] += 1
                a[1] += s
                a[2].append((s, f))
    rows = sorted(agg.items(), key=lambda kv: -kv[1][1])[:50]
    for d, (n, s, fs) in rows:
        fs.sort(reverse=True)
        print(f"{s/1e6:9.1f}MB n={n:4d} {d} :: " + ", ".join(f for _, f in fs[:4]))
elif mode == 'ls':
    for d in sys.argv[2:]:
        p = os.path.join(root, d)
        try:
            ents = sorted(os.listdir(p))
        except Exception as e:  # noqa: BLE001
            print(d, 'ERR', e)
            continue
        out = []
        for e in ents[:60]:
            fp = os.path.join(p, e)
            if e.endswith(('.db', '-wal', '-shm', '.sqlite', '.sqlite3')):
                continue
            try:
                sz = os.path.getsize(fp) if os.path.isfile(fp) else -1
            except OSError:
                sz = -2
            out.append(f"{e}({'dir' if sz == -1 else str(round(sz/1e6, 2)) + 'MB'})")
        print(f"## {d} [{len(ents)}]: " + ", ".join(out))
elif mode == 'find':
    # find files by substring in name under given dirs (names only)
    subs = sys.argv[2].split(',')
    for base in sys.argv[3:]:
        for dp, dn, fn in os.walk(os.path.join(root, base)):
            dn[:] = [d for d in dn if d not in ('__pycache__', '.git', 'node_modules') and not d.startswith('_guardian')]
            for f in fn:
                if f.endswith(('.db', '-wal', '-shm', '.sqlite', '.sqlite3')):
                    continue
                if any(s.lower() in f.lower() for s in subs):
                    p = os.path.join(dp, f)
                    try:
                        s_ = os.path.getsize(p)
                    except OSError:
                        s_ = -1
                    print(f"{s_/1e6:9.2f}MB {os.path.relpath(p, root)}")
