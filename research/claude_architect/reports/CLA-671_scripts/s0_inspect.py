"""CLA-671 s0: inspect event types in data/real_kalshi_combos.jsonl (read-only, schema only)."""
import json, collections, sys

P = "/workspace/master-betting/data/real_kalshi_combos.jsonl"
ev = collections.Counter()
keys = collections.defaultdict(set)
lg_keys = collections.Counter()
slates = collections.Counter()
for line in open(P):
    try:
        r = json.loads(line)
    except Exception:
        continue
    e = r.get("event")
    ev[e] += 1
    keys[e] |= set(r.keys())
    if e == "combo_fill":
        slates[str(r.get("slate_date"))[:10]] += 1
    lg = r.get("leg_grades")
    if isinstance(lg, list) and lg and isinstance(lg[0], dict):
        lg_keys.update(lg[0].keys())
print(ev)
for e in ev:
    print(e, sorted(keys[e]))
print("leg_grades keys", lg_keys.most_common(40))
print("fill slates Dec", sorted((k, v) for k, v in slates.items() if k >= "2026-12-20"))
