"""Read-only extract of latest leg_grades rows from data/real_kalshi_combos.jsonl (plain file read, no DB)."""
import json, sys
src = "data/real_kalshi_combos.jsonl"
latest = {}
order = []
n = 0
with open(src) as f:
    for line in f:
        if '"leg_grades"' not in line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("row_type") != "leg_grades":
            continue
        n += 1
        key = r.get("ticker")
        if key not in latest:
            order.append(key)
        latest[key] = r
with open("research/ops/redteam/leg_grades_latest.jsonl", "w") as o:
    for k in order:
        o.write(json.dumps(latest[k]) + "\n")
print("leg_grades rows", n, "tickets", len(latest))
