#!/usr/bin/env python3
"""CLA-667: live/sharp-market tests of the repo-derived ideas (research only).

Inputs (read-only, all derived JSONL, all starts on or before 2026-12-26):
  CLA-638_scripts/q_slim.jsonl  every pre-tip forward-tracker quote
  CLA-638_scripts/j638.jsonl    graded leg panel (y = leg hit)
  CLA-638_scripts/dk_join.jsonl DraftKings open/close total joined to legs
No database, no network, no Dec 27+ outcome.

Tests
  T1  honest "dropping odds" (oddsquant-football-clv-sample recipe, moved to our
      sports): steam known at decision time D = tip - 180 min, priced at mid(D).
  T2  look-ahead twin (sports-quant leak lesson): same selection but the steam
      signal uses quotes after D while the price stays mid(D). Then the honest
      placement version: signal and price both at the last pre-tip quote.
  T3  two-sharp-source consensus (sports-quant "top-3 agree" moved to sharp
      sources): Kalshi drift direction x DraftKings total move direction.
  T4  walk-forward cell offsets for T1/T2 signals (Brier vs plain mid).
  T5  Dabble 16 replay: static screen at D vs a re-quote gate at placement.
  CAL reliability of mid(D) and mid(last) on 85c+ legs.
"""
import json, math, os, sys
from collections import defaultdict
from datetime import datetime

R = "/workspace/master-betting/research/claude_architect/reports"
S638 = os.path.join(R, "CLA-638_scripts")
OUT = os.path.join(R, "CLA-667_scripts")

def ts(s):
    return datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S").timestamp()

def tight(a, b):
    return a is not None and b is not None and b >= 0.30 and (a - b) <= 0.0501 and 0.0 < a < 1.0

def mid(a, b):
    return (a + b) / 2.0

# ---------- load ----------
panel = {}
with open(os.path.join(S638, "j638.jsonl")) as f:
    for line in f:
        r = json.loads(line)
        panel[r["l"]] = r

quotes = defaultdict(list)
with open(os.path.join(S638, "q_slim.jsonl")) as f:
    for line in f:
        q = json.loads(line)
        if q["l"] in panel and q.get("a") is not None:
            quotes[q["l"]].append(q)

def last_before(qs, cutoff):
    best = None
    for q in qs:
        if q["_t"] <= cutoff:
            best = q
        else:
            break
    return best

rows = []
for l, qs in quotes.items():
    p = panel[l]
    tip = ts(qs[0]["tip"])
    for q in qs:
        q["_t"] = ts(q["t"])
    qs.sort(key=lambda q: q["_t"])
    qD = last_before(qs, tip - 180 * 60)
    qD6 = last_before(qs, tip - 360 * 60)
    qP = qs[-1]
    if qD is None or not tight(qD["a"], qD.get("b")):
        continue
    row = {
        "l": l, "d": p["d"], "sp": p["sp"], "se": p["se"], "sd": p["sd"], "g": p["g"], "y": p["y"],
        "aD": qD["a"], "mD": mid(qD["a"], qD["b"]), "ldD": round((tip - qD["_t"]) / 60),
        "mD6": mid(qD6["a"], qD6["b"]) if (qD6 is not None and tight(qD6["a"], qD6.get("b"))) else None,
        "aP": qP["a"], "mP": mid(qP["a"], qP["b"]) if tight(qP["a"], qP.get("b")) else None,
        "ldP": round((tip - qP["_t"]) / 60),
        "injD": qD.get("inj"), "injP": qP.get("inj"),
        "nq_after_D": sum(1 for q in qs if q["_t"] > qD["_t"]),
    }
    rows.append(row)

def cls(x):
    if x is None:
        return "NA"
    c = round(x * 100)
    return "UP2" if c >= 2 else ("DN2" if c <= -2 else "FLAT")

for r in rows:
    r["s_h"] = None if r["mD6"] is None else r["mD"] - r["mD6"]      # known at D
    r["s_L"] = None if r["mP"] is None else r["mP"] - r["mD"]        # known only at P
    r["c_h"] = cls(r["s_h"])
    r["c_L"] = cls(r["s_L"])

with open(os.path.join(OUT, "legs667.jsonl"), "w") as f:
    for r in rows:
        f.write(json.dumps(r) + "\n")

# ---------- stats ----------
def st(legs, pf):
    legs = [x for x in legs if pf(x) is not None]
    n = len(legs)
    if n == 0:
        return {"n": 0}
    h = sum(x["y"] for x in legs) / n
    pm = sum(pf(x) for x in legs) / n
    g = defaultdict(float)
    for x in legs:
        g[x["g"]] += x["y"] - pf(x) - (h - pm)
    se = math.sqrt(sum(v * v for v in g.values())) / n
    br = sum((x["y"] - pf(x)) ** 2 for x in legs) / n
    return {"n": n, "games": len(g), "hit": round(h, 4), "p": round(pm, 4),
            "gap_pp": round((h - pm) * 100, 2), "z": (round((h - pm) / se, 2) if se > 0 else None),
            "brier": round(br, 5)}

