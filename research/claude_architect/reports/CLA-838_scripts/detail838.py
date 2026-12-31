"""CLA-838 detail listings: false passes, near-miss tickets, winners, composition calibration."""
import json, collections, math, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
PASS = {"A", "B", "F"}
SEALED = re.compile(r"26DEC(2[7-9]|3[01])")
rows = [json.loads(l) for l in open(os.path.join(HERE, "tl838.jsonl"))]
rows = [r for r in rows if not SEALED.search(r["leg"])]
T = collections.defaultdict(list)
for r in rows:
    T[r["c"]].append(r)
o = json.load(open(os.path.join(HERE, "a838_results.json")))
out = {"false_passes": o["false_passes"], "cf_ratio_path": o["cf_ratio_path"]}

nm = []
for c, L in T.items():
    m = [x for x in L if x["y"] == 0]
    if len(m) == 1:
        x = m[0]
        nm.append({"d": L[0]["d"], "tag": L[0]["tag"], "n": len(L), "pia": round(math.prod(z["a"] for z in L), 5),
                   "miss_leg": x["leg"], "miss_ask": x["a"], "miss_tier": x["t2"], "miss_live": x["live"],
                   "miss_cls": x["cls"], "miss_inj": x["inj"], "npass": sum(z["t2"] in PASS for z in L),
                   "nlive": sum(z["live"] for z in L)})
out["near_miss"] = sorted(nm, key=lambda r: r["d"])
out["winners"] = [{"tag": L[0]["tag"], "d": L[0]["d"],
                   "legs": [(x["leg"], x["a"], x["t2"], x["live"]) for x in L]}
                  for c, L in T.items() if all(x["y"] == 1 for x in L)]

# ticket calibration by composition
def bucket(L):
    ps = sum(x["t2"] in PASS for x in L) / len(L)
    ls = sum(x["live"] for x in L) / len(L)
    n = len(L)
    return ("pass>=50%" if ps >= 0.5 else "pass<50%",
            "live>0" if ls > 0 else "pregame",
            "n<=10" if n <= 10 else ("n11-30" if n <= 30 else "n>30"))
cal = collections.defaultdict(lambda: [0, 0, 0.0, 0.0])
for c, L in T.items():
    b = " ".join(bucket(L))
    w = int(all(x["y"] == 1 for x in L))
    cal[b][0] += 1
    cal[b][1] += w
    cal[b][2] += math.prod(x["a"] for x in L)
    cal[b][3] += sum(1 - x["y"] for x in L)
out["ticket_cal_by_bucket"] = {k: {"tickets": v[0], "wins": v[1], "sum_prod_ask": round(v[2], 3),
                                   "mean_misses": round(v[3] / v[0], 2)} for k, v in sorted(cal.items())}

# leg-count distribution and expected misses per ticket at ask vs realized
em = []
for c, L in T.items():
    em.append((sum(1 - x["a"] for x in L), sum(1 - x["y"] for x in L), len(L)))
out["exp_vs_real_misses"] = {"tickets": len(em), "sum_exp_miss_at_ask": round(sum(a for a, _, _ in em), 1),
                             "sum_real_miss": sum(b for _, b, _ in em),
                             "median_legs": sorted(n for _, _, n in em)[len(em) // 2]}
# pass-tier supply per date vs legs used per date
sup = collections.defaultdict(set)
use = collections.Counter()
for r in rows:
    use[r["d"]] += 1
    if r["t2"] in PASS and not r["live"]:
        sup[r["d"]].add(r["leg"])
out["pass_supply_by_date"] = {d: {"unique_pregame_pass_legs": len(sup[d]), "ticket_legs_used": use[d],
                                  "tickets": len({r['c'] for r in rows if r['d'] == d})} for d in sorted(use)}
json.dump(out, open(os.path.join(HERE, "d838_detail.json"), "w"), indent=1)
