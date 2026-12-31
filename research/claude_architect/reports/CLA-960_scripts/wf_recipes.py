#!/usr/bin/env python3
"""CLA-960 walk-forward battery: sharp-account and niche-repo recipes vs the Kalshi mid.

Read-only on JSONL extracts saved by earlier briefs (no database, no network, no parquet):
  CLA-951_scripts/p951.jsonl      tracker legs at tip-60 min, Dec 3-26 (all prices, model cp)
  CLA-939_scripts/per939_raw.jsonl period markets, quote >= 2 h pre-game, Nov 6-Dec 26 (all prices)
  CLA-952_scripts/u_mlb.jsonl     MLB strikeout ladder, favoured side 0.80+, Mar-Sep 2026
  CLA-952_scripts/u_plc.jsonl     placed pre-game legs, ask 0.80+, Dec 1-26
All sources end 2026-12-26 (asserted below); the Dec 27+ holdout is not opened.

Recipes (each scored against the mid as probability of record, strictly earlier dates only):
  R1 88M entry band   : taker return by ask band; walk-forward band shift
  R2 Becker YES bias  : NO-side vs YES-side favourites at equal mid; walk-forward side shift
  R3 Swisstony (model as fair): cp - mid >= 3 pp selection; walk-forward capped-edge slope
  R4 edge-nba isotonic: expanding isotonic recalibration of the mid; isotonic "EV" pick
  R5 16-leg and N-leg ticket readout: top-N by mid vs recipe-ranked
Writes wf_recipes_results.json beside this file and prints compact tables.
"""
import json
import math
import sys
from collections import defaultdict

import numpy as np
from sklearn.isotonic import IsotonicRegression

R = "/workspace/master-betting/research/claude_architect/reports"
OUT = R + "/CLA-960_scripts/wf_recipes_results.json"
SEAL = "2026-12-27"
PSEUDO = 200.0
BANDS = [(0.0, 0.30, "a<30"), (0.30, 0.50, "b30-50"), (0.50, 0.60, "c50-60"), (0.60, 0.70, "d60-70"),
         (0.70, 0.80, "e70-80"), (0.80, 0.90, "f80-90"), (0.90, 0.95, "g90-95"), (0.95, 1.01, "h95+")]


def band(x):
    for lo, hi, nm in BANDS:
        if lo <= x < hi:
            return nm
    return "h95+"


def cse(v, cl):
    """Mean and cluster-robust SE (clusters = dates unless stated)."""
    v = np.asarray(v, float)
    n = len(v)
    if n == 0:
        return None, None, 0, 0
    mu = v.mean()
    sums = defaultdict(float)
    for x, c in zip(v - mu, cl):
        sums[c] += x
    G = len(sums)
    if G < 2:
        return mu, None, n, G
    se = math.sqrt(G / (G - 1.0) * sum(s * s for s in sums.values())) / n
    return mu, se, n, G


def cell(rows, f, key="d"):
    mu, se, n, G = cse([f(r) for r in rows], [r[key] for r in rows])
    if n == 0:
        return {"n": 0}
    return {"n": n, "cl": G, "mu": round(mu, 5), "se": (round(se, 5) if se is not None else None),
            "z": (round(mu / se, 2) if se else None)}


def summ(rows):
    if not rows:
        return {"n": 0}
    n = len(rows)
    hit = sum(r["y"] for r in rows) / n
    o = {"n": n, "dates": len({r["d"] for r in rows}), "games": len({r["g"] for r in rows}),
         "hit": round(100 * hit, 2), "mid": round(100 * sum(r["m"] for r in rows) / n, 2),
         "ask": round(100 * sum(r["a"] for r in rows) / n, 2)}
    c = cell(rows, lambda r: r["y"] - r["m"])
    o["gap_mid_pp"] = round(100 * c["mu"], 2)
    o["se_pp"] = round(100 * c["se"], 2) if c["se"] is not None else None
    o["z"] = c["z"]
    ca = cell(rows, lambda r: r["y"] - r["a"])
    o["gap_ask_pp"] = round(100 * ca["mu"], 2)
    o["roi_taker_pct"] = round(100 * (hit - o["ask"] / 100) / (o["ask"] / 100), 2)
    o["brier_mid"] = round(sum((r["m"] - r["y"]) ** 2 for r in rows) / n, 5)
    return o


