"""CLA-787 W7: chronological stability of the R14 pace coupling (both teams' same-side team totals, one game, same k)."""
import json, collections
import numpy as np
OUT = "/workspace/master-betting/research/claude_architect/reports/CLA-787_scripts"
ev = [json.loads(l) for l in open(OUT + "/wf_events.jsonl")]
pairs = collections.defaultdict(dict)
for e in ev:
    if e["fam"] in ("tt_floor", "tt_ceil") and e["sp"] in ("nba", "ncaab", "nfl", "ncaaf", "mlb"):
        pairs[(e["sp"], e["g"], e["k"], e["fam"])][e["side"]] = e
out = []
by = collections.defaultdict(list)
for (sp, g, k, fam), d in pairs.items():
    if "h" in d and "a" in d:
        by[(sp, fam)].append((d["h"]["d"], d["h"]["y"], d["a"]["y"], d["h"]["N"], d["a"]["N"]))
for (sp, fam), rs in sorted(by.items()):
    rs.sort(); ds = sorted(set(r[0] for r in rs)); med = ds[len(ds) // 2]
    for lab, ss in (("H1", [r for r in rs if r[0] < med]), ("H2", [r for r in rs if r[0] >= med])):
        mh = 1 - np.mean([r[1] for r in ss]); ma = 1 - np.mean([r[2] for r in ss])
        jm = np.mean([(1 - r[1]) * (1 - r[2]) for r in ss])
        ind = mh * ma
        out.append({"sp": sp, "fam": fam, "half": lab, "pairs": len(ss), "joint_miss": round(float(jm), 4), "indep": round(float(ind), 4), "ratio": round(float(jm / ind), 2) if ind > 0 else None, "obs_joint_misses": int(round(jm * len(ss))), "exp_joint_misses": round(float(ind * len(ss)), 1)})
json.dump(out, open(OUT + "/res_wf_pace_halves.json", "w"), indent=1)
for o in out: print(o)
