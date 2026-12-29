"""CLA-579 P0: explore rows551 and CLA-305 rung extract (read-only, JSONL only)."""
import json, collections, random
R = "/workspace/master-betting/research/claude_architect/reports/"
rows = [json.loads(l) for l in open(R + "CLA-551_scripts/rows551.jsonl")]
print("rows", len(rows), "dates", min(r["d"] for r in rows), max(r["d"] for r in rows))
print(collections.Counter((r["sp"], r["cls"]) for r in rows))
random.seed(5)
nc = [r for r in rows if r["cls"] == "prop_no_ceiling"]
for r in random.sample(nc, 25):
    print(r["t"], r["sd"], r["a"], r["y"])
print("---- prot / std / game_line samples")
for c in ("prot_floor_yes", "std_prop_yes", "game_line"):
    for r in random.sample([x for x in rows if x["cls"] == c], 6):
        print(c, r["t"], r["sd"], r["a"])
tl = [json.loads(l) for l in open(R + "CLA-305_scripts/ticket_legs_rung.jsonl")]
print("tl", len(tl), collections.Counter(x["sp"] for x in tl))
print(tl[100]); print(collections.Counter(x["rr"] for x in tl).most_common(8))
m305 = {x["m"] for x in tl}
print("rows551 tickers in 305:", sum(r["t"] in m305 for r in rows), "of", len(rows))
print("NO ceil in 305:", sum(r["t"] in m305 for r in nc), "of", len(nc))
