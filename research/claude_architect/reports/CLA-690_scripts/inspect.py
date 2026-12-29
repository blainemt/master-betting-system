import json, collections
R = "/workspace/master-betting/research/claude_architect/reports/"
c = collections.Counter(); keys = set(); first = None
for l in open(R + "CLA-645_scripts/e645.jsonl"):
    r = json.loads(l); keys |= set(r)
    c[(r["s"], r.get("mk"), r["l"].split(":")[1] if ":" in r["l"] else None)] += 1
    if first is None: first = r
print(first)
print(sorted(keys))
for k, v in sorted(c.items(), key=lambda kv: (str(kv[0]))): print(k, v)
c2 = collections.Counter(); k2 = set(); f2 = None
for l in open(R + "CLA-114_scripts/ev.jsonl"):
    r = json.loads(l); k2 |= set(r)
    if f2 is None: f2 = r
    c2[(r.get("fr"), r.get("to"))] += 1
print(f2); print(sorted(k2)); print(c2.most_common(12))
