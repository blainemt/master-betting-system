#!/usr/bin/env python3
"""CLA-395 part 2: player NO-ceiling trap screen (S2') and slate capacity under rule variants.

Inputs: CLA-359_scripts/placed_legs_d26.jsonl (all rows dated < 2026-12-27).
Output: CLA-395_scripts/results2.json
Run:    python3 -I research/claude_architect/reports/CLA-395_scripts/analysis2.py
"""
import json
import math
import os
import re
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
REP = os.path.dirname(HERE)
CORE = {"nba", "nfl", "nhl", "cfb", "mlb"}
OUT = {}
P = [json.loads(x) for x in open(os.path.join(REP, "CLA-359_scripts", "placed_legs_d26.jsonl"))]
assert max(r["date"] for r in P) < "2026-12-27"


def fam(s):
    if "PROT" in s:
        return "prot"
    if re.search(r"TOTAL|SPREAD|GAME|WINMARGIN", s):
        return "line"
    return "prop"


def kind(s):
    if "TEAMTOTAL" in s:
        return "TT"
    if "TOTAL" in s:
        return "TOT"
    if "SPREAD" in s or "WINMARGIN" in s:
        return "SPR"
    if s.endswith("GAME"):
        return "ML"
    return None


def st(rows):
    n = len(rows)
    if not n:
        return {"n": 0}
    y = sum(r["y"] for r in rows)
    a = sum(r["ask"] for r in rows)
    out = {"n": n, "games": len({r["gm"] for r in rows}), "hit": round(100 * y / n, 1),
           "ask": round(100 * a / n, 1), "gap": round(100 * (y - a) / n, 2)}
    for ck, nm in (("gm", "se_game"), ("date", "se_date")):
        g = defaultdict(float)
        for r in rows:
            g[r[ck]] += r["y"] - r["ask"]
        k = len(g)
        out[nm] = round(100 * math.sqrt(k / (k - 1) * sum(v * v for v in g.values())) / n, 2) if k > 1 else None
    return out


L = []
for r in P:
    if r["ask"] is None or not (0.80 <= r["ask"] <= 0.99) or r["date"] < "2026-11-01" or r["sport"] not in CORE:
        continue
    r = dict(r, f=fam(r["series"]), k=kind(r["series"]), pl=(r["t"].split("-")[2] if len(r["t"].split("-")) > 2 else None),
             period=bool(re.search(r"1H|1Q|2H|1P", r["series"])))
    L.append(r)

# 1. Player NO ceilings by series, train (<= Dec 19) / test (Dec 20-26), 85-98c only
no = [r for r in L if r["f"] == "prop" and r["side"] == "no" and 0.85 <= r["ask"] < 0.98]
tab = {}
for s in sorted({r["series"] for r in no}):
    sub = [r for r in no if r["series"] == s]
    if len(sub) < 20:
        continue
    tab[s] = {"all": st(sub), "train": st([r for r in sub if r["date"] < "2026-12-20"]),
              "test": st([r for r in sub if r["date"] >= "2026-12-20"])}
OUT["S2_no_ceiling_by_series_85_98"] = tab
OUT["S2_no_ceiling_85_98_all"] = st(no)
OUT["S2_no_ceiling_85_98_ex_traps"] = st([r for r in no if r["series"] not in ("KXNFLRSHYDS", "KXNFLTD")])
OUT["S2_no_ceiling_traps"] = st([r for r in no if r["series"] in ("KXNFLRSHYDS", "KXNFLTD")])
OUT["S2_no_ceiling_98p"] = st([r for r in L if r["f"] == "prop" and r["side"] == "no" and r["ask"] >= 0.98])
OUT["S2_no_ceiling_80_85"] = st([r for r in L if r["f"] == "prop" and r["side"] == "no" and r["ask"] < 0.85])

# 2. Walk-forward trap screen: a series is a trap on date D if its NO 85-98c legs on dates < D have
#    n >= 40 and shrunk gap (sum(y-ask)/(n+100)) <= -2.5 pts. Score flagged vs unflagged legs on D.
dates = sorted({r["date"] for r in no})
fl, uf, log = [], [], []
for D in dates:
    hist = [r for r in no if r["date"] < D]
    by = defaultdict(list)
    for r in hist:
        by[r["series"]].append(r)
    traps = {s for s, v in by.items() if len(v) >= 40 and 100 * sum(x["y"] - x["ask"] for x in v) / (len(v) + 100) <= -2.5}
    today = [r for r in no if r["date"] == D]
    fl += [r for r in today if r["series"] in traps]
    uf += [r for r in today if r["series"] not in traps]
    if traps:
        log.append({"date": D, "traps": sorted(traps)})
