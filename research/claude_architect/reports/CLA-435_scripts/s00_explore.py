"""CLA-435 s00: explore the placed ticket-leg universe (CLA-269 audit_legs_replay)."""
import json, collections

R = "research/claude_architect/reports/"
rows = [json.loads(l) for l in open(R + "CLA-269_scripts/audit_legs_replay.jsonl")]
print("rows", len(rows))
c = collections.Counter((r.get("sport"), r.get("cls"), r.get("sd")) for r in rows)
for k, v in sorted(c.items(), key=lambda x: -x[1])[:45]:
    print(k, v)
print("dates", min(r["d"] for r in rows), max(r["d"] for r in rows))
print("ld==d", collections.Counter(r.get("ld") == r.get("d") for r in rows))
print("y", collections.Counter(r.get("y") for r in rows))
print("tickets", len(set(r["ticket"] for r in rows)))
print("keys", sorted(set().union(*[r.keys() for r in rows])))
print(collections.Counter(r.get("sport") for r in rows))
print(collections.Counter(r.get("mod") for r in rows).most_common(30))
