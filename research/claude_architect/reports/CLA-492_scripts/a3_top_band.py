#!/usr/bin/env python3
"""CLA-492 pass 3 (research only): top-band calibration in the tracker universe (non-NCAAB, tight),
walk-forward check of a Dabble mid cap, the CLA-453 shadow F2 empty-book rows, and observed
Protected YES 96c+ supply per slate from placed legs. Usage: a3_top_band.py <reports_dir> <out_json>
"""
import json, math, sys, collections

R = sys.argv[1]
OUT = sys.argv[2]
HOLD = "2026-12-26"


def load(p):
    with open(p) as f:
        return [json.loads(x) for x in f if x.strip()]


panel = load(R + "/CLA-264_scripts/panel_cls.jsonl")
legs = load(R + "/CLA-453_scripts/legs453.jsonl")
shadow = load(R + "/CLA-453_scripts/shadow_cla453_dec26.jsonl")
assert max(r["d"] for r in panel) <= HOLD and max(r["d"] for r in legs) <= HOLD
out = {}


def st(rows, pf, gk="g"):
    n = len(rows)
    if not n:
        return {"n": 0}
    hit = sum(r["y"] for r in rows) / n
    pr = sum(pf(r) for r in rows) / n
    cs = collections.defaultdict(float)
    for r in rows:
        cs[r[gk]] += r["y"] - pf(r)
    k = len(cs)
    var = sum(v * v for v in cs.values()) / n / n * (k / (k - 1) if k > 1 else 1)
    se = math.sqrt(var) if var > 0 else 0
    return {"n": n, "games": k, "hit": round(100 * hit, 1), "price": round(100 * pr, 1), "gap_pp": round(100 * (hit - pr), 1),
            "z": round((hit - pr) / se, 2) if se else None, "brier": round(sum((r["y"] - pf(r)) ** 2 for r in rows) / n, 4)}


nn = [r for r in panel if r["qc"] == "TIGHT" and "NCAAMB" not in r["se"]]
MID = lambda r: r["mid"]
A = {}
for lo, hi in ((0.90, 0.93), (0.93, 0.95), (0.95, 0.97), (0.97, 0.99), (0.99, 1.01)):
    for sd in ("yes", "no"):
        v = [r for r in nn if lo <= r["mid"] < hi and r["sd"] == sd]
        A["%s_%.2f_%.2f" % (sd, lo, hi)] = st(v, MID)
    v = [r for r in nn if lo <= r["mid"] < hi]
    A["all_%.2f_%.2f" % (lo, hi)] = st(v, MID)
out["A_universe_top_band"] = A
# by series inside 0.97+
s97 = collections.defaultdict(list)
for r in nn:
    if r["mid"] >= 0.97:
        s97[r["se"] + "|" + r["sd"]].append(r)
out["A2_universe_97plus_by_series"] = {k: st(v, MID) for k, v in sorted(s97.items())}

# walk-forward: before each date, is the 0.97+ band below mid on earlier dates (n>=200, gap<-1pp)?
days = sorted(set(r["d"] for r in nn))
wf = []
for d in days:
    tr = [r for r in nn if r["d"] < d and r["mid"] >= 0.97]
    te = [r for r in nn if r["d"] == d and r["mid"] >= 0.97]
    if len(tr) < 200 or not te:
        continue
    s = st(tr, MID)
    active = s["gap_pp"] <= -1.0
    wf.append({"d": d, "train_n": s["n"], "train_gap": s["gap_pp"], "active": active,
               "test_n": len(te), "test_hit": sum(r["y"] for r in te), "test_mid_sum": round(sum(r["mid"] for r in te), 2)})
act = [x for x in wf if x["active"]]
tn = sum(x["test_n"] for x in act); th = sum(x["test_hit"] for x in act); tm = sum(x["test_mid_sum"] for x in act)
out["B_walkforward_97plus"] = {"rows": wf, "active_test_n": tn, "active_test_hit": th, "active_test_mid_sum": round(tm, 2),
                               "active_gap_pp": round(100 * (th - tm) / tn, 2) if tn else None}

# shadow F2 rows with bid < 0.30 (empty-book mid trap)
eb = [r for r in shadow if r["flags"]["F2_floor_breach_mid"] and r.get("bid") is not None and r["bid"] < 0.30]
out["C_shadow_F2_empty_book_rows"] = [{k: r[k] for k in ("ticket_tag", "ticker", "side", "ask", "bid", "mid", "model_p", "p_leg", "y")} for r in eb]

# observed Protected YES 96c+ supply on placed legs, per slate (lower bound on availability)
legs.sort(key=lambda r: (r["ts"] or "", r["ticket"]))
seen = {}
for r in legs:
    k = r["tk"] + "|" + r["sd"]
    if k not in seen:
        seen[k] = r
P = collections.defaultdict(list)
for r in seen.values():
    if r["se"].endswith("PROT") and r["sd"] == "yes" and r["a"] is not None and r["a"] >= 0.96:
        P[r["d"]].append(r)
out["D_placed_prot96_supply"] = {d: {"legs": len(v), "hit": sum(r["y"] for r in v), "mult_ask": round(math.exp(sum(-math.log(r["a"]) for r in v)), 2)} for d, v in sorted(P.items())}

json.dump(out, open(OUT, "w"), indent=1)
print("ok")
