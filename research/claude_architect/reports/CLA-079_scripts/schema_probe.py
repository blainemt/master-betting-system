"""CLA-079: schema probe of data/real_kalshi_combos.jsonl (JSONL only, read-only)."""
import json, sys, collections
path = sys.argv[1]
rows = []
bad = 0
with open(path) as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except Exception:
            bad += 1
print("rows", len(rows), "bad", bad)
keyc = collections.Counter()
for r in rows:
    for k in r:
        keyc[k] += 1
for k, v in keyc.most_common():
    print(f"{v:6d} {k}")
legk = collections.Counter()
legtypes = collections.Counter()
for r in rows:
    legs = r.get("legs")
    legtypes[type(legs).__name__] += 1
    if isinstance(legs, list):
        for l in legs:
            if isinstance(l, dict):
                for k in l:
                    legk[k] += 1
            else:
                legk["<" + type(l).__name__ + ">"] += 1
print("legs types", legtypes)
for k, v in legk.most_common():
    print(f"{v:7d} leg.{k}")
