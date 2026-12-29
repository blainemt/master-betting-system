#!/usr/bin/env python3
"""CLA-713 pass 3: pooled MOVED cell (|steam| >= 2c over the 90 min before placement) on
valid placed books, its walk-forward stability, crossing-the-floor selection check, and a
ticket attribution variant that treats unknown phase as NOT_EVALUATED (research only)."""
import json, math, os, sys
from collections import defaultdict

OUT = "/workspace/master-betting/research/claude_architect/reports/CLA-713_scripts"
sys.path.insert(0, OUT)
from cla713_live_gate_v2 import standing_flags  # noqa: E402


def st(rows):
    n = len(rows)
    if not n:
        return {"n": 0}
    e = [r["y"] - r["p"] for r in rows]
    cl = defaultdict(float)
    for r, x in zip(rows, e):
        cl[r["g"]] += x
    v = sum(x * x for x in cl.values())
    return {"n": n, "g": len(cl), "hit": round(100 * sum(r["y"] for r in rows) / n, 2),
            "p": round(100 * sum(r["p"] for r in rows) / n, 2), "gap": round(100 * sum(e) / n, 2),
            "z": round(sum(e) / math.sqrt(v), 2) if v > 0 else None, "brier": round(sum(x * x for x in e) / n, 4)}


rows = [json.loads(l) for l in open(os.path.join(OUT, "shadow_cla713_placed_legs.jsonl"))]
seen, ul = set(), []
for x in rows:
    k = (x["leg"], x["ts"][:16])
    if k in seen or x["p_use"] is None:
        continue
    seen.add(k)
    ul.append(dict(x, p=x["p_use"], g=x["game"]))
valid = [x for x in ul if x["bid"] is not None and x["bid"] >= 0.30 and x["width"] <= 0.0801 and x["steam_c"] is not None]
res = {}
mv = [x for x in valid if abs(x["steam_c"]) >= 2]
fl = [x for x in valid if abs(x["steam_c"]) < 2]
res["moved"] = st(mv)
res["flat"] = st(fl)
res["moved_by_date"] = {}
by = defaultdict(list)
for x in mv:
    by[x["d"]].append(x)
res["moved_by_date"] = {d: st(v) for d, v in sorted(by.items())}
# chronological walk-forward: offset learned from earlier dates' MOVED legs (shrink n+200), applied next date
dates = sorted({x["d"] for x in valid})
acc = [0.0, 0]
dlt = []
for d in dates:
    day = [x for x in mv if x["d"] == d]
    if acc[1] >= 50 and day:
        off = acc[0] / (acc[1] + 200)
        ch = [(x["y"] - min(0.995, max(0.005, x["p"] + off))) ** 2 - (x["y"] - x["p"]) ** 2 for x in day]
        dlt.append(sum(ch) / len(ch))
    for x in day:
        acc[0] += x["y"] - x["p"]
        acc[1] += 1
k = len(dlt)
m = sum(dlt) / k if k else None
sd = math.sqrt(sum((v - m) ** 2 for v in dlt) / (k - 1)) if k > 1 else None
res["moved_walkforward"] = {"test_dates": k, "mean_brier_change": round(m, 5) if m is not None else None,
                            "t_dates": round(m / sd * math.sqrt(k), 2) if sd else None}
# crossing-the-floor selection: moved UP and screen mid below the ticket floor proxy (0.85) -> crossed into band
cross = [x for x in valid if x["steam_c"] >= 2 and x["mid_screen"] < 0.85 <= x["p"]]
nocross_up = [x for x in valid if x["steam_c"] >= 2 and not (x["mid_screen"] < 0.85 <= x["p"])]
res["up_crossed_085"] = st(cross)
res["up_not_crossed"] = st(nocross_up)
# by family among moved
fam = defaultdict(list)
for x in mv:
    fam[x["cls"]].append(x)
res["moved_by_cls"] = {k: st(v) for k, v in sorted(fam.items())}
spc = defaultdict(list)
for x in mv:
    spc[x["sport_raw"]].append(x)
res["moved_by_sport"] = {k: st(v) for k, v in sorted(spc.items())}

# attribution variant: G4 unknown -> not evaluated (kept); PROT floor at 0.955 mid; everything else as v2
T = defaultdict(list)
for x in rows:
    T[x["ticket"]].append(x)


def removed(l):
    sport = "excluded" if l["sport_raw"] == "ncaab" else l["sport"]
    if standing_flags(l["family"], sport, tail_cert=True, line=1e9, series=l["series"]):
        return "STANDING"
    f = l["flags"]
    if "G4_IN_PLAY" in f:
        return "IN_PLAY"
    if any(z in f for z in ("G3_NO_TWO_SIDED_BOOK", "G3_EMPTY_BOOK", "G3_WIDE_OVER_8C")):
        return "BOOK"
    if "FLOOR_FAIL_AT_SUBMIT_MID" in f:
        return "FLOOR"
    if l["steam_c"] is not None and abs(l["steam_c"]) >= 2:
        return "MOVED_S713"
    return None


out = {"tickets": len(T), "rescue_by_first_reason": defaultdict(int), "rescued": 0, "rescued_kept_ge3": 0,
       "kept_sizes": []}
for tid, legs in T.items():
    rr = [removed(l) for l in legs]
    kept = sum(1 for r in rr if r is None)
    out["kept_sizes"].append(kept)
    miss_r = [r for l, r in zip(legs, rr) if l["y"] == 0]
    if miss_r and all(r is not None for r in miss_r):
        out["rescued"] += 1
        if kept >= 3:
            out["rescued_kept_ge3"] += 1
# leg-level: misses by reason
mr = defaultdict(lambda: [0, 0, 0.0])
for l in rows:
    r = removed(l) or "KEPT"
    mr[r][0] += 1
    mr[r][1] += int(l["y"] == 0)
    if l["p_use"] is not None:
        mr[r][2] += 1 - l["p_use"]
out["legs_by_reason"] = {k: {"legs": v[0], "misses": v[1], "exp_miss_at_mid": round(v[2], 1)} for k, v in sorted(mr.items())}
ks = sorted(out["kept_sizes"])
out["kept_median"] = ks[len(ks) // 2]
out["kept_ge3_tickets"] = sum(1 for k in ks if k >= 3)
del out["kept_sizes"]
out["rescue_by_first_reason"] = dict(out["rescue_by_first_reason"])
res["attribution_phase_not_evaluated"] = out
json.dump(res, open(os.path.join(OUT, "results713_pass3.json"), "w"), indent=1)
print(json.dumps({k: v for k, v in res.items() if k != "moved_by_date"}))
