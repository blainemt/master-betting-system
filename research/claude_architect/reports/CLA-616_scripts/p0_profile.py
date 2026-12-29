"""CLA-616 p0: profile inputs (read-only, derived jsonl only)."""
import json, collections
R = "/workspace/master-betting/research/claude_architect/reports/"
L = [json.loads(l) for l in open(R + "CLA-242_scripts/shadow_legs_all.jsonl")]
c = collections.Counter((r["src"], r["result"] is not None, r["side"], r["stat"]) for r in L)
for k, v in sorted(c.items()):
    print(k, v)
print(collections.Counter(r["pp_class"] for r in L))
print(collections.Counter(r["pp_role_change"] for r in L))
for src in ["trk_dec03_21", "ft_dec26", "placed_dec01_22"]:
    r = [x for x in L if x["src"] == src][0]
    print(src, json.dumps(r)[:1500])
mv = [json.loads(l) for l in open(R + "CLA-614_scripts/nhl_mv614.jsonl")]
M = {x["l"]: x for x in mv}
print("joined", sum(1 for x in L if x["leg"] in M), collections.Counter(x["src"] for x in L if x["leg"] in M))
print(collections.Counter(x["d"] for x in mv))
print(collections.Counter(x["mk"] for x in mv))
