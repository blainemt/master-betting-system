"""Read-only inventory of CLA-015 inputs. Text files only; no SQLite, no network, no env access."""
import collections
import json
import os

ROOT = "/workspace/master-betting"


def rows(path):
    with open(os.path.join(ROOT, path)) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    yield json.loads(line)
                except ValueError:
                    continue


for lib in ("numpy", "pandas", "scipy", "duckdb"):
    try:
        m = __import__(lib)
        print(lib, m.__version__)
    except Exception as e:
        print(lib, "MISSING", type(e).__name__)

res = {}
for r in rows("research/forward_tracker/results.jsonl"):
    res[r["ticker"]] = r.get("result")
print("results", len(res), collections.Counter(res.values()))

n = 0
keys = collections.Counter()
srcs = collections.Counter()
by_date = collections.defaultdict(set)
for r in rows("research/forward_tracker/log.jsonl"):
    n += 1
    keys.update(r.keys())
    srcs[(r.get("sport"), r.get("src"))] += 1
    by_date[str(r.get("tip"))[:10]].add(r.get("leg"))
print("log rows", n)
print("keys", dict(keys))
print("sport/src", srcs.most_common(12))
for d in sorted(by_date):
    g = sum(1 for leg in by_date[d] if res.get(leg.split(":")[0]) in ("yes", "no"))
    print(d, "legs", len(by_date[d]), "graded", g)

c = 0
top = collections.Counter()
legkeys = collections.Counter()
status = collections.Counter()
sample = None
for r in rows("data/real_kalshi_combos.jsonl"):
    c += 1
    top.update(r.keys())
    status[r.get("status")] += 1
    for leg in r.get("legs") or []:
        if isinstance(leg, dict):
            legkeys.update(leg.keys())
print("combo rows", c)
print("top keys", top.most_common(45))
print("status", status.most_common(15))
print("leg keys", legkeys.most_common(50))
