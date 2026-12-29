"""CLA-079 probe 2: census of row kinds and sample rows (legs truncated)."""
import json, sys, collections
path = sys.argv[1]
rows = [json.loads(l) for l in open(path) if l.strip()]
c = collections.Counter()
for r in rows:
    c[(r.get("source"), r.get("row_type"), r.get("mode"), r.get("placed"), r.get("paper"), isinstance(r.get("legs"), list))] += 1
for k, v in sorted(c.items(), key=lambda x: -x[1]):
    print(v, k)
print("---- collections (ticker prefixes)")
tc = collections.Counter()
for r in rows:
    t = r.get("ticker") or r.get("market_ticker") or ""
    tc[t.split("-")[0] if t else None] += 1
print(tc.most_common(30))
mv = collections.Counter()
for r in rows:
    m = r.get("mve")
    mv[json.dumps(m)[:80] if m is not None else None] += 1
print("mve", mv.most_common(10))
pp = collections.Counter()
for r in rows:
    m = r.get("protected_picks")
    pp[json.dumps(m)[:80] if m is not None else None] += 1
print("protected_picks", pp.most_common(10))
# any 1MISS mention
n1 = sum(1 for l in open(path) if "1MISS" in l or "2MISS" in l or "SHARD1" in l)
print("lines mentioning 1MISS/2MISS/SHARD1:", n1)
def trunc(r):
    r = dict(r)
    for k in ("legs", "all_quotes", "quotes", "receipt_legs", "missed_legs_detail", "fills"):
        if isinstance(r.get(k), list) and len(r[k]) > 2:
            r[k] = r[k][:2] + ["...%d more" % (len(r[k]) - 2)]
    s = json.dumps(r)
    return s[:3500]
seen = set()
want = int(sys.argv[2]) if len(sys.argv) > 2 else 6
for i, r in enumerate(rows):
    k = (r.get("source"), r.get("row_type"), isinstance(r.get("legs"), list), "chosen_quote" in r, "all_quotes" in r)
    if k in seen:
        continue
    seen.add(k)
    if len(seen) > want:
        break
    print("==== row", i, k)
    print(trunc(r))