BAND = lambda r, k="mD": r[k] is not None and 0.85 <= r[k] <= 0.97
SPORTS = ["nba", "nhl", "ncaab"]
res = {}

# T1 honest: signal at D (s_h), price at D
t1 = {}
for sp in SPORTS + ["all"]:
    sel = [r for r in rows if BAND(r) and (sp == "all" or r["sp"] == sp) and r["c_h"] != "NA"]
    t1[sp] = {c: {"vs_midD": st([r for r in sel if r["c_h"] == c], lambda x: x["mD"]),
                  "vs_askD": st([r for r in sel if r["c_h"] == c], lambda x: x["aD"])}
              for c in ["UP2", "FLAT", "DN2"]}
res["T1_honest_steam_at_D"] = t1

# T2 leak: signal after D (s_L), price at D  -> look-ahead
# T2b honest placement: signal s_L, price at P
t2 = {}
for sp in SPORTS + ["all"]:
    sel = [r for r in rows if BAND(r) and (sp == "all" or r["sp"] == sp) and r["c_L"] != "NA"]
    t2[sp] = {c: {"leak_price_midD": st([r for r in sel if r["c_L"] == c], lambda x: x["mD"]),
                  "honest_price_midP": st([r for r in sel if r["c_L"] == c], lambda x: x["mP"])}
              for c in ["UP2", "FLAT", "DN2"]}
res["T2_leak_vs_honest"] = t2

# T3 consensus of two sharp sources (Kalshi drift x DK total move), last mid price
dk = []
with open(os.path.join(S638, "dk_join.jsonl")) as f:
    for line in f:
        r = json.loads(line)
        if r.get("midE") is None or r.get("mid") is None or not (0.85 <= r["mid"] <= 0.97):
            continue
        if r.get("qc") != "TIGHT":
            continue
        kd = cls(r["mid"] - r["midE"])
        k = "UP2" if kd == "UP2" else ("DN2" if kd == "DN2" else "FLAT")
        dkd = {"FOR": "UP", "AGAINST": "DN", "FLAT": "FLAT"}[r["dk"]]
        if k == "UP2" and dkd == "UP":
            agree = "BOTH_FOR"
        elif k == "DN2" and dkd == "DN":
            agree = "BOTH_AGAINST"
        elif (k == "UP2" and dkd == "DN") or (k == "DN2" and dkd == "UP"):
            agree = "SPLIT"
        elif k == "FLAT" and dkd == "FLAT":
            agree = "BOTH_FLAT"
        else:
            agree = "ONE_MOVED"
        r["agree"] = agree
        dk.append(r)
t3 = {}
for sp in ["nba", "ncaab", "all"]:
    sel = [r for r in dk if sp == "all" or r["sp"] == sp]
    t3[sp] = {a: st([r for r in sel if r["agree"] == a], lambda x: x["mid"])
              for a in ["BOTH_FOR", "BOTH_AGAINST", "SPLIT", "ONE_MOVED", "BOTH_FLAT"]}
res["T3_two_source_consensus_lastmid"] = t3

# T4 walk-forward offsets per sport x class
def wf(sig_key, price_key, label):
    sel = [r for r in rows if BAND(r) and r[price_key] is not None and r[sig_key] != "NA"]
    dates = sorted(set(r["d"] for r in sel))
    out = {}
    for sp in SPORTS:
        S = [r for r in sel if r["sp"] == sp]
        diffs = defaultdict(float)
        n_te = 0
        for i, d in enumerate(dates):
            if i < 5:
                continue
            tr = [r for r in S if r["d"] < d]
            te = [r for r in S if r["d"] == d]
            if not te:
                continue
            acc = defaultdict(lambda: [0.0, 0])
            for r in tr:
                acc[r[sig_key]][0] += r["y"] - r[price_key]
                acc[r[sig_key]][1] += 1
            for r in te:
                s, n = acc[r[sig_key]]
                off = s / (n + 200)
                p0 = r[price_key]
                p1 = min(0.99, max(0.01, p0 + off))
                diffs[d] += (r["y"] - p1) ** 2 - (r["y"] - p0) ** 2
                n_te += 1
        vals = list(diffs.values())
        k = len(vals)
        if k < 3:
            out[sp] = {"n_test": n_te, "dates": k}
            continue
        mu = sum(vals) / k
        sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / (k - 1))
        out[sp] = {"n_test": n_te, "dates": k, "brier_change_total": round(sum(vals), 4),
                   "brier_change_per_leg": round(sum(vals) / n_te, 6),
                   "t_dates": (round(mu / (sd / math.sqrt(k)), 2) if sd > 0 else None)}
    return {label: out}

res["T4_walkforward"] = {}
res["T4_walkforward"].update(wf("c_h", "mD", "honest_signal_at_D_price_midD"))
res["T4_walkforward"].update(wf("c_L", "mD", "LEAK_signal_after_D_price_midD"))
res["T4_walkforward"].update(wf("c_L", "mP", "honest_signal_at_P_price_midP"))

