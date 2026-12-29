"""P0b: print one example of each row shape (legs truncated). Read-only."""
import json, re
SRC = "/workspace/master-betting/data/real_kalshi_combos.jsonl"
SEALED = re.compile(r"-26DEC(2[7-9]|3[01])")
seen = {}
for line in open(SRC):
    r = json.loads(line)
    key = (r.get("row_type"), r.get("event"))
    if key in seen:
        continue
    if SEALED.search(line):
        continue  # never print sealed rows
    rr = dict(r)
    if isinstance(rr.get("legs"), list):
        rr["legs"] = rr["legs"][:2] + ["...%d legs" % len(r["legs"])]
    for k in ("missed_legs", "missed_legs_final", "missed_legs_detail", "hit_legs_final", "fills", "voided_legs"):
        if isinstance(rr.get(k), list):
            rr[k] = rr[k][:2]
    seen[key] = 1
    print("=====", key)
    print(json.dumps(rr)[:2500])
