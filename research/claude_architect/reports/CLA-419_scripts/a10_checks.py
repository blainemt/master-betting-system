"""CLA-419 analysis 10: checks behind report statements — composition of the 0.90-0.93 band, and the
day-cap variants (CORE 50% vs ask>=0.96 50% vs flat 25%) on Dec 21 and Dec 26 missed slots."""
import json, os, math, collections
OUT = os.path.dirname(os.path.abspath(__file__)) + "/"
L = [json.loads(l) for l in open(OUT + "ast_legs_flagged.jsonl")]
u = {}
for r in L:
    u.setdefault(r["t"] + "|" + r["s"], r)
band = [r for r in u.values() if r["o"] in ("hit", "miss") and r["ask"] is not None and 0.90 <= r["ask"] < 0.93]
print("0.90-0.93 unique legs", len(band), "by side", collections.Counter(r["s"] for r in band))
y = [r for r in band if r["s"] == "yes"]
print(" YES: rung", collections.Counter(r["rung"] for r in y), "m20<5 among rung2", sum(1 for r in y if r["rung"] == 2 and r.get("f_m20") is not None and r["f_m20"] < 5), "of rung2 with m20", sum(1 for r in y if r["rung"] == 2 and r.get("f_m20") is not None))
for s in ("yes", "no"):
    rr = [r for r in band if r["s"] == s]
    print(f" {s}: n={len(rr)} hit={sum(r['o']=='hit' for r in rr)/len(rr):.3f}")
day_tk = collections.defaultdict(set)
for r in L:
    day_tk[r["gdate"]].add(r["combo"])
for variant in ("core50", "ask96_50", "flat25"):
    seen = collections.Counter(); removed_miss = collections.Counter(); removed_hit = collections.Counter()
    for r in sorted(L, key=lambda r: (r["gdate"], r["combo"])):
        k = r["t"] + "|" + r["s"]; seen[k] += 1
        n = len(day_tk[r["gdate"]])
        if variant == "core50":
            sh = 0.5 if r["cls"] == "CORE" else 0.25
        elif variant == "ask96_50":
            sh = 0.5 if (r["ask"] is not None and r["ask"] >= 0.96) else 0.25
        else:
            sh = 0.25
        cap = max(1, math.ceil(sh * n)) if n >= 4 else n
        if seen[k] > cap:
            (removed_miss if r["o"] == "miss" else removed_hit)[r["gdate"]] += 1
    print(variant, "missed slots removed: Dec21", removed_miss["2026-12-21"], "Dec26", removed_miss["2026-12-26"], "all", sum(removed_miss.values()),
          "| hit slots removed all", sum(removed_hit.values()))
