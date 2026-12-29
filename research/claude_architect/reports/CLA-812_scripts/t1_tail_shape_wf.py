#!/usr/bin/env python3
"""CLA-812 T1: walk-forward tail shape for booster legs (totals and margins).

Compares, at strikes set from the CLOSE (the re-read line), three probability
models for a NO booster leg, all fitted on strictly earlier dates per
(sport, family):
  normal : Phi(cushion / sigma_wf)          (CLA-788 X2' model)
  ecdf   : share of prior residuals that would have left the NO leg a winner
  blend  : 0.5 * normal + 0.5 * ecdf
Also reports realized hit by k so a per-sport k threshold can be set.

Input: CLA-754 gl754.jsonl (graded games, Pacific date <= 2026-12-26). No DB.
Output: t1_tail_shape.json beside this script.
"""
import json
import math
import os
import bisect
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
GL = os.path.join(HERE, "..", "CLA-754_scripts", "gl754.jsonl")
MIN_PRIOR = 40
KS = [1.28, 1.5, 1.75, 2.0, 2.25]
BINS = [(0.90, 0.93), (0.93, 0.96), (0.96, 0.98), (0.98, 1.01)]


def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def load():
    rows = [json.loads(l) for l in open(GL)]
    rows = [r for r in rows if r["d"] < "2026-12-27"]
    return sorted(rows, key=lambda r: r["d"])


def legs_for_game(r, fam, sig, res_sorted):
    """Yield (k, side, p_norm, p_ecdf, y) for one game and family."""
    out = []
    if fam == "total":
        if r.get("tc") is None:
            return out
        line, final = r["tc"], r["hs"] + r["as"]
    else:
        if r.get("shc") is None or r["sp"] == "NHL":
            return out
        line, final = -r["shc"], r["hs"] - r["as"]   # expected home margin
    n = len(res_sorted)
    for k in KS:
        up = math.floor(line + k * sig) + 0.5       # over-NO strike (home-wins-by-over for margin)
        dn = math.ceil(line - k * sig) - 0.5        # under-NO strike (away side tail for margin)
        # NO on "over up" wins when final < up  <=> residual < up - line
        c_up = up - line
        p_n_up = phi(c_up / sig)
        p_e_up = bisect.bisect_left(res_sorted, c_up) / n
        out.append((k, "up", p_n_up, p_e_up, 1 if final < up else 0))
        c_dn = line - dn
        p_n_dn = phi(c_dn / sig)
        p_e_dn = 1 - bisect.bisect_right(res_sorted, -c_dn) / n
        out.append((k, "dn", p_n_dn, p_e_dn, 1 if final > dn else 0))
    return out


def main():
    rows = load()
    by_date = defaultdict(list)
    for r in rows:
        by_date[r["d"]].append(r)
    state = defaultdict(list)          # (sp, fam) -> residuals from earlier dates
    legs = []
    for d in sorted(by_date):
        day = by_date[d]
        for r in day:
            for fam in ("total", "margin"):
                res = state[(r["sp"], fam)]
                if len(res) < MIN_PRIOR:
                    continue
                sig = math.sqrt(sum(x * x for x in res) / len(res))
                rs = sorted(res)
                for k, side, pn, pe, y in legs_for_game(r, fam, sig, rs):
                    legs.append({"sp": r["sp"], "fam": fam, "d": d, "ev": r["ev"], "k": k,
                                 "side": side, "pn": pn, "pe": pe, "pb": 0.5 * pn + 0.5 * pe, "y": y})
        for r in day:   # add the day's residuals only after scoring it
            if r.get("tc") is not None:
                state[(r["sp"], "total")].append(r["hs"] + r["as"] - r["tc"])
            if r.get("shc") is not None and r["sp"] != "NHL":
                state[(r["sp"], "margin")].append(r["hs"] - r["as"] + r["shc"])

    def cl_se(sub, f):
        m = sum(f(x) for x in sub) / len(sub)
        g = defaultdict(float)
        for x in sub:
            g[x["d"]] += f(x) - m
        return math.sqrt(sum(v * v for v in g.values())) / len(sub)

    def summ(sub):
        n = len(sub)
        if n == 0:
            return None
        hit = sum(x["y"] for x in sub) / n
        o = {"n": n, "dates": len({x["d"] for x in sub}), "hit": round(hit, 4)}
        for m in ("pn", "pe", "pb"):
            o["mean_" + m] = round(sum(x[m] for x in sub) / n, 4)
            o["brier_" + m] = round(sum((x["y"] - x[m]) ** 2 for x in sub) / n, 5)
            o["gap_" + m + "_pp"] = round(100 * (hit - o["mean_" + m]), 2)
        o["se_pp"] = round(100 * cl_se(sub, lambda x: x["y"] - x["pn"]), 2)
        return o

    result = {"n_legs": len(legs), "by_sport_fam_k": [], "reliability": [], "pooled_k": []}
    keys = sorted({(x["sp"], x["fam"], x["k"]) for x in legs})
    for sp, fam, k in keys:
        sub = [x for x in legs if x["sp"] == sp and x["fam"] == fam and x["k"] == k]
        s = summ(sub)
        s.update({"sp": sp, "fam": fam, "k": k})
        result["by_sport_fam_k"].append(s)
    for fam in ("total", "margin"):
        for k in KS:
            sub = [x for x in legs if x["fam"] == fam and x["k"] == k]
            s = summ(sub)
            s.update({"fam": fam, "k": k})
            result["pooled_k"].append(s)
    for m in ("pn", "pe", "pb"):
        for sp in sorted({x["sp"] for x in legs}) + ["ALL"]:
            for fam in ("total", "margin"):
                for lo, hi in BINS:
                    sub = [x for x in legs if (sp == "ALL" or x["sp"] == sp) and x["fam"] == fam
                           and lo <= x[m] < hi]
                    if len(sub) < 30:
                        continue
                    n = len(sub)
                    hit = sum(x["y"] for x in sub) / n
                    mp = sum(x[m] for x in sub) / n
                    result["reliability"].append({"model": m, "sp": sp, "fam": fam, "bin": f"{lo:.2f}-{hi:.2f}",
                                                  "n": n, "p": round(mp, 4), "hit": round(hit, 4),
                                                  "gap_pp": round(100 * (hit - mp), 2),
                                                  "se_pp": round(100 * cl_se(sub, lambda x, m=m: x["y"] - x[m]), 2)})
    # half split for the NFL margin question
    dates = sorted({x["d"] for x in legs if x["sp"] == "NFL"})
    mid = dates[len(dates) // 2] if dates else None
    result["nfl_halves"] = []
    for fam in ("total", "margin"):
        for k in (1.5, 1.75, 2.0):
            for h in ("H1", "H2"):
                sub = [x for x in legs if x["sp"] == "NFL" and x["fam"] == fam and x["k"] == k
                       and ((x["d"] < mid) == (h == "H1"))]
                s = summ(sub)
                if s:
                    s.update({"fam": fam, "k": k, "half": h})
                    result["nfl_halves"].append(s)
    json.dump(result, open(os.path.join(HERE, "t1_tail_shape.json"), "w"), indent=1)
    with open(os.path.join(HERE, "t1_legs.jsonl"), "w") as f:
        for x in legs:
            f.write(json.dumps(x) + "\n")
    print("legs", len(legs), "NFL split date", mid)


if __name__ == "__main__":
    main()
