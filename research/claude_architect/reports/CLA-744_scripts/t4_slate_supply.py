"""CLA-744: per-slate maximum single-ticket multiplier from the union of that slate's placed legs (Dec 1-26),
under one leg per player, one line and one total per game, ask >= floor. Policies V3 (standing orders) and
V3+owner NO-ceiling override. Decision-time fields only (ask, class); no outcome used.
Output: r8_slate_supply.json
"""
import json, math, collections

B = "/workspace/master-betting/research/claude_architect/reports/"
rows = [json.loads(l) for l in open(B + "CLA-695_scripts/pl695.jsonl")]
V2 = {"PASS", "U", "C2"}
for r in rows:
    r["v3"] = ("NO_CEIL" if r["lc"] == "no_ceil" else "PASS") if r["dec"] in V2 else r["dec"]
    p = r["mt"].split("-")
    r["fam"] = ("P", p[2]) if r["lc"] in ("prot_yes", "yes_unprot", "no_ceil") and len(p) > 2 else (
        ("L", r["g"]) if r["lc"] == "line" else ("T", r["g"]))

out = {}
for floor in (0.80, 0.85, 0.90):
    for pol, ok in (("V3", lambda r: r["v3"] == "PASS"), ("V3_OVERRIDE", lambda r: r["v3"] in ("PASS", "NO_CEIL")),
                    ("NO_GATE", lambda r: True)):
        per = {}
        by = collections.defaultdict(dict)
        for r in rows:
            if r["a"] is None or r["a"] < floor or r["a"] >= 0.995 or not ok(r):
                continue
            k = (r["mt"], r["sd"])
            by[r["d"]].setdefault(k, r)
        for d in sorted({r["d"] for r in rows}):
            best = {}
            for r in by.get(d, {}).values():
                f = r["fam"]
                if f not in best or r["a"] < best[f]["a"]:
                    best[f] = r  # max multiplier: cheapest leg per family
            m = math.exp(sum(math.log(1 / r["a"]) for r in best.values())) if best else 1.0
            per[d] = {"unique_legs": len(by.get(d, {})), "families": len(best), "max_mult": round(m, 1)}
        ms = sorted(v["max_mult"] for v in per.values())
        out["f%02d_%s" % (round(floor * 100), pol)] = {
            "median_max_mult": ms[len(ms) // 2], "slates": len(ms),
            "slates_ge": {M: sum(1 for x in ms if x >= M) for M in (10, 50, 100, 250, 500, 1000)},
            "per_slate": per}
json.dump(out, open(B + "CLA-744_scripts/r8_slate_supply.json", "w"), indent=1)
for k, v in out.items():
    print(k, v["median_max_mult"], v["slates_ge"])
