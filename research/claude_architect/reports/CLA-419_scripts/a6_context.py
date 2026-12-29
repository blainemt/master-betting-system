"""CLA-419 analysis 6: assists legs against every other market on the same tickets, and the
switch-player counterfactual (replace each removed assists leg by a CORE-class leg that hits with p_rep)."""
import json, os, collections, math
OUT = os.path.dirname(os.path.abspath(__file__)) + "/"
T = [json.loads(l) for l in open(OUT + "tickets.jsonl")]
L = [json.loads(l) for l in open(OUT + "ast_legs_flagged.jsonl")]
TA = [t for t in T if t["has_ast"]]
agg = collections.defaultdict(lambda: [0, 0, 0.0, 0])
for t in TA:
    for x in t["legs"]:
        if x["o"] not in ("hit", "miss"):
            continue
        ser = x["ser"] or ""
        grp = "NBA assists" if ser.startswith("KXNBAAST") else (ser[:5] + "*" if ser.startswith("KXNBA") else ser[:5] + "*")
        a = agg[grp]
        a[0] += 1; a[1] += x["o"] == "hit"
        if x["ask"] is not None:
            a[2] += x["ask"]; a[3] += 1
print("market group | slots | hit | mean ask | gap | share of misses")
tm = sum(a[0] - a[1] for a in agg.values())
for k, a in sorted(agg.items(), key=lambda kv: -(kv[1][0] - kv[1][1]))[:12]:
    ma = a[2] / a[3] if a[3] else float("nan")
    print(f"{k:14s} {a[0]:5d} {a[1]/a[0]:.3f} {ma:.3f} {100*(a[1]/a[0]-ma):+.1f} {100*(a[0]-a[1])/tm:.1f}%")
print("total misses", tm)

byc = collections.defaultdict(list)
for r in L:
    byc[r["combo"]].append(r)
Tm = {t["combo"]: t for t in TA}
rules = {
    "WEAK_CUSH": lambda r: r["fl"]["WEAK_CUSH"],
    "PROT_U96": lambda r: r["fl"]["PROT_U96"],
    "OVEREXP": lambda r: r["fl"]["OVEREXP"],
    "STANDING+PROT_U96": lambda r: r["fl"]["NO_CEIL"] or r["fl"]["STD_YES"] or r["fl"]["PROT_U96"],
    "ALL_ASSISTS_LEGS": lambda r: True,
}
print("switch-player counterfactual: expected tickets won after replacing removed legs (p_rep = 0.96 / 0.93)")
for nm, f in rules.items():
    for prep in (0.96, 0.93):
        ew = 0.0; base = 0
        for c, legs in byc.items():
            t = Tm[c]
            rm = [r for r in legs if f(r)]
            other_miss = t["nmiss"] - sum(r["o"] == "miss" for r in rm)
            if t["nmiss"] == 0:
                base += 1
            if other_miss == 0:
                ew += prep ** len(rm)
        print(f"{nm:20s} p_rep={prep}: baseline wins {base}, expected wins after switch {ew:.2f}")
