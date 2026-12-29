#!/usr/bin/env python3
"""CLA-405 FT7: are placed YES-floor misses a selection effect or a market regime?

Joins every placed YES player-prop leg (protected and standard, deduplicated by market) to the
unselected as-of standard quote of the same event (CLA-356 asof_slim: priced 30 min before the
slate's first tip). Compares outcome with (a) the placed ask and (b) the as-of standard mid.
Slates before 2026-12-27 only. Also scores the whole as-of YES pool on the same slates.

Run: python3 -I research/claude_architect/reports/CLA-405_scripts/ft7_prot_selection.py
"""
import json, math, os, collections

HERE = os.path.dirname(os.path.abspath(__file__))
REP = os.path.dirname(HERE)
SEAL = "2026-12-27"


def load(p):
    return [json.loads(l) for l in open(p) if l.strip()]


def cell(rows, pk):
    n = len(rows)
    if not n:
        return {"n": 0}
    g = collections.defaultdict(float)
    for r in rows:
        g[r["g"]] += r["y"] - r[pk]
    gap = sum(r["y"] - r[pk] for r in rows) / n
    se = math.sqrt(sum(v * v for v in g.values())) / n
    return {"n": n, "games": len(g), "hit": round(sum(r["y"] for r in rows) / n, 4),
            "anchor": round(sum(r[pk] for r in rows) / n, 4), "gap_pp": round(100 * gap, 2),
            "se_pp": round(100 * se, 2), "t": round(gap / se, 2) if se else None}


asof = {}
pool_yes = collections.defaultdict(list)
for r in load(os.path.join(REP, "CLA-356_scripts", "asof_slim.jsonl")):
    if r.get("y") is None or r["d"] >= SEAL:
        continue
    if r["cl"] == "B_STD_YES":
        asof[r["t"]] = r
        pool_yes[r["d"]].append(r)

placed = {}
for r in load(os.path.join(REP, "CLA-305_scripts", "ticket_legs_rung.jsonl")):
    if r.get("y") is None or r.get("a") is None or r["ld"] >= SEAL:
        continue
    if not (r.get("prop") and r["s"] == "yes" and r["sp"] == "nba"):
        continue
    k = r["m"]
    placed.setdefault(k, dict(r, asks=[]))["asks"].append(r["a"])

rows = []
for m, r in placed.items():
    ser, rest = m.split("-", 1)
    std = ser.replace("PROT", "") + "-" + rest
    a = asof.get(std)
    ask = sum(r["asks"]) / len(r["asks"])
    row = {"m": m, "d": r["ld"], "g": rest.split("-")[0], "y": r["y"], "prot": bool(r.get("prot")),
           "ask": ask, "joined": a is not None}
    if a:
        row.update({"asof_mid": a["p"], "asof_ask": a["a"], "asof_qs": a["qs"], "asof_y": a["y"],
                    "drift": a["p"] - ask})
    rows.append(row)

out = []
for prot in (True, False):
    for lo, hi in ((0.85, 0.90), (0.90, 0.96), (0.96, 1.0)):
        sel = [x for x in rows if x["prot"] == prot and lo <= x["ask"] < hi]
        j = [x for x in sel if x["joined"] and x["asof_qs"] == "tight" and x["asof_y"] == x["y"]]
        slates = sorted({x["d"] for x in j})
        pool = [p for d in slates for p in pool_yes[d] if p["qs"] == "tight" and lo <= p["p"] < hi]
        out.append({"k": f"{'PROT' if prot else 'STD'}_YES|ask {lo:.2f}-{hi:.2f}", "placed_all": cell(sel, "ask"),
                    "joined_vs_ask": cell(j, "ask"), "joined_vs_asof_mid": cell(j, "asof_mid"),
                    "mean_drift_c": round(100 * sum(x["drift"] for x in j) / len(j), 2) if j else None,
                    "same_slates_unselected_pool_vs_mid": cell(pool, "p"), "slates": slates})
# selection vs pool on the identical slates, 85-96 combined, by fold
for prot in (True, False):
    for f, (a0, a1) in {"dev": ("0000", "2026-12-19"), "test": ("2026-12-20", "2026-12-26")}.items():
        j = [x for x in rows if x["prot"] == prot and 0.85 <= x["ask"] < 0.96 and x["joined"]
             and x["asof_qs"] == "tight" and a0 <= x["d"] <= a1 and x["asof_y"] == x["y"]]
        slates = sorted({x["d"] for x in j})
        pool = [p for d in slates for p in pool_yes[d] if p["qs"] == "tight" and 0.85 <= p["p"] < 0.96]
        out.append({"k": f"{'PROT' if prot else 'STD'}_YES|85-96|{f}", "joined_vs_asof_mid": cell(j, "asof_mid"),
                    "joined_vs_ask": cell(j, "ask"), "pool_vs_mid": cell(pool, "p"), "slates": len(slates)})
n_join = sum(1 for x in rows if x["joined"])
with open(os.path.join(HERE, "ft7_prot_selection.jsonl"), "w") as f:
    for o in out:
        f.write(json.dumps(o) + "\n")
print("placed NBA YES markets", len(rows), "joined to as-of", n_join,
      "outcome mismatches", sum(1 for x in rows if x["joined"] and x["asof_y"] != x["y"]))
for o in out:
    print(json.dumps({k: v for k, v in o.items() if k != "slates"}))
