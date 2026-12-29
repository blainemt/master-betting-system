"""CLA-464 P0b: row types in data/real_kalshi_combos.jsonl (keys only; no Dec 27+ results printed)."""
import json, collections as C
P = "/workspace/master-betting/data/real_kalshi_combos.jsonl"
types = C.Counter()
keys = {}
n = 0
for line in open(P):
    try:
        r = json.loads(line)
    except Exception:
        types["BAD"] += 1
        continue
    t = (r.get("row_type"), r.get("event"))
    types[t] += 1
    keys.setdefault(t, set()).update(r.keys())
    n += 1
print(n)
for t, c in types.most_common():
    print(t, c, sorted(keys.get(t, []))[:60])