# T5 Dabble 16: per date, best leg per game by mid(D) in [0.80,0.97], top 16 by mid(D).
#   static: keep all 16 as screened at D.
#   gate:   at P, drop legs whose s_L <= -2c or whose last book is not tight; refill from
#           the next-ranked legs that pass the same check (ranked by mP). NBA+NHL only
#           (NCAAB stays out of live tickets; reported separately).
def dabble(sports):
    out = []
    for d in sorted(set(r["d"] for r in rows)):
        cand = [r for r in rows if r["d"] == d and r["sp"] in sports and 0.80 <= r["mD"] <= 0.97]
        best = {}
        for r in sorted(cand, key=lambda x: -x["mD"]):
            best.setdefault(r["g"], r)
        ranked = sorted(best.values(), key=lambda x: -x["mD"])
        if len(ranked) < 16:
            continue
        static = ranked[:16]
        ok = lambda r: r["mP"] is not None and r["s_L"] is not None and r["s_L"] > -0.015
        # gate: per game re-pick the best passing leg at P
        bestP = {}
        for r in sorted([c for c in cand if ok(c) and 0.80 <= c["mP"] <= 0.97], key=lambda x: -x["mP"]):
            bestP.setdefault(r["g"], r)
        gate = sorted(bestP.values(), key=lambda x: -x["mP"])[:16]
        if len(gate) < 16:
            continue
        out.append({"d": d, "static_hits": sum(r["y"] for r in static),
                    "static_exp": round(sum(r["mD"] for r in static), 2),
                    "gate_hits": sum(r["y"] for r in gate),
                    "gate_exp": round(sum(r["mP"] for r in gate), 2),
                    "static_perfect": int(all(r["y"] for r in static)),
                    "gate_perfect": int(all(r["y"] for r in gate)),
                    "n_swapped": len(set(r["l"] for r in static) - set(r["l"] for r in gate))})
    if not out:
        return {"slates": 0}
    k = len(out)
    dif = [o["gate_hits"] - o["static_hits"] for o in out]
    mu = sum(dif) / k
    sd = math.sqrt(sum((v - mu) ** 2 for v in dif) / (k - 1)) if k > 1 else 0
    return {"slates": k, "static_mean_hits": round(sum(o["static_hits"] for o in out) / k, 2),
            "static_mean_exp": round(sum(o["static_exp"] for o in out) / k, 2),
            "gate_mean_hits": round(sum(o["gate_hits"] for o in out) / k, 2),
            "gate_mean_exp": round(sum(o["gate_exp"] for o in out) / k, 2),
            "paired_t": (round(mu / (sd / math.sqrt(k)), 2) if sd > 0 else None),
            "static_perfect": sum(o["static_perfect"] for o in out),
            "gate_perfect": sum(o["gate_perfect"] for o in out),
            "mean_swapped": round(sum(o["n_swapped"] for o in out) / k, 2), "per_slate": out}

res["T5_dabble16"] = {"nba_nhl": dabble({"nba", "nhl"}), "nba_nhl_ncaab_research": dabble({"nba", "nhl", "ncaab"})}

# CAL reliability bins
def rel(pk):
    out = {}
    for sp in SPORTS:
        S = [r for r in rows if r["sp"] == sp and r[pk] is not None and 0.85 <= r[pk] <= 0.99]
        bins = {}
        for lo, hi in [(0.85, 0.90), (0.90, 0.93), (0.93, 0.96), (0.96, 0.991)]:
            b = [r for r in S if lo <= r[pk] < hi]
            bins[f"{lo:.2f}-{hi:.2f}"] = st(b, lambda x, pk=pk: x[pk])
        out[sp] = bins
    return out
res["CAL_midD"] = rel("mD")
res["CAL_midP"] = rel("mP")

# timing: quotes after D and injury label changes in band
inj = defaultdict(lambda: [0, 0])
for r in rows:
    if BAND(r) and r["sp"] != "ncaab":
        ch = (r["injD"] or "") != (r["injP"] or "")
        inj[(r["sp"], ch)][0] += 1
        inj[(r["sp"], ch)][1] += r["y"]
res["news_label_change_counts"] = {f"{k[0]}|changed={k[1]}": {"n": v[0], "hits": v[1]} for k, v in inj.items()}
res["panel"] = {"legs": len(rows), "band_85_97_at_D": sum(1 for r in rows if BAND(r)),
                "with_D6": sum(1 for r in rows if r["mD6"] is not None),
                "with_tight_P": sum(1 for r in rows if r["mP"] is not None),
                "dates": sorted(set(r["d"] for r in rows))[0] + " to " + sorted(set(r["d"] for r in rows))[-1],
                "by_sport": {sp: sum(1 for r in rows if r["sp"] == sp) for sp in SPORTS}}

with open(os.path.join(OUT, "results667.json"), "w") as f:
    json.dump(res, f, indent=1)
print(json.dumps({k: v for k, v in res.items() if k != "T5_dabble16"}, indent=None)[:200])
print("ok")
