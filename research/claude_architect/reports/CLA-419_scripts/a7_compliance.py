"""CLA-419 analysis 7: standing-order compliance of placed assists slots by date (Dec 14-26)."""
import json, os, collections
OUT = os.path.dirname(os.path.abspath(__file__)) + "/"
L = [json.loads(l) for l in open(OUT + "ast_legs_flagged.jsonl")]
c = collections.defaultdict(collections.Counter)
for r in L:
    if r["gdate"] < "2026-12-14":
        continue
    k = "NO" if r["s"] == "no" else ("PROT_YES" if r["prot"] else "STD_YES")
    c[r["gdate"]][k] += 1
    c[r["gdate"]][k + "_miss"] += r["o"] == "miss"
for d in sorted(c):
    print(d, dict(c[d]))
tk = collections.defaultdict(set)
for r in L:
    tk[r["gdate"]].add(r["combo"])
print({d: len(v) for d, v in sorted(tk.items()) if d >= "2026-12-14"})
