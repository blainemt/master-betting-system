#!/usr/bin/env python3
"""CLA-690 lead check S690-1: 90%+ NBA legs quoted 60-360 min after a 20+ min teammate Out.
Halves, side, market, and an expanding-window walk-forward offset (shrunk n/(n+k)) scored by Brier."""
import json, collections, sys
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-690_scripts")
import replay690 as rp

legs, ev = rp.load(); rp.attach_events(legs, ev)
P = rp.panel(legs, lo=0.90)
def flag(r, lo=60, hi=360):
    return any(e["rel"] == "teammate" and e["kind"] == "out" and lo <= e["age1"] < hi for e in r["rel"])
F = [r for r in P if flag(r)]
res = {"all": rp.cell(F), "rest": rp.cell([r for r in P if not flag(r)])}
for h, f in (("H1", lambda d: d <= "2026-12-13"), ("H2", lambda d: d > "2026-12-13")):
    res[h] = rp.cell([r for r in F if f(r["d"])])
for s in ("yes", "no"):
    res["side_" + s] = rp.cell([r for r in F if r["sd"] == s])
for mk in sorted(set(r["mk"] for r in F)):
    res["mk_" + mk] = rp.cell([r for r in F if r["mk"] == mk])
res["wide_20_360"] = rp.cell([r for r in P if flag(r, 20, 360)])
# walk-forward offset
out = []
for k in (0, 50, 200):
    tot_m = tot_o = 0.0; n = 0; better = worse = 0
    for t in sorted(set(r["d"] for r in F)):
        if t < "2026-12-10":
            continue
        tr = [r for r in F if r["d"] < t]; te = [r for r in F if r["d"] == t]
        if not tr or not te:
            continue
        dl = sum(r["y"] - r["m1"] for r in tr) / len(tr) * len(tr) / (len(tr) + k)
        bm = sum((r["m1"] - r["y"]) ** 2 for r in te)
        bo = sum((min(0.995, max(0.005, r["m1"] + dl)) - r["y"]) ** 2 for r in te)
        tot_m += bm; tot_o += bo; n += len(te)
        better += bo < bm; worse += bo > bm
    out.append({"k": k, "n_test": n, "brier_mid": round(tot_m / n, 5) if n else None, "brier_off": round(tot_o / n, 5) if n else None,
                "days_better": better, "days_worse": worse})
res["wf"] = out
json.dump(res, open(rp.OUT + "lead690_out.json", "w"), indent=1)
for k, v in res.items():
    print(k, json.dumps(v))
