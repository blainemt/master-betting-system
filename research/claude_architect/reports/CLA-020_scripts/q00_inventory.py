"""CLA-020 read-only inventory of RFQ quote/fill logs. No DB access, no network."""
import collections
import glob
import json
import os

ROOT = "/workspace/master-betting"


def jl(path):
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except ValueError:
                continue


names = []
for base, dirs, files in os.walk(ROOT):
    dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "_guardian_injury_archive", "__pycache__")]
    for f in files:
        low = f.lower()
        if any(k in low for k in ("rfq", "quote", "requote", "combo")) and low.endswith((".json", ".jsonl", ".csv", ".parquet")):
            p = os.path.join(base, f)
            names.append((os.path.relpath(p, ROOT), os.path.getsize(p)))
print("== files ==", len(names))
for n, s in sorted(names, key=lambda x: -x[1])[:60]:
    print(s, n)

for rel in ("data/real_kalshi_combos.jsonl", "data/real_kalshi_combos_backfill.jsonl"):
    ev = collections.Counter()
    keys = collections.Counter()
    n = 0
    for r in jl(os.path.join(ROOT, rel)):
        n += 1
        ev[r.get("event")] += 1
        keys.update(r.keys())
    print("==", rel, n, ev.most_common(25))
    print([k for k in keys.most_common() if any(t in k.lower() for t in ("quote", "rfq", "round", "ts", "tip", "leg", "fill", "mult", "age"))])
