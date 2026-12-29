"""CLA-639 p0: profile the extracts used (read-only JSONL, no databases)."""
import json, collections, sys
R = "/workspace/master-betting/research/claude_architect/reports/"

def rows(p):
    with open(R + p) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    yield json.loads(line)
                except Exception:
                    pass

tl3 = list(rows("CLA-461_scripts/tl3.jsonl"))
print("tl3", len(tl3))
print("ph", collections.Counter(r.get("ph") for r in tl3).most_common())
print("mtt nonnull", sum(r.get("mtt") is not None for r in tl3), "tip_utc", sum(r.get("tip_utc") is not None for r in tl3))
print("gd range", min(r["gd"] for r in tl3), max(r["gd"] for r in tl3))
fx = list(rows("CLA-582_scripts/fx.jsonl"))
tks = collections.defaultdict(list)
for r in tl3:
    tks[r["tk"]].append(r)
hit = 0; ph_cov = collections.Counter()
for r in fx:
    k = r["mve"].split("-")[0]
    if k in tks:
        hit += 1
        ph_cov[tuple(sorted(collections.Counter(x["ph"] for x in tks[k]).items()))] += 1
print("fx join", hit, "of", len(fx))
print(ph_cov.most_common(12))
d27 = list(rows("CLA-485_scripts/d27_fills_only.jsonl"))
print("d27", len(d27), list(d27[0].keys()) if d27 else None)
print(json.dumps(d27[0])[:1500] if d27 else "")
tix = list(rows("CLA-360_scripts/tix_raw.jsonl"))
print("tix phases", collections.Counter(l.get("ph") for t in tix for l in t["legs"]).most_common())
print("tix st nonnull", sum(l.get("st") is not None for t in tix for l in t["legs"]), sum(len(t["legs"]) for t in tix))
print("tix dates", collections.Counter(t["d"] for t in tix))
pf = list(rows("CLA-209_scripts/pf.jsonl"))
print("pf", len(pf), collections.Counter((r["sport"], r["c"]) for r in pf).most_common())
print("pf kind", collections.Counter(r["kind"] for r in pf))
