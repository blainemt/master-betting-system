"""CLA-787: schema inspection of reused extracts (no databases)."""
import json, os, collections
R = "/workspace/master-betting/research/claude_architect/reports"
def head(p, n=2):
    with open(p) as f:
        for i, l in enumerate(f):
            if i >= n: break
            print(p.split("/")[-1], l[:600].rstrip())
for p in ["CLA-635_scripts/st635.jsonl", "CLA-750_scripts/rows_nfl.jsonl", "CLA-750_scripts/rows_mlb.jsonl",
          "CLA-750_scripts/res_x3_coupling.jsonl"]:
    head(os.path.join(R, p))
print(os.listdir(os.path.join(R, "CLA-635_scripts")))
c = collections.Counter(); keys = collections.Counter(); dates = collections.Counter()
with open(os.path.join(R, "CLA-635_scripts/st635.jsonl")) as f:
    for l in f:
        r = json.loads(l); c[(r.get("s"), r.get("m"))] += 1; keys.update(r.keys())
print(c.most_common(30)); print(keys)
# sample ncaab rows
n = 0
with open(os.path.join(R, "CLA-635_scripts/st635.jsonl")) as f:
    for l in f:
        r = json.loads(l)
        if r.get("s") == "ncaab" and n < 6:
            print(l[:400].rstrip()); n += 1