def load():
    trk, per, mlb, plc = [], [], [], []
    with open(R + "/CLA-951_scripts/p951.jsonl") as f:
        for ln in f:
            r = json.loads(ln)
            if r.get("y") is None or r.get("a") is None or r.get("b") is None:
                continue
            a, b = float(r["a"]), float(r["b"])
            if b <= 0.001 or a >= 0.999 or a - b > 0.0501:
                continue
            cls = r["cls"]
            cat = "FLOOR" if cls == "yes_floor" else "CEIL" if cls == "no_ceiling" else "ML" if cls == "ml" else "TAIL"
            trk.append({"src": "trk", "d": r["d"], "g": str(r["g"]), "sp": r["s"], "cat": cat, "cls": r["s"] + "/" + cls,
                        "side": "Y" if r["side"] == "yes" else "N", "m": (a + b) / 2, "a": a, "bid": b,
                        "w": a - b, "y": int(r["y"]), "cp": r.get("cp"), "prot": "PROT" in r["tk"], "l": r["l"]})
    with open(R + "/CLA-939_scripts/per939_raw.jsonl") as f:
        for ln in f:
            r = json.loads(ln)
            a, b = float(r["a"]), float(r["b"])
            if b <= 0.001 or a >= 0.999 or a - b > 0.0501 or r.get("r") is None:
                continue
            m = (a + b) / 2
            d = "2026-" + r["d"]
            cat = "ML" if r["mt"] == "WIN" else "TAIL"
            base = {"src": "per", "d": d, "g": r["ev"], "sp": r["sp"].lower(), "cat": cat, "w": a - b}
            per.append(dict(base, side="Y", m=m, a=a, bid=b, y=int(r["r"]), cls="%s/%s/%s/Y" % (r["sp"], r["per"], r["mt"]), l=r["tk"] + ":yes"))
            per.append(dict(base, side="N", m=1 - m, a=1 - b, bid=1 - a, y=1 - int(r["r"]), cls="%s/%s/%s/N" % (r["sp"], r["per"], r["mt"]), l=r["tk"] + ":no"))
    for nm, dst in (("u_mlb", mlb), ("u_plc", plc)):
        with open(R + "/CLA-952_scripts/%s.jsonl" % nm) as f:
            for ln in f:
                r = json.loads(ln)
                dst.append({"src": r["src"], "d": r["d"], "g": str(r["g"]), "sp": r.get("sp") or r["cls"].split("/")[0],
                            "cat": r["cat"], "cls": r["cls"], "side": "Y" if r["cat"] in ("FLOOR", "PFLOOR") else "N",
                            "m": float(r["m"]), "a": float(r["a"]), "bid": None, "w": r.get("w"), "y": int(r["y"])})
    for nm, rows in (("trk", trk), ("per", per), ("mlb", mlb), ("plc", plc)):
        mx = max(r["d"] for r in rows)
        assert mx < SEAL, (nm, mx)
        print("loaded", nm, len(rows), "dates", min(r["d"] for r in rows), mx)
    return trk, per, mlb, plc


def wf_shift(rows, keyf, min_i=5):
    """Expanding additive shift per key from strictly earlier dates, shrunk by PSEUDO; returns test rows with p1."""
    by = defaultdict(list)
    for r in rows:
        by[r["d"]].append(r)
    S, N = defaultdict(float), defaultdict(float)
    out = []
    for i, d in enumerate(sorted(by)):
        if i >= min_i:
            for r in by[d]:
                k = keyf(r)
                sh = S[k] / (N[k] + PSEUDO)
                out.append(dict(r, sh=sh, p1=min(0.999, max(0.001, r["m"] + sh))))
        for r in by[d]:
            k = keyf(r)
            S[k] += r["y"] - r["m"]
            N[k] += 1
    return out


