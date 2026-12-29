"""CLA-671 s2: Dec 26 rows in j650 - lead coverage, sport mix, timestamps (Dec 26 only; Dec 27+ sealed)."""
import json, collections

R = "/workspace/master-betting/research/claude_architect/reports/"
c = collections.Counter(); ts = collections.Counter(); tags = collections.Counter()
leads = []
for line in open(R + "CLA-650_scripts/j650.jsonl"):
    r = json.loads(line)
    if r.get("d") != "2026-12-26":
        continue
    # sealed-date guard on the ticker token too
    if "26DEC27" in r["tk"] or "26DEC28" in r["tk"]:
        c["sealed_token_skipped"] += 1
        continue
    c[(r.get("sport"), r.get("lead") is None)] += 1
    ts[(r.get("ts") or "NONE")[:13]] += 1
    tags[r.get("tag")] += 1
    if r.get("lead") is not None:
        leads.append(r["lead"])
print(c)
print(sorted(ts.items()))
print(tags.most_common(20))
leads.sort()
print("lead min/med/max", leads[0] if leads else None, leads[len(leads)//2] if leads else None, leads[-1] if leads else None)