OUT["S2_wf_trap_screen"] = {"flagged": st(fl), "unflagged": st(uf), "trap_sets": log[-6:],
                            "rule": "n>=40 prior legs and shrunk gap <= -2.5 pts (prior 100 legs at 0)"}

# 3. Same-team NHL points NO pairs (CLA-385 one-per-team cap) on placed legs
nhl = [r for r in no if r["series"] == "KXNHLPTS"]
byteam = defaultdict(list)
for r in nhl:
    team = re.match(r"[A-Z]+?(?=[A-Z][A-Z]+\d*$)|^[A-Z]{2,3}", r["pl"] or "")
    byteam[(r["gm"], (r["pl"] or "")[:3])].append(r)
pairs = jm = 0
exp = 0.0
for v in byteam.values():
    for i in range(len(v)):
        for j in range(i + 1, len(v)):
            pairs += 1
            jm += (v[i]["y"] == 0 and v[j]["y"] == 0)
            exp += (1 - v[i]["ask"]) * (1 - v[j]["ask"])
OUT["S2_nhl_pts_no_same_team3"] = {"pairs": pairs, "joint_misses": jm, "expected_indep": round(exp, 1),
                                   "note": "team = first 3 letters of player code (approximate for 2-letter codes)"}

# 4. Slate capacity (upper bound) from placed-leg supply per date, Dec 20-26.
#    Admitted set under a variant; per game keep up to CAP legs with the largest ln(1/ask), 1 per entity
#    (player code, or line kind x side). Capacity C = sum ln(1/ask). Fair map from CLA-377: 100x posted
#    needs fair 140x, 250x -> 400x, 500x -> 1000x, 1000x -> 3000x; build rule L1: C >= ln(fair) + 0.5.
FAIR = {100: 140, 250: 400, 500: 1000, 1000: 3000}


def admit(r, variant):
    a = r["ask"]
    if r["period"]:
        return False
    if r["f"] == "prot":
        return r["side"] == "yes" and a >= 0.96
    if r["f"] == "prop":
        if r["side"] == "yes":
            return False                        # standard YES never (standing order)
        if variant == "strict":
            return False                        # CLA-359 S2 as written
        return 0.85 <= a < 0.98 and r["series"] not in ("KXNFLRSHYDS", "KXNFLTD")
    k = r["k"]
    if r["side"] == "no" and k == "SPR":
        return a >= 0.90
    if r["side"] == "no" and k == "TOT":
        return a >= (0.90 if variant != "s2_prime_totno85" else 0.85)
    if r["side"] == "no" and k == "TT":
        return a >= 0.90
    if r["side"] == "yes" and k == "TT":
        return a >= 0.85
    if r["side"] == "yes" and k == "TOT":
        return a >= 0.96
    if r["side"] == "yes" and k == "ML":
        return a >= 0.90
    return a >= 0.90


def ent(r):
    if r["f"] in ("prot", "prop"):
        return ("p", r["gm"], r["pl"])
    return ("l", r["gm"], r["k"], r["side"])


cap_out = {}
for variant in ("strict", "s2_prime", "s2_prime_totno85"):
    for CAP in (1, 2, 3):
        rows = []
        for D in sorted({r["date"] for r in L if r["date"] >= "2026-12-20"}):
            pool = [r for r in L if r["date"] == D and admit(r, variant)]
            bygame = defaultdict(list)
            for r in pool:
                bygame[r["gm"]].append(r)
            C = 0.0
            nl = 0
            hits = 0
            for g, v in bygame.items():
                seen = set()
                k = 0
                for r in sorted(v, key=lambda x: x["ask"]):
                    e = ent(r)
                    if e in seen or k >= CAP:
                        continue
                    seen.add(e)
                    k += 1
                    C += -math.log(r["ask"])
                    nl += 1
            rows.append({"date": D, "games": len(bygame), "legs": nl, "lnC": round(C, 2), "fairx": round(math.exp(C), 1),
                         "buildable": [m for m, f in FAIR.items() if C >= math.log(f) + 0.5]})
        cap_out[f"{variant}|cap{CAP}"] = rows
OUT["capacity_dec20_26"] = cap_out

with open(os.path.join(HERE, "results2.json"), "w") as fh:
    json.dump(OUT, fh, indent=1)
print("ok")