def dbrier(rows, pk="p1"):
    c = cell(rows, lambda r: (r[pk] - r["y"]) ** 2 - (r["m"] - r["y"]) ** 2)
    if c["n"] == 0:
        return c
    return {"n": c["n"], "dates": c["cl"], "dBrier": round(c["mu"], 6), "se": round(c["se"], 6) if c["se"] else None, "t": c["z"]}


def lo(p):
    p = min(0.999, max(0.001, p))
    return math.log(p / (1 - p))


def sg(x):
    return 1 / (1 + math.exp(-x))


def fit_slope(rows, xk):
    b = 0.0
    for _ in range(25):
        g = h = 0.0
        for r in rows:
            p = sg(lo(r["m"]) + b * r[xk])
            g += (r["y"] - p) * r[xk]
            h += p * (1 - p) * r[xk] * r[xk]
        if h <= 0:
            break
        b += g / h
    return b


def main():
    trk, per, mlb, plc = load()
    res = {}

    # ---------------- R1: 88M entry band ----------------
    r1 = {}
    for nm, rows in (("trk", trk), ("per", per)):
        t = {}
        for lo_, hi_, bn in BANDS:
            t[bn] = summ([r for r in rows if lo_ <= r["a"] < hi_])
        r1[nm + "_by_ask_band"] = t
        wf = wf_shift(rows, lambda r: band(r["m"]))
        r1[nm + "_wf_band_shift_all"] = dbrier(wf)
        r1[nm + "_wf_band_shift_50_70"] = dbrier([r for r in wf if 0.50 <= r["m"] < 0.70])
        r1[nm + "_wf_band_shift_90plus"] = dbrier([r for r in wf if r["m"] >= 0.90])
    res["R1_band"] = r1

    # ---------------- R2: YES bias, NO-maker tail ----------------
    r2 = {}
    fav = {"trk": [r for r in trk if r["m"] >= 0.80], "per": [r for r in per if r["m"] >= 0.80], "mlb": mlb}
    for nm, rows in fav.items():
        t = {}
        for lo_, hi_, bn in BANDS[5:]:
            sub = [r for r in rows if lo_ <= r["m"] < hi_]
            for sd in ("Y", "N"):
                t[bn + "/" + sd] = summ([r for r in sub if r["side"] == sd])
            # side contrast: residual (y - m) regressed on side with date clusters
            yv = [r for r in sub if r["side"] == "Y"]
            nv = [r for r in sub if r["side"] == "N"]
            if yv and nv:
                my = sum(r["y"] - r["m"] for r in yv) / len(yv)
                mn = sum(r["y"] - r["m"] for r in nv) / len(nv)
                # cluster SE of difference via per-date influence
                infl = defaultdict(float)
                for r in yv:
                    infl[r["d"]] -= (r["y"] - r["m"] - my) / len(yv)
                for r in nv:
                    infl[r["d"]] += (r["y"] - r["m"] - mn) / len(nv)
                G = len(infl)
                se = math.sqrt(G / (G - 1.0) * sum(v * v for v in infl.values())) if G > 1 else None
                t[bn + "/N_minus_Y"] = {"diff_pp": round(100 * (mn - my), 2), "se_pp": round(100 * se, 2) if se else None,
                                        "z": round((mn - my) / se, 2) if se else None}
        r2[nm + "_fav_by_side"] = t
        wf = wf_shift(rows, lambda r: (r["side"], band(r["m"])))
        r2[nm + "_wf_side_shift_80plus"] = dbrier(wf)
        r2[nm + "_wf_side_shift_90plus"] = dbrier([r for r in wf if r["m"] >= 0.90])
        if nm != "mlb":
            sub = [r for r in rows if r["m"] >= 0.90 and r["side"] == "N" and r["bid"] is not None]
            if sub:
                n = len(sub)
                r2[nm + "_no_tail_90plus_taker_vs_maker"] = {
                    "n": n, "hit": round(100 * sum(r["y"] for r in sub) / n, 2),
                    "ask": round(100 * sum(r["a"] for r in sub) / n, 2), "bid": round(100 * sum(r["bid"] for r in sub) / n, 2),
                    "taker_gap_pp": round(100 * sum(r["y"] - r["a"] for r in sub) / n, 2),
                    "maker_gap_upper_pp": round(100 * sum(r["y"] - r["bid"] for r in sub) / n, 2)}
    # by category on tracker (protected floors, ceilings, tails)
    t = {}
    for cat in ("FLOOR", "CEIL", "TAIL", "ML"):
        for lo_, hi_, bn in BANDS[5:]:
            t[cat + "/" + bn] = summ([r for r in fav["trk"] if r["cat"] == cat and lo_ <= r["m"] < hi_])
    t["PROT_YES/90+"] = summ([r for r in fav["trk"] if r["prot"] and r["side"] == "Y" and r["m"] >= 0.90])
    t["PROT_YES/96+"] = summ([r for r in fav["trk"] if r["prot"] and r["side"] == "Y" and r["m"] >= 0.96])
    t["PROT_YES/90-96"] = summ([r for r in fav["trk"] if r["prot"] and r["side"] == "Y" and 0.90 <= r["m"] < 0.96])
    r2["trk_by_cat_band"] = t
    res["R2_side"] = r2

    # ---------------- R3: Swisstony with model as fair ----------------
    r3 = {}
    T = [dict(r, e=r["cp"] - r["m"]) for r in trk if r["cp"] is not None and r["m"] >= 0.85]
    for r in T:
        r["x"] = 100 * max(-0.03, min(0.03, r["e"]))
        r["eb"] = "A_ge+3" if r["e"] >= 0.03 else "B_0..3" if r["e"] >= 0 else "C_-3..0" if r["e"] > -0.03 else "D_le-3"
    for scope, sub in (("m85+", T), ("m90+", [r for r in T if r["m"] >= 0.90])):
        t = {}
        for eb in ("A_ge+3", "B_0..3", "C_-3..0", "D_le-3"):
            t[eb] = summ([r for r in sub if r["eb"] == eb])
            for cat in ("FLOOR", "CEIL", "TAIL", "ML"):
                s2 = [r for r in sub if r["eb"] == eb and r["cat"] == cat]
                if len(s2) >= 30:
                    t[eb + "/" + cat] = summ(s2)
        r3[scope + "_edge_buckets"] = t
    by = defaultdict(list)
    for r in T:
        by[r["d"]].append(r)
    ds = sorted(by)
    test, slopes = [], []
    for i, d in enumerate(ds):
        if i < 5:
            continue
        tr = [r for dd in ds[:i] for r in by[dd]]
        b = fit_slope(tr, "x")
        slopes.append(round(b, 4))
        for r in by[d]:
            test.append(dict(r, p1=sg(lo(r["m"]) + b * r["x"])))
    r3["wf_capped_edge_slope"] = {"slopes_by_fold": slopes, "all85": dbrier(test), "m90": dbrier([r for r in test if r["m"] >= 0.90]),
                                  "flag_ge3": dbrier([r for r in test if r["e"] >= 0.03]),
                                  "flag_le-3": dbrier([r for r in test if r["e"] <= -0.03])}
    res["R3_model_edge"] = r3

    # ---------------- R4: isotonic recalibration (edge-nba) ----------------
    r4 = {}
    for nm, rows in (("trk", [r for r in trk if r["m"] >= 0.5]), ("per", [r for r in per if r["m"] >= 0.5]), ("mlb", mlb)):
        by = defaultdict(list)
        for r in rows:
            by[r["d"]].append(r)
        ds = sorted(by)
        test = []
        X, Y = [], []
        for i, d in enumerate(ds):
            if i >= 5 and len(X) >= 500:
                iso = IsotonicRegression(y_min=0.001, y_max=0.999, out_of_bounds="clip").fit(np.array(X), np.array(Y))
                pr = iso.predict(np.array([r["m"] for r in by[d]]))
                for r, p in zip(by[d], pr):
                    test.append(dict(r, p1=float(p)))
            X.extend(r["m"] for r in by[d])
            Y.extend(r["y"] for r in by[d])
        o = {"all": dbrier(test), "m90": dbrier([r for r in test if r["m"] >= 0.90]),
             "m95": dbrier([r for r in test if r["m"] >= 0.95])}
        ev = [r for r in test if r["m"] >= 0.90 and r["p1"] - r["a"] >= 0.0]
        nev = [r for r in test if r["m"] >= 0.90 and r["p1"] - r["a"] < 0.0]
        o["iso_ev_pos_90plus"] = summ(ev)
        o["iso_ev_neg_90plus"] = summ(nev)
        r4[nm] = o
    res["R4_isotonic"] = r4

    # ---------------- R5: N-leg ticket readout (tracker, per date, mid >= 0.90) ----------------
    r5 = {}
    P = [r for r in trk if r["m"] >= 0.90 and r["cp"] is not None]
    by = defaultdict(list)
    for r in P:
        by[r["d"]].append(r)

    def pick(rows, keyf, n, per_game=2):
        cnt = defaultdict(int)
        out = []
        for r in sorted(rows, key=keyf):
            if cnt[r["g"]] >= per_game:
                continue
            cnt[r["g"]] += 1
            out.append(r)
            if len(out) == n:
                break
        return out

    arms = {"top_mid": lambda r: (-r["m"], r["l"]), "top_model": lambda r: (-r["cp"], r["l"]),
            "top_edge": lambda r: (-(r["cp"] - r["m"]), r["l"]),
            "top_mid_edge_ok": None, "top_mid_narrow": lambda r: (r["w"], -r["m"], r["l"])}
    for n in (16, 6):
        t = {}
        for arm, kf in arms.items():
            hits, exp, full, days = [], [], 0, 0
            for d in sorted(by):
                rows = by[d]
                if arm == "top_mid_edge_ok":
                    rows = [r for r in rows if r["cp"] - r["m"] >= 0.0]
                    sel = pick(rows, arms["top_mid"], n)
                else:
                    sel = pick(rows, kf, n)
                if len(sel) < n:
                    continue
                days += 1
                h = sum(r["y"] for r in sel)
                hits.append(h)
                exp.append(sum(r["m"] for r in sel))
                full += int(h == n)
            if days:
                t[arm] = {"slates": days, "mean_hits": round(float(np.mean(hits)), 3), "mean_sum_mid": round(float(np.mean(exp)), 3),
                          "leg_hit_pct": round(100 * float(np.sum(hits)) / (n * days), 2), "all_hit_slates": full,
                          "sd_hits": round(float(np.std(hits, ddof=1)), 3) if days > 1 else None}
        r5["n%d" % n] = t
    res["R5_tickets"] = r5

    # placed legs readout (ask as score; PROT floors vs others)
    r6 = {}
    for cat in ("PFLOOR", "FLOOR", "CEIL", "TAIL"):
        for lo_, hi_, bn in ((0.80, 0.90, "80-90"), (0.90, 0.96, "90-96"), (0.96, 1.01, "96+")):
            sub = [r for r in plc if r["cat"] == cat and lo_ <= r["a"] < hi_]
            if sub:
                r6[cat + "/" + bn] = summ(sub)
    res["R6_placed"] = r6

    with open(OUT, "w") as f:
        json.dump(res, f, indent=1)
    for k, v in res.items():
        print("==", k)
        for k2, v2 in v.items():
            if isinstance(v2, dict) and v2 and all(isinstance(x, dict) for x in v2.values()):
                print(" -", k2)
                for k3, v3 in v2.items():
                    print("    ", k3, json.dumps(v3))
            else:
                print(" -", k2, json.dumps(v2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
