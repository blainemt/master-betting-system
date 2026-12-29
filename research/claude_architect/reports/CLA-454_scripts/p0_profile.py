"""P0: profile data/real_kalshi_combos.jsonl keys (read-only)."""
import json, collections
SRC = "/workspace/master-betting/data/real_kalshi_combos.jsonl"
keys = collections.Counter(); ev = collections.Counter(); rt = collections.Counter()
n = 0; bad = 0
for line in open(SRC):
    try:
        r = json.loads(line)
    except Exception:
        bad += 1
        continue
    n += 1
    ev[r.get("event")] += 1
    rt[r.get("row_type")] += 1
    for k in r:
        keys[k] += 1
print("rows", n, "bad", bad)
print("event", ev.most_common(20))
print("row_type", rt.most_common())
print("keys", keys.most_common(150))
