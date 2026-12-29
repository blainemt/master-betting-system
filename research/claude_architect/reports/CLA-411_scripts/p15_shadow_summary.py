"""CLA-411 p15: hit rate and mean ask by shadow flag (distinct legs and ticket-legs) (read-only)."""
import json, collections
D = "/workspace/master-betting/research/claude_architect/reports/CLA-411_scripts/"
rows = [json.loads(l) for l in open(D + "shadow_cla411.jsonl")]
agg = collections.defaultdict(lambda: [0, 0, 0.0, 0, set()])
for r in rows:
    if r["outcome"] not in ("hit", "miss"):
        continue
    keys = r["leg_flags"] + r["ticket_flags"] + ["ALL_" + r["leg_class"], r["verdict"] + "_" + r["leg_class"]]
    for k in keys:
        a = agg[k]
        a[0] += 1
        a[1] += r["outcome"] == "hit"
        if r["ask"] is not None:
            a[2] += r["ask"]
            a[3] += 1
        a[4].add((r["market_ticker"], r["side"]))
for k, a in sorted(agg.items()):
    print(k, "ticket-legs", a[0], "distinct", len(a[4]), "hit", round(a[1] / a[0], 3), "mean ask", round(a[2] / a[3], 3) if a[3] else None, "priced", a[3])
