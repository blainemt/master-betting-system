"""CLA-968 s6: the 16 highest mids per date at mid 90c+ (all legs of the panel, no flag): realized hits minus the sum of mids,
with a date-level standard error.  Also one leg per game (highest mid of each game) as a Dabble-style variant."""
import json, math, collections
import numpy as np
R = "/workspace/master-betting/research/claude_architect/reports/"
rows = [json.loads(l) for l in open(R + "CLA-952_scripts/u_all.jsonl")]
rows = [r for r in rows if r["d"] < "2026-12-27" and int(round(r["m"] * 1000)) >= 900]
def top(g, N=16):
    s = sorted(g, key=lambda r: -r["m"])
    if len(s) < N: return None
    v = s[N - 1]["m"]; ab = [r for r in s if r["m"] > v]; ti = [r for r in s if r["m"] == v]
    return sum(r["y"] for r in ab) + (N - len(ab)) * float(np.mean([r["y"] for r in ti])), sum(r["m"] for r in ab) + (N - len(ab)) * v
out = {}
for src in ("trk", "per", "mlb", "plc"):
    by = collections.defaultdict(list)
    for r in rows:
        if r["src"] == src: by[r["d"]].append(r)
    for lab in ("any", "one_per_game"):
        d_ = []
        for d, g in sorted(by.items()):
            if lab == "one_per_game":
                bg = {}
                for r in g:
                    if r["g"] not in bg or r["m"] > bg[r["g"]]["m"]: bg[r["g"]] = r
                g = list(bg.values())
            t = top(g)
            if t: d_.append((t[0], t[1]))
        if len(d_) < 3: continue
        a = np.array(d_); diff = a[:, 0] - a[:, 1]
        out[src + "_" + lab] = dict(dates=len(a), hits=round(float(a[:, 0].mean()), 3), sum_of_mids=round(float(a[:, 1].mean()), 3),
                                    shortfall_hits=round(float(diff.mean()), 3), se=round(float(diff.std(ddof=1) / math.sqrt(len(a))), 3),
                                    per_leg_pp=round(100 * float(diff.mean()) / 16, 2), perfect_slates=int((a[:, 0] > 15.999).sum()),
                                    expected_perfect=round(float(np.sum((a[:, 1] / 16) ** 16)), 1))
        print(src, lab, out[src + "_" + lab])
json.dump(out, open(R + "CLA-968_scripts/o6_top16_shortfall.json", "w"), indent=1)
