#!/usr/bin/env python3
"""CLA-960 leak check for cell A (YES side at mid 95c+): is the tip-30 quote pre-game, and does the
lift survive when the leg is selected on its FIRST logged quote (hours earlier)?
Input: CLA-781_scripts/g781.jsonl (tracker legs with first quote t0/a0/b0, last pre-tip quote t1/a1/b1, tip)."""
import json
import statistics as st
from collections import defaultdict

R = "/workspace/master-betting/research/claude_architect/reports"
rows = []
with open(R + "/CLA-781_scripts/g781.jsonl") as f:
    for ln in f:
        r = json.loads(ln)
        if r.get("y") is None or r["d"] >= "2026-12-27":
            continue
        rows.append(r)
print("rows", len(rows), "max date", max(r["d"] for r in rows))


def rep(nm, sel, pk):
    n = len(sel)
    if not n:
        print(nm, "n 0")
        return
    hit = sum(r["y"] for r in sel) / n
    mid = sum(r[pk] for r in sel) / n
    byd = defaultdict(float)
    for r in sel:
        byd[r["d"]] += r["y"] - r[pk] - (hit - mid)
    G = len(byd)
    se = (G / (G - 1.0) * sum(v * v for v in byd.values())) ** 0.5 / n if G > 1 else float("nan")
    print(nm, json.dumps({"n": n, "dates": G, "games": len({r["g"] for r in sel}), "hit": round(100 * hit, 2),
                          "mid": round(100 * mid, 2), "gap_pp": round(100 * (hit - mid), 2), "se_pp": round(100 * se, 2),
                          "misses": n - sum(r["y"] for r in sel)}))


Y = [r for r in rows if r["side"] == "yes" and r["s"] == "ncaab" and r.get("m") is not None and r.get("w") is not None and r["w"] <= 5]
A = [r for r in Y if r["m"] >= 0.95]
lead = [(r["tip"] - r["t1"]) / 60.0 for r in A if r.get("tip") and r.get("t1")]
print("cell A last-quote lead min: min %.1f p10 %.1f median %.1f max %.1f; negative %d of %d" % (
    min(lead), sorted(lead)[len(lead) // 10], st.median(lead), max(lead), sum(1 for x in lead if x < 0), len(lead)))
rep("A_last_quote_mid95", A, "m")
F = []
for r in Y + [r for r in rows if r["side"] == "yes" and r["s"] == "ncaab" and r not in Y and False]:
    if r.get("a0") is None or r.get("b0") is None or r.get("t0") is None or r.get("tip") is None:
        continue
    m0 = (r["a0"] + r["b0"]) / 2
    if r["b0"] <= 0.001 or r["a0"] >= 0.999 or r["a0"] - r["b0"] > 0.0501:
        continue
    F.append(dict(r, m0=m0, lead0=(r["tip"] - r["t0"]) / 3600.0))
F95 = [r for r in F if r["m0"] >= 0.95]
if F95:
    l0 = sorted(r["lead0"] for r in F95)
    print("first-quote lead h: p10 %.1f median %.1f p90 %.1f" % (l0[len(l0) // 10], st.median(l0), l0[9 * len(l0) // 10]))
rep("A_first_quote_mid95", F95, "m0")
rep("A_first_quote_mid95_lead_ge3h", [r for r in F95 if r["lead0"] >= 3], "m0")
rep("A_first_quote_mid95_lead_ge6h", [r for r in F95 if r["lead0"] >= 6], "m0")
jump = [r for r in A if r.get("a0") is not None and r.get("b0") is not None and r["m"] - (r["a0"] + r["b0"]) / 2 >= 0.05]
print("cell A legs whose mid rose 5c+ since first quote:", len(jump), "of", len(A))
for k in ("moneyline", "spread", "total"):
    rep("A_first_quote_mid95/" + k, [r for r in F95 if r["mk"] == k], "m0")
N = [r for r in rows if r["side"] == "no" and r["s"] == "ncaab" and r.get("m") is not None and r.get("w") is not None and r["w"] <= 5 and r["m"] >= 0.95]
rep("NO_side_last_quote_mid95", N, "m")
