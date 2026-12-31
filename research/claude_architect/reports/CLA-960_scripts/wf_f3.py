#!/usr/bin/env python3
"""CLA-960 F3: overlap and robustness of the two post hoc tracker cells (see wf_followup.py)."""
import json
import sys
from collections import defaultdict

sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-960_scripts")
import wf_recipes as W  # noqa: E402

trk, per, mlb, plc = W.load()
T = [dict(r, e=(r["cp"] - r["m"]) if r["cp"] is not None else None) for r in trk if r["m"] >= 0.90]
A = lambda r: r["side"] == "Y" and r["m"] >= 0.95
Bf = lambda r: r["e"] is not None and r["e"] >= 0.03
out = {}
out["A_and_B"] = W.summ([r for r in T if A(r) and Bf(r)])
out["A_not_B"] = W.summ([r for r in T if A(r) and not Bf(r)])
out["B_not_A"] = W.summ([r for r in T if Bf(r) and not A(r)])
out["neither_90plus"] = W.summ([r for r in T if not A(r) and not Bf(r)])
for sd in ("Y", "N"):
    for lo_, hi_, bn in ((0.90, 0.95, "90-95"), (0.95, 1.01, "95+")):
        out["B/%s/%s" % (sd, bn)] = W.summ([r for r in T if Bf(r) and r["side"] == sd and lo_ <= r["m"] < hi_])
        out["all/%s/%s/ncaab_tail" % (sd, bn)] = W.summ([r for r in T if r["sp"] == "ncaab" and r["cat"] == "TAIL" and r["side"] == sd and lo_ <= r["m"] < hi_])
        out["all/%s/%s/nba_nhl_props" % (sd, bn)] = W.summ([r for r in T if r["cat"] in ("FLOOR", "CEIL") and r["side"] == sd and lo_ <= r["m"] < hi_])
# game-clustered SE for cell A
rows = [r for r in T if A(r)]
c = W.cell(rows, lambda r: r["y"] - r["m"], key="g")
out["A_game_clustered"] = {"n": c["n"], "games": c["cl"], "gap_pp": round(100 * c["mu"], 2), "se_pp": round(100 * c["se"], 2), "z": c["z"]}
rows = [r for r in T if Bf(r)]
c = W.cell(rows, lambda r: r["y"] - r["m"], key="g")
out["B_game_clustered"] = {"n": c["n"], "games": c["cl"], "gap_pp": round(100 * c["mu"], 2), "se_pp": round(100 * c["se"], 2), "z": c["z"]}
# one leg per game (highest mid) for cell A: removes ladder duplication
best = {}
for r in [r for r in T if A(r)]:
    k = (r["g"], r["cls"])
    if k not in best or r["m"] > best[k]["m"]:
        best[k] = r
out["A_one_per_game_class"] = W.summ(list(best.values()))
# by quote width for cell A
bw = defaultdict(list)
for r in [r for r in T if A(r)]:
    bw[int(round(100 * r["w"]))].append(r)
for w in sorted(bw):
    out["A/width_%dc" % w] = W.summ(bw[w])
# 16-leg and 6-leg slates built only from cell A vs top-mid from everything else at 95c+
byd = defaultdict(list)
for r in T:
    if r["m"] >= 0.95:
        byd[r["d"]].append(r)
for n in (6, 16):
    res = {}
    for arm, pred in (("yes95", A), ("no95", lambda r: not A(r))):
        hits, slates, full = 0, 0, 0
        for d in sorted(byd):
            cnt = defaultdict(int)
            sel = []
            for r in sorted([r for r in byd[d] if pred(r)], key=lambda r: (-r["m"], r["l"])):
                if cnt[r["g"]] >= 1:
                    continue
                cnt[r["g"]] += 1
                sel.append(r)
                if len(sel) == n:
                    break
            if len(sel) < n:
                continue
            slates += 1
            h = sum(r["y"] for r in sel)
            hits += h
            full += int(h == n)
        res[arm] = {"slates": slates, "leg_hit_pct": round(100.0 * hits / max(1, n * slates), 2), "all_hit_slates": full}
    out["slate_n%d_one_per_game" % n] = res
with open(W.R + "/CLA-960_scripts/wf_f3_results.json", "w") as f:
    json.dump(out, f, indent=1)
for k, v in out.items():
    print(k, json.dumps(v))
