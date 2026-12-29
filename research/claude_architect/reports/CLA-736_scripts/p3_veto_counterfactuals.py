"""CLA-736 P9: two-sided veto counterfactuals on unique placed legs, Dec 8-26 (Dec 27+ sealed).

For each candidate veto: misses removed, winners passed up, hit rate vs ask, and the
per-removed-leg ticket efficiency factor a/h (ticket hit-to-price ratio multiplies by
ask/hit for every vetoed leg, holding the rest of the ticket fixed).
Also a ticket replay: for held tickets, how many missed tickets had ALL their misses
inside the veto set (the veto would have turned them into winners at a lower multiplier).
"""
import collections
import contextlib
import io
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
with contextlib.redirect_stdout(io.StringIO()):
    import p1_postmortem as P

F = [r for r in P.legs if r["tdate"] >= "2026-12-08"]
V = {
    "PROT_YES_lt96": lambda r: r["prot"] and r["side"] == "yes" and r["ask"] < 0.96,
    "NCAAB_any": lambda r: r["sport"] == "cbb",
    "NFL_YES": lambda r: r["sport"] == "nfl" and r["side"] == "yes",
    "ask_085_090": lambda r: 0.85 <= r["ask"] < 0.90,
}
OUT = {}
for name, f in V.items():
    S = [r for r in F if f(r)]
    h = sum(r["y"] for r in S)
    a = sum(r["ask"] for r in S) / len(S)
    OUT[name] = {"n_unique_legs": len(S), "misses_removed": len(S) - h, "winners_passed": h,
                 "hit": round(h / len(S), 4), "mean_ask": round(a, 4),
                 "efficiency_factor_per_leg": round(a / (h / len(S)), 4)}
    # ticket replay on held tickets dated Dec 8-26
    saved = lost_mult = 0
    nt = 0
    for t in P.tickets:
        if t["date"] < "2026-12-08":
            continue
        nt += 1
        inset = [k for k in t["legs"] if f(P.U[k])]
        if not inset:
            continue
        misses = [k for k in t["legs"] if P.U[k]["y"] == 0]
        if misses and all(f(P.U[k]) for k in misses):
            saved += 1
    OUT[name]["held_tickets_dec08_26"] = nt
    OUT[name]["missed_tickets_all_misses_inside_veto"] = saved
with open(os.path.join(HERE, "out_p3_veto_counterfactuals.json"), "w") as fh:
    json.dump(OUT, fh, indent=1)
print(json.dumps(OUT, indent=1))
